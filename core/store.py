"""SQLite storage and document lifecycle. All management writes require a local capability."""

import hashlib
import hmac
import json
import os
import secrets
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from core.parser import parse

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("POLICYAI_DATA", ROOT / "data"))
TOKEN = secrets.token_urlsafe(32)
FIELDS = [
    "Overview",
    "Objectives",
    "Beneficiaries",
    "Eligibility",
    "Exclusions",
    "Benefits",
    "Required documents",
    "Application process",
]
CATEGORIES = [
    "Education and Scholarships",
    "Agriculture",
    "Housing",
    "Entrepreneurship and Artisan Support",
    "Employment and Skill Development",
    "Healthcare",
    "Financial Assistance",
    "Other",
]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def login(password, configured):
    if (
        configured
        and password
        and hmac.compare_digest(
            hashlib.sha256(password.encode()).digest(),
            hashlib.sha256(configured.encode()).digest(),
        )
    ):
        return TOKEN
    return ""


def guard(token):
    if not token or not hmac.compare_digest(token, TOKEN):
        raise PermissionError("Administrator sign-in required.")


@contextmanager
def db():
    DATA.mkdir(exist_ok=True, parents=True)
    con = sqlite3.connect(DATA / "policyai.db", timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        with con:
            yield con
    finally:
        con.close()


def init():
    snapshot = DATA / "seed_policyai.db"
    database = DATA / "policyai.db"
    if snapshot.is_file() and not database.exists():
        temporary = database.with_suffix(f".{uuid4().hex}.tmp")
        try:
            shutil.copyfile(snapshot, temporary)
            try:
                os.link(temporary, database)
            except FileExistsError:
                pass
        finally:
            temporary.unlink(missing_ok=True)
    with db() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS policies(id INTEGER PRIMARY KEY,title TEXT,category TEXT,status TEXT,updated TEXT);
        CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY,policy_id INTEGER REFERENCES policies(id), filename TEXT,path TEXT,hash TEXT UNIQUE,title TEXT,url TEXT,date TEXT,verification TEXT,status TEXT,processing TEXT,error TEXT,pages INTEGER,chars INTEGER,size INTEGER,fields TEXT,uploaded TEXT);
        CREATE TABLE IF NOT EXISTS document_pages(document_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,page INTEGER,raw TEXT,clean TEXT);
        CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY,document_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,policy_id INTEGER REFERENCES policies(id),page INTEGER,section TEXT,text TEXT);
        CREATE INDEX IF NOT EXISTS chunk_doc ON chunks(document_id);
        CREATE INDEX IF NOT EXISTS doc_policy ON documents(policy_id);
        CREATE TABLE IF NOT EXISTS activity_logs(id INTEGER PRIMARY KEY,action TEXT,entity TEXT,timestamp TEXT);
        CREATE TABLE IF NOT EXISTS recommendation_events(timestamp TEXT,category TEXT,count INTEGER,ms REAL);
        CREATE TABLE IF NOT EXISTS app_metadata(id INTEGER PRIMARY KEY,version INTEGER,rebuilt TEXT);
        INSERT OR IGNORE INTO app_metadata VALUES(1,0,'');
        """)


def rows(sql, args=()):
    with db() as c:
        return [dict(r) for r in c.execute(sql, args)]


def changed(c, action, entity):
    c.execute("UPDATE app_metadata SET version=version+1")
    c.execute(
        "INSERT INTO activity_logs(action,entity,timestamp) VALUES(?,?,?)",
        (action, str(entity), now()),
    )


def ingest(
    token,
    data,
    filename,
    title,
    category,
    policy=None,
    url="",
    date="",
    verification="Unverified",
    seed=False,
):
    guard(token)
    digest = hashlib.sha256(data).hexdigest()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        dup = c.execute(
            "SELECT id,path FROM documents WHERE hash=?", (digest,)
        ).fetchone()
        if dup:
            if dup["path"] and not (DATA / dup["path"]).is_file():
                (DATA / dup["path"]).write_bytes(data)
            return dup[0], "Duplicate"
        try:
            pages, chunks, fields = parse(data)
            status, error = "Parsed", ""
        except ValueError as exc:
            pages, chunks, fields = [], [], {}
            status, error = (
                ("Requires OCR" if "OCR" in str(exc) else "Failed"),
                str(exc),
            )
        path = ""
        if status == "Parsed":
            if not policy:
                policy = c.execute(
                    "INSERT INTO policies(title,category,status,updated) VALUES(?,?,'Draft',?)",
                    (title, category, now()),
                ).lastrowid
            directory = DATA / ("seed_documents" if seed else "uploaded_documents")
            directory.mkdir(exist_ok=True)
            path = (directory / (uuid4().hex + ".pdf")).relative_to(DATA).as_posix()
        doc = c.execute(
            "INSERT INTO documents(policy_id,filename,path,hash,title,url,date,verification,status,processing,error,pages,chars,size,fields,uploaded) VALUES(?,?,?,?,?,?,?,?,'Draft',?,?,?,?,?,?,?)",
            (
                policy,
                Path(filename).name,
                path,
                digest,
                title,
                url,
                date,
                verification,
                status,
                error,
                len(pages),
                sum(len(raw) for raw, _ in pages),
                len(data),
                json.dumps(fields),
                now(),
            ),
        ).lastrowid
        c.executemany(
            "INSERT INTO document_pages VALUES(?,?,?,?)",
            [(doc, i, raw, clean) for i, (raw, clean) in enumerate(pages, 1)],
        )
        c.executemany(
            "INSERT INTO chunks(document_id,policy_id,page,section,text) VALUES(?,?,?,?,?)",
            [(doc, policy, *chunk) for chunk in chunks],
        )
        changed(c, "Ingested · " + status, doc)
        if path:
            (DATA / path).write_bytes(data)
        return doc, status


def review(token, doc, status, title, category, fields, url, date, verification):
    guard(token)
    if (
        status not in ("Published", "Draft", "Rejected", "Archived")
        or not title.strip()
    ):
        raise ValueError("Choose a valid status and enter a policy name.")
    with db() as c:
        row = c.execute(
            "SELECT policy_id FROM documents WHERE id=? AND processing='Parsed'", (doc,)
        ).fetchone()
        if not row:
            raise ValueError("Document unavailable.")
        c.execute(
            "UPDATE documents SET status=?,fields=?,url=?,date=?,verification=? WHERE id=?",
            (status, json.dumps(fields), url, date, verification, doc),
        )
        c.execute(
            "UPDATE policies SET title=?,category=?,updated=? WHERE id=?",
            (title, category, now(), row[0]),
        )
        if status == "Published":
            c.execute("UPDATE policies SET status='Published' WHERE id=?", (row[0],))
        reconcile(c, row[0])
        changed(c, status, doc)


def reconcile(c, policy):
    c.execute(
        "UPDATE policies SET status='Draft' WHERE id=? AND status='Published' AND NOT EXISTS(SELECT 1 FROM documents WHERE policy_id=? AND status='Published')",
        (policy, policy),
    )


def policy_status(token, policy, status):
    guard(token)
    if status not in ("Draft", "Published", "Archived"):
        raise ValueError("Unknown status.")
    with db() as c:
        if (
            status == "Published"
            and not c.execute(
                "SELECT 1 FROM documents WHERE policy_id=? AND status='Published'",
                (policy,),
            ).fetchone()
        ):
            raise ValueError("Publish a reviewed document first.")
        c.execute(
            "UPDATE policies SET status=?,updated=? WHERE id=?", (status, now(), policy)
        )
        changed(c, status, policy)


def delete_doc(token, doc):
    guard(token)
    with db() as c:
        r = c.execute(
            "SELECT path,policy_id FROM documents WHERE id=?", (doc,)
        ).fetchone()
        if not r:
            return
        c.execute("DELETE FROM documents WHERE id=?", (doc,))
        reconcile(c, r[1])
        changed(c, "Deleted document", doc)
    if r[0]:
        (DATA / r[0]).unlink(missing_ok=True)


def rebuild(token):
    guard(token)
    with db() as c:
        changed(c, "Rebuilt index", "corpus")

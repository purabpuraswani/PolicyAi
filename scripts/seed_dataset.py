"""Run directly from any directory. Only trusted, predefined official sources are seeded."""

import json
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import store as s

SOURCES = [
    (
        "PM-USP Central Sector Scholarship Scheme",
        0,
        "College and university students",
        "https://www.education.gov.in/sites/upload_files/mhrd/files/upload_document/PM_USP_CSSS_guidelines.pdf",
    ),
    (
        "Pradhan Mantri Kisan Samman Nidhi",
        1,
        "Farmers",
        "https://www.pmkisan.gov.in/Documents/Revised%20Operational%20Guidelines%20-%20PM-Kisan%20Scheme.pdf",
    ),
    (
        "PM Vishwakarma",
        3,
        "Artisans and craftspeople",
        "https://pmvishwakarma.gov.in/cdn/MiscFiles/eng_v30.0_PM_Vishwakarma_Guidelines_final.pdf",
    ),
    (
        "Pradhan Mantri Awas Yojana Urban 2.0",
        2,
        "Urban households seeking housing assistance",
        "https://pmay-urban.gov.in/uploads/guidelines/Operational-Guidelines-of-PMAY-U-2.pdf",
    ),
    (
        "Pradhan Mantri Kaushal Vikas Yojana 4.0",
        4,
        "Individuals seeking vocational training and employment skills",
        "https://www.msde.gov.in/static/uploads/2024/02/PMKVY-4.0-Guidelines_final-copy.pdf",
    ),
    (
        "PM-USP Scholarship Frequently Asked Questions",
        0,
        "College and university students",
        "https://www.education.gov.in/sites/upload_files/mhrd/files/upload_document/FAQs_PM_USP2526.pdf",
    ),
]


def main():
    import truststore

    truststore.inject_into_ssl()
    s.init()
    session = requests.Session()
    session.mount(
        "https://",
        HTTPAdapter(
            max_retries=Retry(
                total=1, backoff_factor=0.4, status_forcelist=[502, 503, 504]
            )
        ),
    )
    manifest = []
    replacements = Path(__file__).with_name("official_mirrors.json")
    mirrors = json.loads(replacements.read_text()) if replacements.exists() else {}
    for i, (title, cat, audience, url) in enumerate(SOURCES):
        record = dict(
            original_title=title,
            category=s.CATEGORIES[cat],
            requested_url=url,
            source_url=url,
        )
        errors = []
        for source in [url, *mirrors.get(str(i + 1), [])]:
            try:
                existing = s.rows(
                    "SELECT * FROM documents WHERE url=? AND processing='Parsed'",
                    (source,),
                )
                if existing and (s.DATA / existing[0]["path"]).exists():
                    d = existing[0]
                else:
                    response = session.get(source, timeout=(8, 35))
                    response.raise_for_status()
                    policy_title = SOURCES[0][0] if i == 5 else title
                    policies = s.rows(
                        "SELECT id FROM policies WHERE title=?", (policy_title,)
                    )
                    filename = unquote(urlparse(source).path.split("/")[-1])
                    if not response.content.startswith(b"%PDF-"):
                        raise ValueError("Response is not a PDF.")
                    doc, status = s.ingest(
                        s.TOKEN,
                        response.content,
                        filename,
                        policy_title,
                        s.CATEGORIES[cat],
                        policies[0]["id"] if policies else None,
                        source,
                        verification="Official source",
                        seed=True,
                    )
                    d = s.rows("SELECT * FROM documents WHERE id=?", (doc,))[0]
                    if d["processing"] != "Parsed":
                        raise ValueError(d["error"])
                    if status != "Duplicate":
                        fields = json.loads(d["fields"])
                        fields.setdefault("Beneficiaries", audience)
                        version = [
                            "Academic year 2022-23 onwards",
                            "Revised 21 June 2019"
                            if source == url
                            else "Revised 29 March 2020",
                            "v30.0",
                            "September 2024",
                            "4.0",
                            "2024-25" if "CSSS_scheme.pdf" in source else "2025-26",
                        ][i]
                        s.review(
                            s.TOKEN,
                            doc,
                            "Published",
                            policy_title,
                            s.CATEGORIES[cat],
                            fields,
                            source,
                            version,
                            "Official source",
                        )
                record.update(
                    document_id=d["id"],
                    policy_id=d["policy_id"],
                    local_filename=d["path"],
                    sha256=d["hash"],
                    downloaded_at=d["uploaded"],
                    source_url=source,
                    document_version=s.rows(
                        "SELECT date FROM documents WHERE id=?", (d["id"],)
                    )[0]["date"],
                    parsing_status="Parsed",
                )
                break
            except (requests.RequestException, ValueError, OSError) as exc:
                errors.append(str(exc))
        if errors:
            record["attempt_errors"] = errors
        record.setdefault("parsing_status", "Failed")
        manifest.append(record)
        (s.DATA / "dataset_manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8"
        )
        print(title, record["parsing_status"], flush=True)


if __name__ == "__main__":
    main()

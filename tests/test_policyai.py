import hashlib
import json
import shutil
import pymupdf
import pytest
from streamlit.testing.v1 import AppTest
from core import store as s, search
from core.parser import parse
from ui.citizen import DEMOS


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "DATA", tmp_path)
    s.init()
    return tmp_path


def samples():
    return sorted((s.ROOT / "data/demo_documents").glob("*.pdf"))


def add(path, policy=None):
    return s.ingest(
        s.TOKEN,
        path.read_bytes(),
        path.name,
        path.stem,
        "Other",
        policy,
        verification="Synthetic",
    )[0]


def publish(doc):
    d = s.rows("SELECT * FROM documents WHERE id=?", (doc,))[0]
    p = s.rows("SELECT * FROM policies WHERE id=?", (d["policy_id"],))[0]
    s.review(
        s.TOKEN,
        doc,
        "Published",
        p["title"],
        p["category"],
        json.loads(d["fields"]),
        "",
        "",
        "Synthetic",
    )
    return p["id"]


def test_seed_integrity():
    docs = s.rows("SELECT * FROM documents WHERE verification='Official source'")
    assert len(docs) == 6 and len({d["policy_id"] for d in docs}) == 5
    for d in docs:
        data = (s.DATA / d["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == d["hash"]
        assert pymupdf.open(stream=data).page_count == d["pages"] and d["chars"] > 0


@pytest.mark.parametrize(
    "name,expected",
    [
        ("College Student", "Scholarship"),
        ("Farmer", "Kisan"),
        ("Artisan", "Vishwakarma"),
        ("Job Seeker", "Kaushal"),
        ("Family Seeking Housing", "Awas"),
    ],
)
def test_real_ranking(name, expected):
    _, o, e, c, a, n = DEMOS[name]
    result = search.recommend(
        dict(occupation=o, education=e, category=s.CATEGORIES[c], area=a, needs=n),
        False,
    )
    assert expected in result[0]["evidence"][0]["title"]
    assert len({r["policy"] for r in result}) == len(result)


def test_lifecycle(local):
    one, two = samples()
    doc = add(one)
    assert not search.passages("village keyboard studio")
    policy = publish(doc)
    assert search.passages("village keyboard studio")
    extra = add(two, policy)
    assert not search.passages("campus device library")
    publish(extra)
    assert search.passages("campus device library")
    assert len(s.rows("SELECT * FROM policies")) == 1
    s.init()
    search.build.cache_clear()
    assert (
        local / s.rows("SELECT path FROM documents WHERE id=?", (doc,))[0]["path"]
    ).is_file()
    assert search.passages("campus device library")
    s.policy_status(s.TOKEN, policy, "Archived")
    assert not search.passages("campus device library")
    s.policy_status(s.TOKEN, policy, "Published")
    assert search.passages("campus device library")
    s.delete_doc(s.TOKEN, extra)
    assert not search.passages("campus device library")
    assert search.passages("village keyboard studio")


def test_batch_draft_and_duplicate(local):
    for p in samples():
        doc = add(p)
        d = s.rows("SELECT * FROM documents WHERE id=?", (doc,))[0]
        assert d["status"] == "Draft" and json.loads(d["fields"])["Overview"]
        assert (
            s.ingest(s.TOKEN, p.read_bytes(), "../../evil.pdf", "Duplicate", "Other")[1]
            == "Duplicate"
        )
    assert len(s.rows("SELECT * FROM documents")) == 2


@pytest.mark.parametrize("payload", [b"", b"bad", b"%PDF-damaged"])
def test_invalid(local, payload):
    doc, status = s.ingest(s.TOKEN, payload, "bad.pdf", "Broken", "Other")
    assert status == "Failed"
    assert s.rows("SELECT error FROM documents WHERE id=?", (doc,))[0]["error"]


def test_image_and_password():
    with pymupdf.open() as d:
        page = d.new_page()
        page.draw_rect((10, 10, 50, 50))
        with pytest.raises(ValueError, match="OCR"):
            parse(d.tobytes())
        with pytest.raises(ValueError, match="Password"):
            parse(
                d.tobytes(
                    encryption=pymupdf.PDF_ENCRYPT_AES_256,
                    owner_pw="owner",
                    user_pw="reader",
                )
            )


def test_permission(local):
    assert not s.login("wrong", "right") and s.login("right", "right") == s.TOKEN
    for f, args in [
        (s.rebuild, ()),
        (s.delete_doc, (1,)),
        (s.policy_status, (1, "Archived")),
        (s.ingest, (b"x", "x", "x", "Other")),
        (s.review, (1, "Published", "x", "Other", {}, "", "", "Unverified")),
    ]:
        with pytest.raises(PermissionError):
            f("", *args)


def test_no_match():
    assert search.passages("") == search.passages("xxyyzzquasarflange") == []


def test_ui(tmp_path, monkeypatch):
    shutil.copy(s.DATA / "policyai.db", tmp_path / "policyai.db")
    shutil.copytree(s.DATA / "seed_documents", tmp_path / "seed_documents")
    monkeypatch.setattr(s, "DATA", tmp_path)
    monkeypatch.setenv("POLICYAI_ADMIN_PASSWORD", "temporary-test")
    at = AppTest.from_file(str(s.ROOT / "app.py"), default_timeout=60).run()

    def checked():
        assert not at.exception, [e.message for e in at.exception]

    checked()
    at.radio(key="nav").set_value("Find My Schemes").run()
    next(b for b in at.button if b.label == "College Student").click().run()
    assert at.text_input(key="occupation").value == "College student"
    next(b for b in at.button if b.label == "Discover Matching Schemes").click().run()
    checked()
    assert any("Scholarship" in x.value for x in at.subheader)
    next(b for b in at.button if b.label == "Bookmark").click().run()
    for page in ["Saved Policies", "Ask PolicyAI", "Home"]:
        at.radio(key="nav").set_value(page).run()
        checked()
    assert "Explore Policies" not in at.radio(key="nav").options
    at.button(key="browseAgriculture").click().run()
    checked()
    assert any("Kisan" in x.value for x in at.subheader)
    at.sidebar.selectbox[0].set_value("Admin Portal").run()
    at.text_input[0].set_value("temporary-test")
    next(b for b in at.button if b.label == "Sign in").click().run()
    checked()
    for page in [
        "Upload Documents",
        "Review & Publish",
        "Policy Management",
        "Knowledge Base",
        "Analytics & Activity",
        "Admin Dashboard",
    ]:
        at.radio(key="admin_page").set_value(page).run()
        checked()


def test_batch_publish_in_ui(local, monkeypatch):
    monkeypatch.setenv("POLICYAI_ADMIN_PASSWORD", "temporary-test")
    at = AppTest.from_file(str(s.ROOT / "app.py"), default_timeout=60).run()
    at.sidebar.selectbox[0].set_value("Admin Portal").run()
    at.text_input[0].set_value("temporary-test")
    next(b for b in at.button if b.label == "Sign in").click().run()
    at.radio(key="admin_page").set_value("Upload Documents").run()
    at.file_uploader[0].set_value(
        [(p.name, p.read_bytes(), "application/pdf") for p in samples()]
    ).run()
    for i in range(2):
        at.selectbox(key=f"uv{i}").set_value("Synthetic")
    next(b for b in at.button if b.label == "Process batch").click().run()
    assert not at.exception
    assert len(at.session_state.batch_results) == 2
    assert all(r["processing"] == "Parsed" for r in at.session_state.batch_results)
    assert not search.passages("campus device library")
    at.radio(key="admin_page").set_value("Review & Publish").run()
    next(b for b in at.button if b.label == "Publish").click().run()
    assert not at.exception and search.passages("campus device library")
    at.sidebar.selectbox[0].set_value("Citizen Portal").run()
    at.radio(key="nav").set_value("Ask PolicyAI").run()
    at.chat_input[0].set_value("campus device library").run()
    assert not at.exception
    assert any("Campus device library" in e.value for e in at.markdown)
    next(b for b in at.button if b.label == "Clear Conversation").click().run()
    assert at.session_state.questions == []


def test_application_quotes_match_exact_pdf_pages():
    from ui.application import GUIDES
    from ui.application_evidence import EVIDENCE

    assert set(GUIDES) == set(EVIDENCE)
    for digest, (_, steps) in GUIDES.items():
        doc = s.rows("SELECT path FROM documents WHERE hash=?", (digest,))[0]
        with pymupdf.open(s.DATA / doc["path"]) as pdf:
            for (_, page), (_, _, quotes) in zip(steps, EVIDENCE[digest], strict=True):
                source = " ".join(pdf[page - 1].get_text().split())
                for quote in quotes:
                    assert quote in source, (page, quote)


def test_chat_resolves_document_followups():
    from core.conversation import answer

    topic, evidence, _ = answer("How do I register for PM Vishwakarma?")
    assert topic and evidence
    followup, _, _ = answer("Which documents do I need?", topic)
    assert followup == topic
    assert answer("Which documents do I need?") == (None, [], False)


def test_kisan_eligibility_example_uses_criteria():
    at = AppTest.from_file(str(s.ROOT / "app.py"), default_timeout=60).run()
    at.radio(key="nav").set_value("Ask PolicyAI").run()
    at.chat_input[0].set_value(
        "What are the eligibility requirements for PM-KISAN?"
    ).run()
    assert not at.exception
    assert any("own cultivable land" in item.value for item in at.markdown)
    assert any("institutional landholders" in item.value for item in at.markdown)


def test_student_aid_request_switches_topic_and_answers_both_parts():
    at = AppTest.from_file(str(s.ROOT / "app.py"), default_timeout=60).run()
    at.radio(key="nav").set_value("Ask PolicyAI").run()
    at.chat_input[0].set_value(
        "What are the eligibility requirements for PM-KISAN?"
    ).run()
    at.chat_input[0].set_value(
        "LIST ALL SCHEMES FOR FINANCIAL AID FOR STUDENT AND STEPS TO APPLY AND ELIGIBLITY REQIREMENT"
    ).run()
    assert not at.exception
    answer = at.chat_message[-1]
    assert any("80th percentile" in item.value for item in answer.markdown)
    assert any("Post-Matric" in item.value for item in answer.markdown)
    assert not any("land-ownership" in item.value for item in answer.markdown)


def test_farmer_discovery_gives_benefit_instead_of_unrelated_passages():
    at = AppTest.from_file(str(s.ROOT / "app.py"), default_timeout=60).run()
    at.radio(key="nav").set_value("Ask PolicyAI").run()
    at.chat_input[0].set_value(
        "list the scheme for farmer and aid taht can be provided?"
    ).run()
    assert not at.exception
    answer = "\n".join(item.value for item in at.chat_message[-1].markdown)
    assert "Kisan" in answer and "6,000 per year" in answer and "PDF page 2" in answer
    assert "Awas" not in answer and "utilisation certificate" not in answer.lower()


def test_chat_routes_unseen_multi_part_request():
    from core.conversation import requested_fields, structured_targets
    from ui.citizen import policies

    question = "What paperwork should a craftsperson bring, and where do I apply?"
    assert requested_fields(question) == ["Required documents", "Application process"]
    assert [p["title"] for p in structured_targets(question, 2, policies())] == [
        "PM Vishwakarma"
    ]

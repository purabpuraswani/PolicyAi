from ui.layout import page_header
import json
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from core import store as s, search
from ui.citizen import metrics, excerpt

TYPES = ["Unverified", "Official-source candidate", "Synthetic", "Official source"]


def token():
    value = st.session_state.get("admin", "")
    s.guard(value)
    return value


def count(sql):
    return next(iter(s.rows(sql)[0].values()))


def chart(title, sql):
    data = pd.DataFrame(s.rows(sql))
    st.subheader(title)
    if data.empty:
        st.caption("No recorded activity yet.")
    else:
        x, y = data.columns
        fig = px.bar(data, x=x, y=y, color_discrete_sequence=["#087F8C"])
        fig.update_layout(
            height=240,
            margin=dict(l=5, r=5, t=10, b=5),
            plot_bgcolor="white",
            paper_bgcolor="white",
        )
        st.plotly_chart(fig, use_container_width=True, key=title)


def dashboard():
    token()
    page_header(
        "Admin Dashboard",
        [
            "Check the draft count for policies awaiting review.",
            "Use the activity charts to track uploads and citizen requests.",
        ],
    )
    metrics(
        [("All policies", count("SELECT COUNT(*) FROM policies"))]
        + [
            (v, count(f"SELECT COUNT(*) FROM policies WHERE status='{v}'"))
            for v in ("Published", "Draft", "Archived")
        ]
    )
    metrics(
        [
            ("Uploaded PDFs", count("SELECT COUNT(*) FROM documents")),
            (
                "Parsed",
                count("SELECT COUNT(*) FROM documents WHERE processing='Parsed'"),
            ),
            (
                "Processing issues",
                count("SELECT COUNT(*) FROM documents WHERE processing!='Parsed'"),
            ),
            ("Indexed chunks", len(search.index()[0])),
        ]
    )
    for col, (name, page) in zip(
        st.columns(3),
        [
            ("Upload New Documents", "Upload Documents"),
            ("Review Pending Policies", "Review & Publish"),
            ("Manage Knowledge Base", "Knowledge Base"),
        ],
    ):
        col.button(name, on_click=lambda p=page: st.session_state.update(admin_page=p))
    a, b = st.columns(2)
    with a:
        chart(
            "Policies by category",
            "SELECT category,COUNT(*) AS policies FROM policies GROUP BY category",
        )
        chart(
            "Upload activity",
            "SELECT substr(uploaded,1,10) AS day,COUNT(*) AS documents FROM documents GROUP BY day",
        )
    with b:
        chart(
            "Document processing",
            "SELECT processing,COUNT(*) AS documents FROM documents GROUP BY processing",
        )
        chart(
            "Recommendation activity",
            "SELECT category,COUNT(*) AS requests FROM recommendation_events GROUP BY category",
        )
    for label, sql in [
        (
            "Recent uploads",
            "SELECT filename,processing,uploaded FROM documents ORDER BY id DESC LIMIT 8",
        ),
        (
            "Pending reviews",
            "SELECT filename,uploaded FROM documents WHERE status='Draft' AND processing='Parsed'",
        ),
        (
            "Recent publishing activity",
            "SELECT * FROM activity_logs WHERE action='Published' ORDER BY id DESC LIMIT 8",
        ),
    ]:
        st.subheader(label)
        st.dataframe(s.rows(sql), hide_index=True)
    st.caption(f"Knowledge base · version {search.version()}")


def upload():
    auth = token()
    page_header(
        "Upload Documents",
        [
            "Select one or more PDFs, then choose a policy for each file.",
            "Check the batch results before opening Review & Publish.",
        ],
    )
    shared = st.selectbox("Shared category", s.CATEGORIES)
    files = st.file_uploader(
        "Select policy PDFs", type="pdf", accept_multiple_files=True
    )
    options = {
        0: "Create a new policy",
        **{p["id"]: p["title"] for p in s.rows("SELECT * FROM policies")},
    }
    batch = []
    for i, f in enumerate(files):
        with st.expander(f.name, expanded=True):
            title = st.text_input(
                "Document title", Path(f.name).stem, key=f"ut{i}{f.name}"
            )
            policy = st.selectbox(
                "Attach to policy",
                list(options),
                format_func=options.get,
                key=f"up{i}",
                index=list(options).index(st.session_state.get("attach", 0))
                if st.session_state.get("attach", 0) in options
                else 0,
            )
            category = st.selectbox(
                "Category override",
                ["Use shared category", *s.CATEGORIES],
                key=f"uc{i}",
            )
            url = st.text_input("Source URL (optional)", key=f"uu{i}")
            date = st.text_input("Document version or date", key=f"ud{i}")
            typ = st.selectbox("Source classification", TYPES[:-1], key=f"uv{i}")
            batch.append(
                (
                    f,
                    title,
                    category if category in s.CATEGORIES else shared,
                    policy or None,
                    url,
                    date,
                    typ,
                )
            )
    if st.button("Process batch", type="primary", disabled=not files):
        out = []
        progress = st.progress(0)
        for i, (f, title, *args) in enumerate(batch, 1):
            try:
                if not title.strip():
                    raise ValueError("Enter a document title.")
                doc, status = s.ingest(auth, f.getvalue(), f.name, title, *args)
                row = s.rows(
                    "SELECT filename,size,pages,chars,processing,error,(SELECT COUNT(*) FROM chunks WHERE document_id=d.id) AS chunks FROM documents d WHERE id=?",
                    (doc,),
                )[0]
                out.append(dict(row, duplicate=status == "Duplicate"))
            except Exception as exc:
                out.append(dict(filename=f.name, error=str(exc), processing="Failed"))
            progress.progress(i / len(batch))
        st.session_state.batch_results = out
    if st.session_state.get("batch_results"):
        st.dataframe(st.session_state.batch_results, hide_index=True)


def review():
    auth = token()
    page_header(
        "Review & Publish",
        [
            "Compare the structured fields with the original PDF.",
            "Check the source and edition before publishing.",
        ],
    )
    available = s.rows(
        "SELECT d.*,p.title AS policy_name,p.category FROM documents d JOIN policies p ON d.policy_id=p.id WHERE processing='Parsed' ORDER BY (d.status='Draft') DESC,d.id DESC"
    )
    if not available:
        st.info("Upload a readable PDF to start a review.")
        return
    mapping = {d["id"]: d for d in available}
    doc = st.selectbox(
        "Document",
        list(mapping),
        format_func=lambda k: f"{mapping[k]['filename']} · {mapping[k]['status']}",
        key="review_id",
    )
    d = mapping[doc]
    tabs = st.tabs(
        [
            "Document Overview",
            "Original Extracted Text",
            "Structured Information",
            "Searchable Chunks",
            "Source Metadata",
        ]
    )
    with tabs[0]:
        st.subheader(d["title"])
        metrics(
            [("Pages", d["pages"]), ("Characters", d["chars"]), ("Status", d["status"])]
        )
        st.download_button(
            "Download original for comparison",
            (s.DATA / d["path"]).read_bytes(),
            d["filename"],
        )
    with tabs[1]:
        pages = s.rows(
            "SELECT page,raw FROM document_pages WHERE document_id=? ORDER BY page",
            (doc,),
        )
        number = st.number_input("PDF page", 1, len(pages), key=f"pg{doc}")
        st.text(pages[number - 1]["raw"])
    with tabs[2]:
        title = st.text_input("Policy name", d["policy_name"], key=f"rt{doc}")
        category = st.selectbox(
            "Policy category",
            s.CATEGORIES,
            index=s.CATEGORIES.index(d["category"]),
            key=f"rc{doc}",
        )
        fields = json.loads(d["fields"])
        for k in s.FIELDS:
            fields[k] = st.text_area(k, fields.get(k, ""), key=f"rf{doc}{k}")
        with st.expander("Verified mandatory constraints"):
            st.caption(
                "Enter numerical limits only after verifying a mandatory rule on a cited source page."
            )
            old = fields.get("_rules", {})
            rules = {}
            for key, label in [
                ("min_age", "Minimum age"),
                ("max_age", "Maximum age"),
                ("max_income", "Maximum annual household income (₹)"),
            ]:
                val = st.number_input(
                    label, min_value=0, value=old.get(key), key=f"rule{doc}{key}"
                )
                if val is not None:
                    rules[key] = val
            citation = st.number_input(
                "Source PDF page for these limits",
                min_value=1,
                max_value=d["pages"],
                value=old.get("page", 1),
                key=f"rulepage{doc}",
            )
            fields["_rules"] = dict(rules, page=citation) if rules else {}
    with tabs[3]:
        st.dataframe(
            s.rows(
                "SELECT id,page,section,text FROM chunks WHERE document_id=?", (doc,)
            ),
            hide_index=True,
        )
    with tabs[4]:
        url = st.text_input("Source URL", d["url"], key=f"ru{doc}")
        date = st.text_input("Document date", d["date"], key=f"rd{doc}")
        verification = st.selectbox(
            "Verification status",
            TYPES,
            index=TYPES.index(d["verification"]),
            key=f"rv{doc}",
        )
        st.caption(
            "Mark a source official only after checking the original publication. Keep fictional material labeled Synthetic."
        )
    for col, (label, status) in zip(
        st.columns(4),
        [
            ("Save Draft", "Draft"),
            ("Publish", "Published"),
            ("Reject", "Rejected"),
            ("Archive", "Archived"),
        ],
    ):
        if col.button(label, type="primary" if label == "Publish" else "secondary"):
            if verification == "Official source" and not url.startswith("https://"):
                st.error("Provide the verified HTTPS publication URL.")
            else:
                s.review(
                    auth, doc, status, title, category, fields, url, date, verification
                )
                st.session_state.notice = f"Saved {d['filename']} as {status}."
                st.rerun()


def manage():
    auth = token()
    page_header(
        "Policy Management",
        [
            "Select a policy to manage its sources or publication status.",
            "Archiving a policy hides all its documents from citizen search.",
        ],
    )
    q = st.text_input("Search policies")
    a, b = st.columns(2)
    cat = a.selectbox("Category filter", ["All", *s.CATEGORIES])
    status = b.selectbox("Status filter", ["All", "Published", "Draft", "Archived"])
    data = s.rows(
        """SELECT p.*,COUNT(DISTINCT d.id) AS documents,COUNT(CASE WHEN d.status='Published' AND p.status='Published' THEN k.id END) AS indexed_chunks,GROUP_CONCAT(DISTINCT d.verification) AS verification FROM policies p LEFT JOIN documents d ON d.policy_id=p.id LEFT JOIN chunks k ON k.document_id=d.id GROUP BY p.id"""
    )
    data = [
        p
        for p in data
        if q.lower() in p["title"].lower()
        and cat in ("All", p["category"])
        and status in ("All", p["status"])
    ]
    st.dataframe(data, hide_index=True)
    if not data:
        return
    p = st.selectbox("Manage policy", data, format_func=lambda r: r["title"])
    for col, (label, new) in zip(
        st.columns(3),
        [
            ("Unpublish", "Draft"),
            ("Archive policy", "Archived"),
            ("Restore published sources", "Published"),
        ],
    ):
        if col.button(label):
            s.policy_status(auth, p["id"], new)
            st.rerun()
    ds = s.rows("SELECT * FROM documents WHERE policy_id=?", (p["id"],))

    def attach():
        st.session_state.update(attach=p["id"], admin_page="Upload Documents")

    st.button("Attach supporting documents", on_click=attach)
    if ds:
        d = st.selectbox("Associated document", ds, format_func=lambda r: r["filename"])

        def edit():
            st.session_state.update(review_id=d["id"], admin_page="Review & Publish")

        st.button("Edit or publish document", on_click=edit)
        confirm = st.checkbox(
            "Confirm deletion of " + d["filename"], key=f"delete{d['id']}"
        )
        if st.button("Delete document", disabled=not confirm):
            s.delete_doc(auth, d["id"])
            st.rerun()


def knowledge():
    auth = token()
    page_header(
        "Knowledge Base",
        [
            "Test a question against the published passages.",
            "Download chunk metadata to inspect document IDs and page references.",
        ],
    )
    corpus, model, matrix = search.index()
    metrics(
        [
            ("Indexed policies", len({r["policy_id"] for r in corpus})),
            ("Indexed documents", len({r["document_id"] for r in corpus})),
            ("Passages", len(corpus)),
            ("Vocabulary", len(model.vocabulary_) if matrix is not None else 0),
        ]
    )
    st.caption(
        f"Index version {search.version()} · Last index rebuild (UTC) {s.rows('SELECT rebuilt FROM app_metadata')[0]['rebuilt']}"
    )
    if st.button("Rebuild Search Index"):
        s.rebuild(auth)
        st.rerun()
    frame = pd.DataFrame(
        [
            {
                k: r[k]
                for k in (
                    "id",
                    "policy_id",
                    "document_id",
                    "filename",
                    "section",
                    "page",
                )
            }
            for r in corpus
        ]
    )
    st.download_button(
        "Download chunk metadata",
        frame.to_csv(index=False),
        "indexed-chunks.csv",
        "text/csv",
    )
    q = st.text_input("Test the search index")
    if q:
        result = search.passages(q)[:5]
        if not result:
            st.info("No matching evidence.")
        for r in result:
            excerpt(r)


def analytics():
    token()
    page_header(
        "Analytics & Activity",
        [
            "Check no-match requests alongside the total number of searches.",
            "Use the activity log to trace document and publication changes.",
        ],
    )
    r = s.rows(
        "SELECT COUNT(*) AS requests,AVG(ms) AS ms, SUM(count=0) AS empty FROM recommendation_events"
    )[0]
    rate = count("SELECT AVG(processing='Parsed') FROM documents")
    metrics(
        [
            ("Requests", r["requests"]),
            ("Average latency", f"{r['ms']:.0f} ms" if r["ms"] is not None else "—"),
            ("No matches", r["empty"] or 0),
            ("Parsing success", f"{rate:.0%}" if rate is not None else "—"),
        ]
    )
    chart(
        "Most requested assistance",
        "SELECT category,COUNT(*) AS requests FROM recommendation_events GROUP BY category ORDER BY requests DESC",
    )
    chart(
        "Requests over time",
        "SELECT substr(timestamp,1,10) AS day,COUNT(*) AS requests FROM recommendation_events GROUP BY day",
    )
    st.subheader("Activity log")
    st.dataframe(
        s.rows(
            "SELECT timestamp,action,entity FROM activity_logs ORDER BY id DESC LIMIT 100"
        ),
        hide_index=True,
    )

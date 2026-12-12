from core import conversation
from ui.application import application, application_routes, present
from ui.layout import facts as show_facts, page_header
import json
import re
import streamlit as st
from core import store as s, search

VERIFY = "Eligibility requires additional verification."
QUESTIONS = [
    "What are the eligibility requirements for PM-KISAN?",
    "Which schemes support college students?",
    "What documents are required for the scholarship?",
    "Are there schemes for traditional artisans?",
    "What housing assistance schemes are available?",
]
DEMOS = {
    "College Student": (
        19,
        "College student",
        "Undergraduate",
        0,
        "Urban",
        "I am a college student from Maharashtra looking for a scholarship to continue my higher education.",
    ),
    "Farmer": (
        38,
        "Farmer",
        "Secondary school",
        1,
        "Rural",
        "Income support for farming families with cultivable land.",
    ),
    "Artisan": (
        32,
        "Artisan",
        "Secondary school",
        3,
        "Rural",
        "I make traditional crafts and need toolkit and artisan training support.",
    ),
    "Job Seeker": (
        23,
        "Job seeker",
        "Graduate",
        4,
        "Urban",
        "I want skill training, certification and help finding employment.",
    ),
    "Family Seeking Housing": (
        41,
        "Worker",
        "Secondary school",
        2,
        "Urban",
        "Our urban household needs affordable housing assistance.",
    ),
}


def policies():
    return s.rows("SELECT * FROM policies WHERE status='Published' ORDER BY title")


def docs(pid):
    return s.rows(
        "SELECT * FROM documents WHERE policy_id=? AND status='Published' AND processing='Parsed' ORDER BY id",
        (pid,),
    )


def goto(page):
    st.session_state.nav = page


def metrics(items):
    for col, (name, val) in zip(st.columns(len(items)), items):
        with col.container(border=True):
            st.metric(name, val)


def excerpt(row):
    st.caption(
        f"{row['title']} · {row['filename']} · PDF page {row['page']} · {row['similarity']:.0%} similarity"
    )
    st.write(row["text"])


def card(p, result=None):
    pid = p["id"]
    documents = docs(pid)
    if not documents:
        return
    fields = {}
    for d in reversed(documents):
        fields.update({k: v for k, v in json.loads(d["fields"]).items() if v})
    with st.container(border=True):
        st.caption(
            p["category"].upper()
            + "   /   "
            + " · ".join(dict.fromkeys(d["verification"] for d in documents))
        )
        st.subheader(p["title"])
        profile = st.session_state.get("last_profile", {}) if result else {}
        facts = []

        def source_fact(label, keys):
            for field in keys:
                value = fields.get(field, "")
                if not present(value):
                    continue
                citation = re.search(r"\[p\. (\d+)\]$", value)
                clean = re.sub(r"\s*\[p\. \d+\]$", "", value)
                clean = re.sub(
                    r"^(?:[\d.]+\s+)?(?:Objectives?|Overview|Benefits|Eligibility(?: for Scholarship)?|About the scheme|Background)\b[ :.-]*(?:i\.\s*)?",
                    "",
                    clean,
                    flags=re.I,
                )
                sentence = re.split(r"(?<=[.!?;])\s+(?=[A-Z0-9])", clean, maxsplit=1)[
                    0
                ].strip(" ;")
                if not 8 <= len(sentence) <= 240:
                    continue
                source = next(
                    d for d in documents if json.loads(d["fields"]).get(field) == value
                )
                note = (
                    f"{source['filename']} · PDF page {citation[1]}" if citation else ""
                )
                if (
                    sentence
                    == "To provide financial assistance to meritorious students from poor families to meet a part of their day-to-day expenses while pursuing higher studies."
                ):
                    sentence = "Helps students with strong academic results from low-income families cover some everyday costs of higher education."
                if sentence.startswith(
                    "Students who are above 80th percentile of successful candidates in the relevant stream from the respective Board"
                ):
                    sentence = "Check whether your Class XII result was above the 80th percentile among successful candidates in your stream and board."
                facts.append((label, sentence, note))
                return True
            return False

        if not source_fact("What it offers", ("Benefits", "Objectives", "Overview")):
            source_fact("Who it supports", ("Beneficiaries",))
        if result and result["category"]:
            facts.append(
                (
                    "Why it matched",
                    f"You asked for support in {p['category'].lower()}.",
                    "",
                )
            )
        if result:
            source_fact("One criterion to check", ("Eligibility",))
        show_facts(facts)
        if result:
            violations = []
            for d in documents:
                limits = json.loads(d["fields"]).get("_rules", {})
                for key, field in [
                    ("min_age", "age"),
                    ("max_age", "age"),
                    ("max_income", "income"),
                ]:
                    val = profile.get(field)
                    if (
                        key in limits
                        and val is not None
                        and (
                            val < limits[key] if key == "min_age" else val > limits[key]
                        )
                    ):
                        violations.append(
                            f"{key.replace(chr(95), chr(32))} {limits[key]} · {d['filename']} p. {limits['page']}"
                        )
            if violations:
                st.warning("Potentially ineligible · " + " / ".join(violations))
            else:
                st.caption(VERIFY)
            with st.expander(f"Why this matched · {result['score']:.0%} relevance"):
                for key in ["text", "category", "profile", "score"]:
                    value = result[key]
                    st.write(
                        {
                            "text": "Text similarity",
                            "category": "Category relevance",
                            "profile": "Profile match",
                            "score": "Final ranking score",
                        }[key],
                        f"{value:.1%}" if value is not None else "Unavailable",
                    )
                for r in result["evidence"]:
                    st.caption(f"{r['filename']} · PDF page {r['page']}")
                    with st.expander(f"Read passage {r['id']}"):
                        st.write(r["text"])
        application(documents)
        detail_labels = {
            "Beneficiaries": "Who can apply",
            "Eligibility": "Eligibility requirements",
            "Exclusions": "Who is excluded",
            "Benefits": "Benefits",
            "Required documents": "Documents to prepare",
        }

        def source_name(doc):
            name = doc["filename"].lower()
            if "faq" in name:
                return "Frequently asked questions"
            if "guid" in name:
                return "Scheme guidelines"
            return doc["title"] or doc["filename"]

        details = []
        for field, label in detail_labels.items():
            entries = {}
            for doc in documents:
                text = json.loads(doc["fields"]).get(field)
                if present(text):
                    text, _, page = text.partition(" [p. ")
                    citation = source_name(doc)
                    if page:
                        citation += " · PDF page " + page.rstrip("]")
                    entries.setdefault(text, citation)
            if entries:
                details.append((label, entries))
        if details:
            with st.expander("Scheme details"):
                for label, entries in details:
                    st.markdown("**" + label + "**")
                    for text, citation in entries.items():
                        st.write(text)
                        st.caption(citation)
        with st.expander(f"Source documents ({len(documents)})"):
            for d in documents:
                name = source_name(d)
                st.markdown("**" + name + "**")
                st.caption(
                    " · ".join(
                        filter(
                            None, [d["verification"], d["date"], f"{d['pages']} pages"]
                        )
                    )
                )
                if d["url"].startswith(("https://", "http://")):
                    st.link_button("Open " + name.lower(), d["url"])
                path = s.DATA / d["path"]
                if path.exists():
                    st.download_button(
                        "Download " + name.lower(),
                        path.read_bytes(),
                        d["filename"],
                        "application/pdf",
                        key=f"pdf{d['id']}",
                    )
        saved = st.session_state.setdefault("bookmarks", set())
        if st.button(
            "Remove bookmark" if pid in saved else "Bookmark",
            icon=":material/bookmark:",
            key=f"save{pid}",
        ):
            saved.symmetric_difference_update({pid})
            st.rerun()


def home():
    st.markdown(
        '<div class="hero"><small>CITIZEN PORTAL</small><h1>Find the right government schemes for your future.</h1><p>Discover personalized government policy recommendations, understand eligibility requirements and access verified source documents in one place.</p></div>',
        unsafe_allow_html=True,
    )
    a, b, _ = st.columns([1, 1, 2])
    a.button(
        "Find My Schemes",
        type="primary",
        on_click=goto,
        args=("Find My Schemes",),
        use_container_width=True,
    )
    b.button(
        "Ask PolicyAI",
        on_click=goto,
        args=("Ask PolicyAI",),
        use_container_width=True,
    )
    items = policies()
    corpus, _, _ = search.index()
    official = {
        r["policy_id"] for r in corpus if r["verification"] == "Official source"
    }
    metrics(
        [
            ("Government schemes", len(official)),
            ("Policy documents", len({r["document_id"] for r in corpus})),
            ("Categories", len({p["category"] for p in items})),
            ("Searchable passages", len(corpus)),
        ]
    )
    st.header("Browse by category")
    categories = s.CATEGORIES[:-1]
    if any(policy["category"] == "Other" for policy in items):
        categories = [*categories, "Other"]
    for i, category in enumerate(categories):
        if i % 3 == 0:
            cols = st.columns(3)
        count = sum(p["category"] == category for p in items)
        with cols[i % 3].container(border=True):
            st.markdown("**" + category + "**")
            st.caption(f"{count} published")

            def browse(cat=category):
                st.session_state.home_category = cat

            st.button(
                "Browse", key="browse" + category, on_click=browse, disabled=not count
            )
    selected = st.session_state.get("home_category")
    if selected:
        st.subheader(selected)
        st.button(
            "Clear category",
            on_click=lambda: st.session_state.pop("home_category", None),
        )
        for policy in items:
            if policy["category"] == selected:
                card(policy)
    st.header("How it works")
    for col, label in zip(
        st.columns(3),
        [
            "Tell us about yourself.",
            "Let PolicyAI find relevant schemes.",
            "Understand benefits and application requirements.",
        ],
    ):
        with col.container(border=True):
            show_facts([(label, "", "")])
    if not selected:
        st.header("Featured policies")
        for p in items[:2]:
            card(p)


def fill(name):
    age, occupation, education, cat, area, needs = DEMOS[name]
    st.session_state.update(
        dict(
            age=age,
            occupation=occupation,
            education=education,
            category=s.CATEGORIES[cat],
            area=area,
            needs=needs,
            state="Maharashtra",
            income=None,
            employment="",
        )
    )


def find():
    page_header(
        "Find My Schemes",
        [
            "Choose a sample profile or enter your own details.",
            "Describe the help you need in your own words.",
        ],
    )
    cols = st.columns(5)
    for col, label in zip(cols, DEMOS):
        col.button(label, on_click=fill, args=(label,))
    with st.form("profile"):
        st.subheader("Personal profile")
        a, b, c = st.columns(3)
        a.number_input("Age", 0, 120, value=None, key="age")
        b.text_input("State or Union Territory", key="state")
        c.selectbox("Residence", ["", "Rural", "Urban"], key="area")
        a.text_input("Occupation", key="occupation")
        b.text_input("Education level", key="education")
        st.subheader("Financial profile")
        a, b = st.columns(2)
        a.number_input(
            "Annual household income in ₹ (optional)",
            min_value=0,
            value=None,
            key="income",
        )
        b.text_input("Employment status (optional)", key="employment")
        st.subheader("Assistance requirements")
        st.selectbox("Assistance category", ["", *s.CATEGORIES], key="category")
        st.text_area("What support are you looking for?", key="needs")
        run = st.form_submit_button("Discover Matching Schemes", type="primary")
    if run:
        profile = {
            k: st.session_state[k].strip()
            for k in (
                "occupation",
                "education",
                "area",
                "category",
                "needs",
                "employment",
            )
        }
        if not any(profile[k] for k in ("occupation", "category", "needs")):
            st.info("Enter an occupation, assistance category or description.")
            return
        profile.update(age=st.session_state.age, income=st.session_state.income)
        st.session_state.last_profile = profile
    if "last_profile" in st.session_state:
        results = search.recommend(st.session_state.last_profile, log=run)
        st.header("Your matches")
        st.caption(
            "Scores measure relevance. Eligibility requires checking the cited rules."
        )
        if results:
            lines = ["PolicyAI recommendation report", VERIFY]
            for match in results:
                best = match["evidence"][0]
                lines.extend(
                    [
                        "",
                        best["title"],
                        f"Relevance {match['score']:.1%}",
                        best["category"],
                    ]
                )
                for source in match["evidence"]:
                    lines.append(f"{source['filename']} · PDF page {source['page']}")
                    lines.append(source["text"])
            st.download_button(
                "Download recommendation report",
                "\n".join(lines),
                "policyai-matches.txt",
            )
        public = {p["id"]: p for p in policies()}
        for result in results:
            card(public[result["policy"]], result)
        if not results:
            st.info(
                "No matching schemes were found. Try describing the assistance in different words."
            )


def student_aid_reply():
    corpus, _, _ = search.index()
    matches = {
        row["policy_id"]
        for row in corpus
        if row["category"] == "Education and Scholarships"
        and re.search(
            r"\b(scholarships?|financial aid|financial assistance|fee waiver)\b",
            row["text"],
            re.I,
        )
    }
    if not matches:
        st.write(
            "I found no student financial aid schemes in the published collection."
        )
        return None
    st.write(
        f"Student financial aid schemes in PolicyAI’s published collection ({len(matches)})"
    )
    for policy in policies():
        if policy["id"] not in matches:
            continue
        documents = docs(policy["id"])
        st.markdown("**" + policy["title"] + "**")
        st.markdown("**Eligibility for a fresh application**")
        faq = next(
            (
                doc
                for doc in documents
                if doc["hash"]
                == "6f45193573e170b603e05d76ac671f8c0a2d299b4a46e8dc841cfab7761ac4eb"
            ),
            None,
        )
        if faq:
            st.markdown(
                "- Score above the 80th percentile among successful Class XII candidates in your stream and board.\n"
                "- Enter the first year of a regular undergraduate degree. Distance, correspondence and diploma courses are excluded.\n"
                "- Have annual family income of ₹4.5 lakh or less.\n"
                "- Receive no other scholarship or fee reimbursement.\n"
                "- Apply without a gap after Class XII."
            )
            st.markdown(
                f"[Scholarship FAQ 2025–26 · PDF page 1]({faq['url']}#page=1) · [Fresh applicant guidance · PDF page 3]({faq['url']}#page=3)"
            )
        else:
            for doc in documents:
                criterion = json.loads(doc["fields"]).get("Eligibility")
                if present(criterion):
                    st.write(criterion)
                    st.caption(doc["filename"])
                    break
            else:
                st.caption(
                    "Eligibility details could not be verified from the published documents."
                )
        if application_routes(documents):
            application(documents, expanded=True)
        else:
            st.caption(
                "Application steps could not be verified from the published documents."
            )
    return next(iter(matches)) if len(matches) == 1 else None


def farmer_aid_reply():
    matches = [policy for policy in policies() if policy["category"] == "Agriculture"]
    if not matches:
        st.write("There are no published agriculture schemes in PolicyAI’s collection.")
        return None
    st.write(f"Farmer support in PolicyAI’s published collection ({len(matches)})")
    for policy in matches:
        st.markdown(f"**{policy['title']}**")
        documents = docs(policy["id"])
        for document in documents:
            reviewed = conversation.BENEFIT_FACTS.get(document["hash"])
            if reviewed:
                amount, benefit, page = reviewed
                st.markdown(f"**Aid available · {amount}**")
                st.write(benefit)
                st.markdown(
                    f"[Operational guidelines, June 2019 · PDF page {page}]({document['url']}#page={page})"
                )
                break
        else:
            benefit = next(
                (
                    value
                    for document in documents
                    if present(value := json.loads(document["fields"]).get("Benefits"))
                ),
                None,
            )
            if benefit:
                show_facts([("Aid available", benefit, "")])
            else:
                st.caption(
                    "The published records do not specify the aid amount or benefit."
                )
    return matches[0]["id"] if len(matches) == 1 else None


def structured_reply(question, previous, published, fields):
    targets = conversation.structured_targets(question, previous, published)
    if not targets:
        st.write(
            "I couldn’t identify a published scheme for that request. Name the scheme or tell me who needs support."
        )
        return None
    for policy in targets:
        st.markdown(f"**{policy['title']}**")
        documents = docs(policy["id"])
        for field in fields:
            if field == "Application process" and application_routes(documents):
                application(documents, expanded=True)
                continue
            st.markdown(f"**{field}**")
            for document in documents:
                value = json.loads(document["fields"]).get(field)
                if present(value):
                    st.write(value.strip())
                    st.caption(f"Source · {document['filename']}")
                    break
            else:
                st.caption(
                    "I couldn’t verify this detail from the published documents."
                )
    return targets[0]["id"] if len(targets) == 1 else None


def chat():
    page_header(
        "Ask PolicyAI",
        [
            "Ask a specific question or choose an example.",
            "Open a cited passage to read the surrounding text.",
        ],
    )
    prompt = None
    with st.expander("Example questions"):
        for q in QUESTIONS:
            if st.button(q):
                prompt = q
    history = st.session_state.setdefault("questions", [])
    if st.button("Clear Conversation"):
        history.clear()
    prompt = st.chat_input("Ask about a policy or requirement") or prompt
    if prompt:
        history.append(prompt)
    topic = None
    published = policies()
    published_titles = {p["id"]: p["title"] for p in published}
    for q in history:
        st.chat_message("user").write(q)
        with st.chat_message("assistant"):
            if conversation.asks_for_student_aid(q):
                topic = student_aid_reply()
                continue
            if conversation.farmer_benefits_question(q) and not re.search(
                r"\b(eligibility|eligible|qualify|apply|register|documents?)\b", q, re.I
            ):
                topic = farmer_aid_reply()
                continue
            fields = conversation.requested_fields(q)
            targets = conversation.structured_targets(q, topic, published)
            if len(fields) > 1 or (fields and len(targets) != 1):
                topic = structured_reply(q, topic, published, fields)
                continue
            previous = targets[0]["id"] if fields and targets else topic
            topic, evidence, waiver_question = conversation.answer(q, previous)
            topic_documents = docs(topic) if topic else []
            kisan = conversation.kisan_eligibility(q, topic_documents)
            if kisan:
                st.caption(published_titles[topic])
                st.write(
                    "The June 2019 PM-KISAN guidelines cover farmer families that own cultivable land recorded by their State or Union Territory."
                )
                st.markdown(
                    "- A family means the husband, wife and minor children.\n"
                    "- Exclusions include institutional landholders and families with a member in certain public offices or government jobs, certain pensioners, income-tax payers, or specified practising professionals.\n"
                    "- The guidelines describe exceptions to the land-record rule for the North-East and Jharkhand."
                )
                st.caption(
                    "Source · Revised PM-KISAN Operational Guidelines, June 2019 · PDF pages 2–3"
                )
                with st.expander(
                    "Read the eligibility and exclusions in the guidelines"
                ):
                    for page in s.rows(
                        "SELECT page,clean FROM document_pages WHERE document_id=? AND page BETWEEN 2 AND 3 ORDER BY page",
                        (kisan["id"],),
                    ):
                        st.markdown(f"**PDF page {page['page']}**")
                        st.text(page["clean"])
                continue
            application_question = re.search(
                r"\b(how|where|steps?|process|procedure)\b.*\b(apply|register|submit|registration|application)\b",
                q,
                re.I,
            )
            document_question = re.search(r"\b(documents?|paperwork|proof)\b", q, re.I)
            routes = (
                application_routes(topic_documents)
                if topic and (application_question or document_question)
                else {}
            )
            if document_question and not application_question:
                document_routes = {}
                for route, (document, steps) in routes.items():
                    preparation = [
                        step
                        for step in steps
                        if step[0].startswith(
                            ("Prepare", "Gather", "If you have no ration card")
                        )
                    ]
                    if preparation:
                        document_routes[route] = (document, preparation)
                routes = document_routes
            if routes:
                st.caption(published_titles[topic])
                for route, (document, steps) in routes.items():
                    st.markdown("**" + route + "**")
                    for number, (step, page) in enumerate(steps, 1):
                        st.write(f"{number}. {step}")
                        if page:
                            label = f"{document['filename']} · PDF viewer page {page}"
                            if document["url"].startswith("https://"):
                                st.markdown(
                                    f"[{label}]({document['url'].split('#')[0]}#page={page})"
                                )
                            else:
                                st.caption(label)
                continue
            if fields and fields != ["Benefits"]:
                topic = structured_reply(q, previous, published, fields)
                continue
            if (
                fields == ["Benefits"]
                and targets
                and "Scholarship" not in targets[0]["title"]
            ):
                topic = structured_reply(q, previous, published, fields)
                continue
            if evidence:
                groups = {}
                for row in evidence:
                    groups.setdefault(row["policy_id"], []).append(row)
                for policy_id, sources in groups.items():
                    primary = sources[0]
                    documents = {d["id"]: d for d in docs(policy_id)}
                    pages = [
                        s.rows(
                            "SELECT clean FROM document_pages WHERE document_id=? AND page=?",
                            (item["document_id"], item["page"]),
                        )[0]["clean"]
                        for item in sources
                    ]
                    text = conversation.source_answer(primary, pages[0], q)
                    lead, points = conversation.format_reply(
                        text, q, documents[primary["document_id"]]["hash"]
                    )
                    st.caption(primary["title"])
                    st.caption("Relevant passage from the published source")
                    st.write(lead)
                    if points:
                        st.markdown("\n".join("- " + point for point in points))
                    if waiver_question:
                        st.caption(
                            "The FAQ gives scholarship amounts. It does not specify a tuition-fee waiver here."
                        )
                    st.caption(
                        f"Source · {primary['filename']} · PDF viewer page {primary['page']}"
                    )
                    with st.expander("Read the supporting pages"):
                        for item, page in zip(sources, pages):
                            st.markdown(
                                f"**{item['filename']} · PDF page {item['page']}**"
                            )
                            st.text(page)
            else:
                if topic:
                    st.write(
                        f"I couldn't verify that detail for {published_titles[topic]} in the available sources."
                    )
                else:
                    st.write(
                        "Which scheme are you asking about? Tell me its name and what you need to know."
                    )


def saved():
    page_header(
        "Saved Policies",
        [
            "Bookmarks stay in this browser session.",
            "Download a summary to keep your shortlist.",
        ],
    )
    items = [
        p for p in policies() if p["id"] in st.session_state.get("bookmarks", set())
    ]
    if not items:
        st.info(
            "Bookmark a scheme from Home or your matches to keep it here for this session."
        )
        st.button("Find My Schemes", on_click=goto, args=("Find My Schemes",))
    else:
        st.download_button(
            "Download saved-policy summary",
            "\n\n".join(
                p["title"]
                + "\n"
                + p["category"]
                + "\n"
                + "\n".join(d["filename"] for d in docs(p["id"]))
                for p in items
            ),
            "saved-policies.txt",
        )
        for p in items:
            card(p)

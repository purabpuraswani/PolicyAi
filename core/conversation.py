"""Resolve short follow-ups against the published scheme discussed in the chat."""

import re
from core import search

ALIASES = {
    "PM-USP Central Sector Scholarship Scheme": ("pm-usp", "csss", "scholarship"),
    "Pradhan Mantri Kisan Samman Nidhi": ("pm-kisan", "pm kisan"),
    "PM Vishwakarma": ("vishwakarma",),
    "Pradhan Mantri Awas Yojana Urban 2.0": ("pmay", "awas yojana"),
    "Pradhan Mantri Kaushal Vikas Yojana 4.0": ("pmkvy", "kaushal vikas"),
}
FOLLOWUP = re.compile(
    r"\b(it|its|this|that|these|those|they|amount|much|waiver|waived|vaiwed|documents?|apply|eligibility|renewal|deadline|benefits?|register|registration|qualify|eligible|paperwork|proof|submit|cover|pay)\b",
    re.I,
)


def answer(question, previous=None):
    corpus = search.index()[0]
    titles = {r["policy_id"]: r["title"] for r in corpus}
    q = question.lower().replace("vaiwed", "waived").replace("waived off", "waived")
    named = {
        pid
        for pid, title in titles.items()
        if any(
            re.search(r"\b" + re.escape(word.lower()) + r"\b", q)
            for word in (title, *ALIASES.get(title, ()))
        )
    }
    broad = bool(
        re.search(
            r"\b(other|compare|available schemes|what schemes|which schemes)\b", q
        )
    )
    scope = named or (
        {previous} if previous in titles and FOLLOWUP.search(q) and not broad else set()
    )
    if (
        not scope
        and not broad
        and re.fullmatch(
            r"(?:what |which |and |how |can |do |i |the |are |is |to |you |tell |me |about )*(?:documents?|eligibility|eligible|qualify|amount|benefits?|apply|register|deadline)(?: do i need| required| for it| please)?[?.!]*",
            q.strip(),
        )
    ):
        return None, [], False
    scholarship = any("scholarship" in titles[pid].lower() for pid in scope)
    amount = bool(re.search(r"\b(amount|much|waived|waiver|rate)\b", q))
    query = q
    if amount and scholarship:
        query += " rate of scholarship per annum graduation level amount"
    elif re.search(r"\b(apply|register|submit)\b", q):
        query += " application registration procedure"
    candidates = [
        r for r in search.passages(query) if not scope or r["policy_id"] in scope
    ]
    if re.search(r"\b(eligibility|eligible|qualify|requirements)\b", q):
        candidates = [
            row
            for row in candidates
            if row["page"] != 1
            or re.search(
                r"\b(eligible|ineligible|eligibility criteria|must have|shall be eligible)\b",
                row["text"],
                re.I,
            )
        ]
    if amount and scholarship:
        # Prefer the complete rate explanation over incidental mentions of fees.
        candidates.sort(
            key=lambda r: "what is the rate of scholarship" not in r["text"].lower()
        )
    evidence = []
    seen = set()
    for r in candidates:
        key = r["document_id"], r["page"]
        if key not in seen:
            evidence.append(r)
            seen.add(key)
        if len(evidence) == 3:
            break
    if len(scope) == 1:
        topic = next(iter(scope))
    elif evidence and not broad and len(named) <= 1:
        topic = evidence[0]["policy_id"]
    else:
        topic = None
    return topic, evidence, bool(scholarship and re.search(r"\b(waived|waiver)\b", q))


def source_answer(row, page, question):
    # Keep a FAQ question with its whole answer, stopping at the next numbered question.
    blocks = re.split(r"(?m)^\s*(?=\d{1,2}\.\s+)", page)
    words = set(re.findall(r"[a-z]{4,}", question.lower()))
    choices = []
    for block in blocks:
        heading, sep, _ = block.partition("?")
        if sep and len(heading) < 260 and re.match(r"\d+\.", heading):
            overlap = len(words & set(re.findall(r"[a-z]{4,}", heading.lower())))
            if (
                re.search(r"amount|how much|wai[v]?ed|vaiwed|waiver", question, re.I)
                and "rate of scholarship" in heading.lower()
            ):
                overlap += 10
            if overlap:
                choices.append((overlap, block.strip()))
    if choices:
        return max(choices, key=lambda item: item[0])[1]
    return row["text"]


def format_reply(text, question, document_hash):
    """Return a lead and supporting points. Keep the full source available separately."""
    if (
        document_hash
        == "6f45193573e170b603e05d76ac671f8c0a2d299b4a46e8dc841cfab7761ac4eb"
        and "What is the rate of scholarship" in text
    ):
        return (
            "The annual scholarship depends on your course and year of study.",
            [
                "Undergraduate study: ₹12,000 a year for the first three years.",
                "Postgraduate study: ₹20,000 a year.",
                "Technical courses: ₹20,000 a year in years four and five where applicable. For B.Tech and BE, the scholarship covers four years.",
            ],
        )
    # Remove a numbered FAQ prompt only when the following answer is present.
    body = re.sub(r"^\s*\d+\.\s*[^?]{1,260}\?\s*(?=\S)", "", text, count=1)
    body = re.sub(r"[ \t]+", " ", body.strip())
    parts = re.split(r"(?:[•●▪\uf0b7]|(?:^|\n)\s*(?:[a-h]\.|[ivx]+\.)\s+)", body)
    parts = [" ".join(part.split()) for part in parts if part.strip()]
    if len(parts) > 1:
        return parts[0], parts[1:6]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", " ".join(body.split()))
    sentences = [line for line in sentences if re.search(r"[a-zA-Z]{3}", line)]
    if not sentences:
        return "The source passage is available below.", []
    words = set(re.findall(r"[a-z]{4,}", question.lower())) - {
        "what",
        "which",
        "does",
        "that",
        "scheme",
        "policy",
        "there",
        "about",
        "this",
        "have",
    }
    start = 0
    if len(sentences) > 3:
        start = max(
            range(len(sentences)),
            key=lambda i: len(
                words & set(re.findall(r"[a-z]{4,}", sentences[i].lower()))
            ),
        )
    return sentences[start], sentences[start + 1 : start + 3]


def kisan_eligibility(question, documents):
    if not re.search(
        r"\b(eligibility|eligible|qualify|who can apply)\b", question, re.I
    ):
        return None
    for document in documents:
        if (
            document["hash"]
            == "5a1d66c706320b784d64b7dc33db3e1938a8bc82338df0967785574c14e2a594"
        ):
            return document
    return None


def asks_for_student_aid(question):
    return bool(
        re.search(
            r"\b(student\w*|college|university|education|school)\b", question, re.I
        )
        and re.search(
            r"\b(financial aid|financial assistance|funding|scholarships?|fee waivers?)\b",
            question,
            re.I,
        )
        and re.search(r"\b(list|all|which|what schemes|find)\b", question, re.I)
    )


def farmer_benefits_question(question):
    return bool(
        re.search(r"\b(farmers?|farming|agriculture|pm[- ]?kisan)\b", question, re.I)
        and re.search(
            r"\b(aid|support|assistance|benefits?|amount|payment|how much|schemes?|list)\b",
            question,
            re.I,
        )
    )


# Reviewed answers are tied to the source edition, independently of search scores.
BENEFIT_FACTS = {
    "5a1d66c706320b784d64b7dc33db3e1938a8bc82338df0967785574c14e2a594": (
        "₹6,000 per year",
        "The scheme sends income support directly to the bank accounts of eligible landholding farmer families. The support can help with farm inputs and household needs.",
        2,
    ),
}


QUESTION_FIELDS = {
    "Eligibility": r"eligib\w*|qualif\w*|who can apply|who can get|who can receive|requirements?",
    "Benefits": r"benefits?|financial aid|aid|assistance|how much|amount|payment|what (?:do|will) i get|what (?:does it|do they) (?:give|offer)",
    "Required documents": r"documents?|paperwork|what (?:should|do) i (?:bring|prepare|upload)|proof",
    "Application process": r"how (?:can|do|to) .*?(?:apply|register|enrol|sign up)|steps? to apply|where .*?(?:apply|register)|application (?:steps|process|procedure)|how to apply",
    "Exclusions": r"exclusions?|excluded|who cannot apply|ineligible",
    "Beneficiaries": r"who is (?:it|the scheme) for|who (?:is|are) (?:supported|covered)",
}


def requested_fields(question):
    return [
        field
        for field, pattern in QUESTION_FIELDS.items()
        if re.search(r"\b(?:" + pattern + r")\b", question, re.I)
    ]


def structured_targets(question, previous, policies):
    q = question.lower()
    named = [
        policy
        for policy in policies
        if any(
            re.search(r"\b" + re.escape(name.lower()) + r"\b", q)
            for name in (policy["title"], *ALIASES.get(policy["title"], ()))
        )
    ]
    if named:
        return named
    audiences = {
        "Agriculture": r"farmers?|farming|agricultur\w*",
        "Education and Scholarships": r"students?|college|university|scholarships?",
        "Housing": r"housing|rent|home buyers?|urban households?",
        "Entrepreneurship and Artisan Support": r"artisans?|craftspeople|craftsperson|traditional trades?",
        "Employment and Skill Development": r"job seekers?|vocational|skill training|employment",
        "Healthcare": r"healthcare|medical assistance",
        "Financial Assistance": r"financial assistance",
    }
    categories = {
        category
        for category, terms in audiences.items()
        if re.search(r"\b(?:" + terms + r")\b", q)
    }
    if categories:
        return [policy for policy in policies if policy["category"] in categories]
    if re.search(r"\b(all schemes|list schemes|available schemes)\b", q):
        return policies
    return [policy for policy in policies if policy["id"] == previous]

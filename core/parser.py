import os
import re
from collections import Counter

import pymupdf

HEADINGS = {
    "Overview": "overview|introduction|background|about the scheme",
    "Objectives": "objectives?(?: of the scheme)?|aims?",
    "Beneficiaries": "target (?:group|beneficiaries)|beneficiaries",
    "Eligibility": "eligibility(?: criteria| conditions| for scholarship)?|eligible beneficiaries",
    "Exclusions": "exclusions?|exclusion criteria",
    "Benefits": "benefits?(?: under the scheme)?|financial assistance|rate of scholarship|benefits under pm vishwakarma",
    "Required documents": "documents required|required documents|supporting documents|documents to be submitted",
    "Application process": "application (?:process|procedure)|how to apply|procedure for application|application for enrolment",
}
PATTERNS = [
    (field, re.compile(r"^(?:[\d.()]+\s*)?(?:" + pattern + r")\s*[:.\-]?\s*$", re.I))
    for field, pattern in HEADINGS.items()
]


def parse(data):
    if len(data) > int(os.getenv("POLICYAI_MAX_MB", "45")) * 1024**2:
        raise ValueError("File exceeds the size limit.")
    if not data.startswith(b"%PDF-"):
        raise ValueError("Missing PDF signature.")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise ValueError("Password-protected PDF.")
            if len(pdf) > int(os.getenv("POLICYAI_MAX_PAGES", "500")):
                raise ValueError("Page limit exceeded.")
            raw_pages = [page.get_text(sort=True) for page in pdf]
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Unreadable or corrupted PDF.") from exc
    if not any(re.search(r"[^\W\d_]{3}", raw) for raw in raw_pages):
        raise ValueError("Requires OCR: no readable text.")
    lines = [
        [re.sub(r"\s+", " ", s).strip() for s in raw.splitlines() if s.strip()]
        for raw in raw_pages
    ]
    edges = Counter(line for page in lines for line in set(page[:1] + page[-1:]))
    repeated = {s for s, n in edges.items() if n >= max(3, len(lines) * 0.6)}
    pages, chunks, fields = [], [], {}
    size = max(10, int(os.getenv("POLICYAI_CHUNK_WORDS", "250")))
    overlap = min(size - 1, max(0, int(os.getenv("POLICYAI_OVERLAP", "40"))))
    section = "General"
    for number, (raw, lineset) in enumerate(zip(raw_pages, lines), 1):
        cleaned = [s for s in lineset if s not in repeated and not s.isdecimal()]
        pages.append((raw, "\n".join(cleaned)))
        blocks = []
        for line in cleaned:
            heading = next((name for name, p in PATTERNS if p.fullmatch(line)), None)
            if heading:
                section = heading
                blocks.append((section, []))
            if not blocks:
                blocks.append((section, []))
            blocks[-1][1].append(line)
        for label, body in blocks:
            words = " ".join(body).split()
            for i in range(0, len(words), size - overlap):
                excerpt = " ".join(words[i : i + size])
                chunks.append((number, label, excerpt))
                if label != "General" and label not in fields and len(words) > 4:
                    fields[label] = f"{excerpt[:850]} [p. {number}]"
                if i + size >= len(words):
                    break
    return pages, chunks, fields

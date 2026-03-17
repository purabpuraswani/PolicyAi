import json
import re
from io import BytesIO

from pypdf import PdfReader

from app.services.llm import generate_text_with_gemini


def _extract_text_from_pdf(file_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(file_bytes))
    chunks: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            chunks.append(text.strip())
    return "\n".join(chunks)


def _extract_text_from_plain(file_bytes: bytes) -> str:
    return file_bytes.decode("utf-8", errors="ignore")


def _fallback_simplify_to_bullets(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return ["Could not read policy text clearly. Please upload a clearer PDF or text file."]

    if cleaned.startswith("[") or cleaned.startswith("{"):
        try:
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                parsed = [parsed]
            if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                bullets: list[str] = []
                for item in parsed[:6]:
                    name = item.get("scheme_name") or item.get("title") or "Policy"
                    category = item.get("category") or "General"
                    benefits = item.get("benefits") or []
                    benefit_text = benefits[0] if isinstance(benefits, list) and benefits else item.get("summary")
                    eligibility = item.get("eligibility") if isinstance(item.get("eligibility"), dict) else {}
                    location = eligibility.get("location") if isinstance(eligibility, dict) else None
                    bullets.append(
                        f"{name}: Category {category}. Key benefit: {benefit_text or 'See official details'}."
                        f"{' Location: ' + str(location) + '.' if location else ''}"
                    )
                if bullets:
                    return bullets
        except json.JSONDecodeError:
            pass

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    filtered = [item.strip() for item in sentences if len(item.strip()) > 35]
    selected = filtered[:8] if filtered else [cleaned[:240]]
    return [f"{item.rstrip('.')}" for item in selected]


def _call_gemini_for_text_bullets(text: str, custom_prompt: str | None = None) -> tuple[list[str], bool]:
    prompt = custom_prompt or "Simplify this policy in plain language as short bullet points. Keep each point practical."
    full_prompt = (
        f"{prompt}\n\n"
        "Instructions:\n"
        "- Use simple language for common citizens\n"
        "- Return 6 to 10 bullet points\n"
        "- Mention eligibility, benefits, key rules, and how to apply if available\n"
        "- No markdown heading, only bullet lines\n\n"
        f"Policy text:\n{text[:14000]}"
    )

    llm_text, llm_used, _, _ = generate_text_with_gemini(full_prompt, timeout=35)
    if llm_used and llm_text:
        raw_text = llm_text
        lines = [line.strip(" -\u2022\t") for line in raw_text.splitlines() if line.strip()]
        bullets = [line for line in lines if len(line) > 10][:10]
        return bullets or _fallback_simplify_to_bullets(text), True
    return _fallback_simplify_to_bullets(text), False


def simplify_policy_file(file_name: str, mime_type: str, file_bytes: bytes, custom_prompt: str | None = None) -> tuple[list[str], bool, str, str | None]:
    normalized = (mime_type or "").lower()

    if normalized == "application/pdf" or file_name.lower().endswith(".pdf"):
        text = _extract_text_from_pdf(file_bytes)
        bullets, llm_used = _call_gemini_for_text_bullets(text, custom_prompt)
        note = "Limited extractable text found in PDF." if not text.strip() else None
        return bullets, llm_used, "pdf", note

    if normalized.startswith("image/"):
        return ["Image input is not supported now. Please upload a PDF or text file."], False, "image", "Image support disabled"

    text = _extract_text_from_plain(file_bytes)
    bullets, llm_used = _call_gemini_for_text_bullets(text, custom_prompt)
    return bullets, llm_used, "text", None
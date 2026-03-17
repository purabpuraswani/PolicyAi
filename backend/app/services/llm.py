import json
import os
import urllib.error
import urllib.request

from app.schemas import Scheme


MODEL_CANDIDATES = [
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-1.5-flash-latest",
    "gemini-1.5-flash",
]


def _fetch_generate_content_models(api_key: str, timeout: int = 15) -> list[str]:
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    request = urllib.request.Request(endpoint, method="GET")

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return []

    models = body.get("models", [])
    candidates: list[str] = []
    for model in models:
        methods = model.get("supportedGenerationMethods") or []
        name = model.get("name") or ""
        if "generateContent" not in methods or not name:
            continue
        cleaned_name = name.replace("models/", "", 1)
        candidates.append(cleaned_name)

    preferred = [
        model_name
        for model_name in candidates
        if "gemini" in model_name and "embedding" not in model_name and "vision" not in model_name
    ]
    return preferred or candidates


def _extract_text_from_gemini_body(body: dict) -> str | None:
    try:
        return body["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError):
        return None


def generate_text_with_gemini(prompt: str, timeout: int = 25) -> tuple[str | None, bool, str | None, str | None]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None, False, None, "GEMINI_API_KEY is not set in backend environment."

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ]
    }
    data = json.dumps(payload).encode("utf-8")

    discovered_models = _fetch_generate_content_models(api_key, timeout=min(timeout, 15))
    ordered_models = list(dict.fromkeys([*discovered_models, *MODEL_CANDIDATES]))

    last_error = "Gemini request failed for all configured model candidates."
    for model in ordered_models:
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        request = urllib.request.Request(
            endpoint,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
            text = _extract_text_from_gemini_body(body)
            if text:
                return text, True, model, None
            last_error = f"Gemini model {model} returned an empty text response."
        except urllib.error.HTTPError as exc:
            try:
                error_body = exc.read().decode("utf-8", errors="ignore")
            except Exception:
                error_body = "Unable to decode error body"
            last_error = f"{model} HTTP {exc.code}: {error_body[:400]}"
            continue
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = f"{model} request failure: {str(exc)}"
            continue

    return None, False, None, last_error


def diagnose_gemini_connection() -> dict:
    api_key = os.getenv("GEMINI_API_KEY")
    discovered_models = _fetch_generate_content_models(api_key, timeout=10) if api_key else []
    text, llm_used, model, error = generate_text_with_gemini("Reply with exactly: OK", timeout=20)
    if llm_used and text:
        return {
            "ok": True,
            "llm_used": True,
            "reason": "Gemini API request succeeded.",
            "status_code": 200,
            "model": model,
            "discovered_models": discovered_models[:12],
            "sample_response": text[:120],
        }
    return {
        "ok": False,
        "llm_used": False,
        "reason": "Gemini API call failed.",
        "error": error,
        "discovered_models": discovered_models[:12],
        "models_tried": MODEL_CANDIDATES,
    }


def _fallback_explanation(scheme: Scheme) -> str:
    benefits = "; ".join(scheme.benefits[:2]) if scheme.benefits else scheme.summary
    conditions = "; ".join(scheme.eligibility.other_conditions[:2]) if scheme.eligibility.other_conditions else "Check official criteria"
    return (
        f"{scheme.scheme_name} is a {scheme.category.lower()} scheme. "
        f"Main support: {benefits}. "
        f"Best for: {', '.join(scheme.target_beneficiaries[:3]) or 'eligible citizens matching criteria'}. "
        f"Before applying, verify: {conditions}."
    )


def explain_scheme_with_llm(scheme: Scheme, user_query: str) -> tuple[str, bool]:
    prompt = (
        "You are a policy assistant. Explain only using the provided scheme data. "
        "Do not invent benefits or eligibility. Keep it concise in 6 to 8 lines.\n\n"
        f"User request: {user_query}\n\n"
        f"Scheme data:\n{scheme.model_dump_json(indent=2)}"
    )

    text, llm_used, _, _ = generate_text_with_gemini(prompt, timeout=20)
    if llm_used and text:
        return text, True
    return _fallback_explanation(scheme), False


def chat_with_llm(message: str, profile: dict | None = None, history: list[dict] | None = None) -> tuple[str, bool, str | None, str | None]:
    history = history or []
    profile = profile or {}

    compact_history = history[-8:]
    history_text = "\n".join(
        [f"{item.get('role', 'user')}: {item.get('text', '').strip()}" for item in compact_history if item.get("text")]
    )

    prompt = (
        "You are PolicyAI, a helpful public policy assistant for Indian citizens.\n"
        "Rules:\n"
        "- Answer only the user's current question and latest context.\n"
        "- Do not repeat previous answers unless the user asks to repeat.\n"
        "- If detail is uncertain, clearly say so and suggest checking the official portal.\n"
        "- Keep the answer concise, structured, and easy to scan.\n"
        "- Use plain text only, no markdown tables and no code fences.\n"
        "- Prefer this format when relevant:\n"
        "  Quick Answer:\n"
        "  - 1 to 2 short bullets\n"
        "  Best Options:\n"
        "  - 2 to 4 bullets\n"
        "  What To Do Next:\n"
        "  - 2 to 3 bullets\n"
        "  Important Note:\n"
        "  - 1 short bullet if needed\n"
        "- Keep total length under 180 words unless the user asks for detail.\n\n"
        f"User profile JSON:\n{json.dumps(profile, ensure_ascii=True)}\n\n"
        f"Recent chat context:\n{history_text or 'No prior context'}\n\n"
        f"User question:\n{message.strip()}"
    )

    text, llm_used, model, error = generate_text_with_gemini(prompt, timeout=30)
    if llm_used and text:
        return text, True, model, None

    fallback = "I could not reach the AI model right now. Please try again in a moment."
    return fallback, False, None, error
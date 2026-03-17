import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi import File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.schemas import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthResponse,
    LlmChatRequest,
    LlmChatResponse,
    CompareRequest,
    EligibilityReportResponse,
    OverviewStats,
    PolicySimplifyResponse,
    RecommendRequest,
    Scheme,
    SchemeExplainRequest,
    SchemeExplainResponse,
    SearchRequest,
    SearchResponse,
    UserProfileUpdateRequest,
)
from app.services.data_store import get_scheme_map, load_schemes
from app.services.llm import chat_with_llm, diagnose_gemini_connection, explain_scheme_with_llm
from app.services.pipeline import build_comparison, generate_eligibility_report, run_agentic_pipeline
from app.services.policy_simplifier import simplify_policy_file
from app.services.user_store import login_user, register_user, update_user_profile


def load_backend_env() -> None:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


load_backend_env()


app = FastAPI(
    title="PolicyAI API",
    version="1.0.0",
    description="Grounded policy discovery API with a lightweight multi-agent recommendation pipeline.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/overview", response_model=OverviewStats)
def get_overview() -> OverviewStats:
    schemes = load_schemes()
    categories = sorted({scheme.category for scheme in schemes})
    return OverviewStats(
        total_schemes=len(schemes),
        total_categories=len(categories),
        categories=categories,
        data_source="Structured JSON dataset fetched and curated from scheme records",
        ai_mode="Agentic AI with grounded RAG-style retrieval",
        vector_layer="FAISS-ready semantic retrieval abstraction backed by in-memory indexing in this scaffold",
    )


@app.get("/api/schemes", response_model=list[Scheme])
def list_schemes() -> list[Scheme]:
    return load_schemes()


@app.get("/api/schemes/{scheme_id}", response_model=Scheme)
def get_scheme(scheme_id: str) -> Scheme:
    scheme_map = get_scheme_map()
    if scheme_id not in scheme_map:
        raise HTTPException(status_code=404, detail="Scheme not found")
    return scheme_map[scheme_id]


@app.post("/api/search", response_model=SearchResponse)
def search_schemes(payload: SearchRequest) -> SearchResponse:
    agents, results = run_agentic_pipeline(payload.query, load_schemes(), RecommendRequest(query=payload.query).profile)
    return SearchResponse(query=payload.query, agents=agents, results=results)


@app.post("/api/recommend", response_model=SearchResponse)
def recommend_schemes(payload: RecommendRequest) -> SearchResponse:
    agents, results = run_agentic_pipeline(payload.query, load_schemes(), payload.profile)
    return SearchResponse(query=payload.query, agents=agents, results=results)


@app.post("/api/chat/llm", response_model=LlmChatResponse)
def chat_llm(payload: LlmChatRequest) -> LlmChatResponse:
    answer, llm_used, model, note = chat_with_llm(
        message=payload.message,
        profile=payload.profile.model_dump(),
        history=[item.model_dump() for item in payload.history],
    )
    return LlmChatResponse(answer=answer, llm_used=llm_used, model=model, note=note)


@app.post("/api/compare")
def compare_schemes(payload: CompareRequest) -> dict[str, list[dict]]:
    scheme_map = get_scheme_map()
    selected = []
    for scheme_id in payload.scheme_ids:
        scheme = scheme_map.get(scheme_id)
        if scheme:
            selected.append(scheme)

    if len(selected) < 2:
        raise HTTPException(status_code=400, detail="At least two valid scheme ids are required for comparison")

    return {"schemes": [item.model_dump() for item in build_comparison(selected)]}


@app.post("/api/auth/register", response_model=AuthResponse)
def register(payload: AuthRegisterRequest) -> AuthResponse:
    try:
        user = register_user(payload.full_name, payload.email, payload.password)
        return AuthResponse(user=user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: AuthLoginRequest) -> AuthResponse:
    try:
        user = login_user(payload.email, payload.password)
        return AuthResponse(user=user)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.put("/api/users/{user_id}/profile", response_model=AuthResponse)
def save_profile(user_id: str, payload: UserProfileUpdateRequest) -> AuthResponse:
    try:
        user = update_user_profile(user_id, payload.profile)
        return AuthResponse(user=user)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/schemes/explain", response_model=SchemeExplainResponse)
def explain_scheme(payload: SchemeExplainRequest) -> SchemeExplainResponse:
    scheme_map = get_scheme_map()
    scheme = scheme_map.get(payload.scheme_id)
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found")

    explanation, llm_used = explain_scheme_with_llm(scheme, payload.query)
    return SchemeExplainResponse(
        scheme_id=scheme.scheme_id,
        scheme_name=scheme.scheme_name,
        explanation=explanation,
        llm_used=llm_used,
    )


@app.post("/api/eligibility/report", response_model=EligibilityReportResponse)
def eligibility_report(payload: RecommendRequest) -> EligibilityReportResponse:
    return generate_eligibility_report(load_schemes(), payload.profile)


@app.post("/api/policy/simplify", response_model=PolicySimplifyResponse)
async def simplify_policy_document(
    file: UploadFile = File(...),
    prompt: str | None = Form(default=None),
) -> PolicySimplifyResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="A file is required")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    bullets, llm_used, source_type, note = simplify_policy_file(
        file_name=file.filename,
        mime_type=file.content_type or "",
        file_bytes=file_bytes,
        custom_prompt=prompt,
    )
    return PolicySimplifyResponse(
        source_name=file.filename,
        source_type=source_type,
        llm_used=llm_used,
        bullets=bullets,
        note=note,
    )


@app.get("/api/diagnostics/gemini")
def gemini_diagnostics() -> dict:
    return diagnose_gemini_connection()
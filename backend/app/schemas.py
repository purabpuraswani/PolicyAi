from typing import Any

from pydantic import BaseModel, Field


class AgeRange(BaseModel):
    min: int | None = None
    max: int | None = None


class Eligibility(BaseModel):
    citizenship: str | None = None
    occupation: list[str] = Field(default_factory=list)
    landholding_required: bool | None = None
    income_limit: dict[str, Any] | int | str | None = None
    age_range: AgeRange = Field(default_factory=AgeRange)
    gender: str | None = None
    location: str | None = None
    other_conditions: list[str] = Field(default_factory=list)


class FAQ(BaseModel):
    question: str
    answer: str


class Scheme(BaseModel):
    scheme_id: str
    scheme_name: str
    category: str
    ministry: str
    government_level: str
    summary: str
    objective: str
    target_beneficiaries: list[str] = Field(default_factory=list)
    eligibility: Eligibility
    benefits: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    documents_required: list[str] = Field(default_factory=list)
    application_mode: list[str] = Field(default_factory=list)
    application_steps: list[str] = Field(default_factory=list)
    official_portal: str
    tags: list[str] = Field(default_factory=list)
    states_applicable: list[str] = Field(default_factory=list)
    language: str
    source_type: str
    source_updated_at: str
    faqs: list[FAQ] = Field(default_factory=list)


class UserProfile(BaseModel):
    age: int | None = None
    gender: str | None = None
    occupation: str | None = None
    location: str | None = None
    annual_income: int | None = None
    category: str | None = None
    is_farmer: bool | None = None
    wants_healthcare: bool | None = None
    wants_housing: bool | None = None
    wants_education_support: bool | None = None
    wants_business_support: bool | None = None


class SearchRequest(BaseModel):
    query: str = Field(min_length=2)


class RecommendRequest(BaseModel):
    query: str = Field(min_length=2)
    profile: UserProfile = Field(default_factory=UserProfile)


class CompareRequest(BaseModel):
    scheme_ids: list[str] = Field(min_length=2, max_length=4)


class PipelineAgentResult(BaseModel):
    agent: str
    output: str


class RecommendationItem(BaseModel):
    scheme_id: str
    scheme_name: str
    category: str
    summary: str
    score: float
    match_reasons: list[str] = Field(default_factory=list)
    simplified_explanation: str
    benefits: list[str] = Field(default_factory=list)
    eligibility_snapshot: dict[str, Any] = Field(default_factory=dict)
    official_portal: str


class SearchResponse(BaseModel):
    query: str
    agents: list[PipelineAgentResult]
    results: list[RecommendationItem]


class CompareScheme(BaseModel):
    scheme_id: str
    scheme_name: str
    category: str
    summary: str
    benefits: list[str]
    eligibility: Eligibility
    application_mode: list[str]
    application_steps: list[str]
    documents_required: list[str]
    official_portal: str


class OverviewStats(BaseModel):
    total_schemes: int
    total_categories: int
    categories: list[str]
    data_source: str
    ai_mode: str
    vector_layer: str


class AuthRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2)
    email: str = Field(min_length=5)
    password: str = Field(min_length=6)


class AuthLoginRequest(BaseModel):
    email: str = Field(min_length=5)
    password: str = Field(min_length=6)


class UserRecord(BaseModel):
    user_id: str
    full_name: str
    email: str
    profile: UserProfile = Field(default_factory=UserProfile)
    created_at: str
    updated_at: str


class AuthResponse(BaseModel):
    user: UserRecord


class UserProfileUpdateRequest(BaseModel):
    profile: UserProfile


class SchemeExplainRequest(BaseModel):
    scheme_id: str
    query: str = Field(default="Explain this scheme in simple words and tell who should apply.")


class SchemeExplainResponse(BaseModel):
    scheme_id: str
    scheme_name: str
    explanation: str
    llm_used: bool


class EligibilityReportItem(BaseModel):
    scheme_id: str
    scheme_name: str
    category: str
    score: float
    eligible: bool
    matched_criteria: list[str] = Field(default_factory=list)
    unmet_criteria: list[str] = Field(default_factory=list)
    summary: str
    official_portal: str


class EligibilityReportResponse(BaseModel):
    profile_used: UserProfile
    total_schemes_checked: int
    eligible_count: int
    report: list[EligibilityReportItem]


class PolicySimplifyResponse(BaseModel):
    source_name: str
    source_type: str
    llm_used: bool
    bullets: list[str] = Field(default_factory=list)
    note: str | None = None


class ChatHistoryItem(BaseModel):
    role: str
    text: str


class LlmChatRequest(BaseModel):
    message: str = Field(min_length=2)
    profile: UserProfile = Field(default_factory=UserProfile)
    history: list[ChatHistoryItem] = Field(default_factory=list)


class LlmChatResponse(BaseModel):
    answer: str
    llm_used: bool
    model: str | None = None
    note: str | None = None

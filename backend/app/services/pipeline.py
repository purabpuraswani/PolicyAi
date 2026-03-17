import math
import re
from collections import Counter

from app.schemas import (
    CompareScheme,
    EligibilityReportItem,
    EligibilityReportResponse,
    PipelineAgentResult,
    RecommendationItem,
    Scheme,
    UserProfile,
)


TOKEN_PATTERN = re.compile(r"[a-zA-Z][a-zA-Z\-]+")

KEYWORD_HINTS: dict[str, list[str]] = {
    "health": ["health", "hospital", "medical", "treatment", "insurance", "care"],
    "housing": ["house", "housing", "home", "rent", "urban"],
    "agriculture": ["farmer", "farm", "agriculture", "crop", "kisan"],
    "education": ["student", "scholarship", "college", "university", "education"],
    "business": ["business", "loan", "startup", "enterprise", "entrepreneur", "employment"],
    "women": ["women", "female", "girl", "daughter"],
}


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_PATTERN.findall(text)]


def infer_query_hints(query: str) -> dict[str, bool]:
    lowered = query.lower()
    return {
        key: any(word in lowered for word in words)
        for key, words in KEYWORD_HINTS.items()
    }


def extract_intent(query: str, profile: UserProfile) -> tuple[dict[str, str | int | bool], list[PipelineAgentResult]]:
    hints = infer_query_hints(query)
    intent: dict[str, str | int | bool] = {}
    if profile.location:
        intent["location"] = profile.location
    if profile.occupation:
        intent["occupation"] = profile.occupation
    if profile.gender:
        intent["gender"] = profile.gender
    if profile.age is not None:
        intent["age"] = profile.age
    if profile.annual_income is not None:
        intent["annual_income"] = profile.annual_income
    if profile.category:
        intent["category"] = profile.category
    if profile.is_farmer or hints["agriculture"]:
        intent["domain"] = "agriculture"
    elif profile.wants_healthcare or hints["health"]:
        intent["domain"] = "health"
    elif profile.wants_housing or hints["housing"]:
        intent["domain"] = "housing"
    elif profile.wants_education_support or hints["education"]:
        intent["domain"] = "education"
    elif profile.wants_business_support or hints["business"]:
        intent["domain"] = "business"

    summary = ", ".join(f"{key}={value}" for key, value in intent.items()) or "No explicit filters extracted"
    agents = [
        PipelineAgentResult(
            agent="Intent Agent",
            output=f"Structured intent extracted from query and profile: {summary}."
        )
    ]
    return intent, agents


def build_scheme_document(scheme: Scheme) -> str:
    return " ".join(
        [
            scheme.scheme_name,
            scheme.category,
            scheme.summary,
            scheme.objective,
            " ".join(scheme.target_beneficiaries),
            " ".join(scheme.tags),
            " ".join(scheme.benefits),
            " ".join(scheme.eligibility.occupation),
            scheme.eligibility.location or "",
            " ".join(scheme.eligibility.other_conditions),
        ]
    )


def score_scheme(query_tokens: list[str], scheme: Scheme, domain_hint: str | None) -> tuple[float, list[str]]:
    document_tokens = tokenize(build_scheme_document(scheme))
    if not document_tokens:
        return 0.0, []

    query_counts = Counter(query_tokens)
    doc_counts = Counter(document_tokens)
    overlap = set(query_counts).intersection(doc_counts)

    numerator = sum(query_counts[token] * doc_counts[token] for token in overlap)
    query_norm = math.sqrt(sum(value * value for value in query_counts.values()))
    doc_norm = math.sqrt(sum(value * value for value in doc_counts.values()))
    lexical_score = numerator / (query_norm * doc_norm) if query_norm and doc_norm else 0.0

    match_reasons: list[str] = []
    category_text = f"{scheme.category} {' '.join(scheme.tags)}".lower()
    if domain_hint and domain_hint in category_text:
        lexical_score += 0.22
        match_reasons.append(f"Strong category match for {domain_hint}.")

    if any(token in scheme.scheme_name.lower() for token in query_tokens):
        lexical_score += 0.12
        match_reasons.append("Scheme title overlaps with the user query.")

    if any(token in category_text for token in query_tokens):
        lexical_score += 0.08
        match_reasons.append("Scheme category or tags align with the query.")

    if lexical_score > 0 and not match_reasons:
        match_reasons.append("Relevant content found in scheme summary and benefits.")

    return round(lexical_score, 4), match_reasons


def retrieve_schemes(query: str, schemes: list[Scheme], intent: dict[str, str | int | bool]) -> tuple[list[tuple[Scheme, float, list[str]]], PipelineAgentResult]:
    query_tokens = tokenize(query)
    domain_hint = intent.get("domain") if isinstance(intent.get("domain"), str) else None
    scored = []
    for scheme in schemes:
        score, reasons = score_scheme(query_tokens, scheme, domain_hint)
        if score > 0:
            scored.append((scheme, score, reasons))

    scored.sort(key=lambda item: item[1], reverse=True)
    top_matches = scored[:6]
    names = ", ".join(item[0].scheme_name for item in top_matches) or "No confident matches"
    agent = PipelineAgentResult(
        agent="Retrieval Agent",
        output=f"Retrieved top semantically aligned schemes from the indexed dataset: {names}."
    )
    return top_matches, agent


def passes_profile_filters(scheme: Scheme, profile: UserProfile) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    eligible = True

    if profile.age is not None:
        min_age = scheme.eligibility.age_range.min
        max_age = scheme.eligibility.age_range.max
        if min_age is not None and profile.age < min_age:
            eligible = False
        if max_age is not None and profile.age > max_age:
            eligible = False
        if eligible:
            reasons.append("Age appears compatible with published eligibility.")

    if profile.gender and scheme.eligibility.gender:
        gender_rule = scheme.eligibility.gender.lower()
        if gender_rule not in {"any", "any, with dedicated support for women"}:
            if profile.gender.lower() not in gender_rule:
                eligible = False
            else:
                reasons.append("Gender-specific eligibility aligns with the user profile.")

    if profile.is_farmer and scheme.eligibility.landholding_required:
        reasons.append("Farmer profile matches landholding requirement.")

    if profile.location and scheme.eligibility.location:
        location = scheme.eligibility.location.lower()
        requested_location = profile.location.lower()
        if "all india" in location or requested_location in location or "urban" in location or "rural" in location:
            reasons.append("Location appears compatible with scheme scope.")

    if profile.occupation and scheme.eligibility.occupation:
        normalized_occupations = [value.lower() for value in scheme.eligibility.occupation]
        if any(token in normalized_occupations for token in tokenize(profile.occupation)):
            reasons.append("Occupation aligns with one of the declared beneficiary groups.")

    return eligible, reasons


def filter_schemes(matches: list[tuple[Scheme, float, list[str]]], profile: UserProfile) -> tuple[list[tuple[Scheme, float, list[str]]], PipelineAgentResult]:
    filtered = []
    for scheme, score, reasons in matches:
        eligible, filter_reasons = passes_profile_filters(scheme, profile)
        if eligible:
            filtered.append((scheme, score, reasons + filter_reasons))

    filtered_names = ", ".join(item[0].scheme_name for item in filtered) or "No schemes passed the lightweight eligibility screen"
    agent = PipelineAgentResult(
        agent="Filter Agent",
        output=f"Applied profile-based eligibility checks. Remaining schemes: {filtered_names}."
    )
    return filtered, agent


def rank_schemes(matches: list[tuple[Scheme, float, list[str]]], profile: UserProfile) -> tuple[list[tuple[Scheme, float, list[str]]], PipelineAgentResult]:
    ranked = []
    for scheme, score, reasons in matches:
        boost = 0.0
        if profile.wants_business_support and "entrepreneur" in build_scheme_document(scheme).lower():
            boost += 0.08
        if profile.wants_education_support and "scholarship" in build_scheme_document(scheme).lower():
            boost += 0.08
        if profile.wants_healthcare and "health" in build_scheme_document(scheme).lower():
            boost += 0.08
        if profile.wants_housing and "housing" in build_scheme_document(scheme).lower():
            boost += 0.08
        ranked.append((scheme, round(score + boost, 4), reasons))

    ranked.sort(key=lambda item: item[1], reverse=True)
    top_ranked = ", ".join(f"{item[0].scheme_name} ({item[1]:.2f})" for item in ranked[:5]) or "No ranked results"
    agent = PipelineAgentResult(
        agent="Reasoning Agent",
        output=f"Ranked schemes by relevance and profile fit: {top_ranked}."
    )
    return ranked[:5], agent


def simplify_scheme(scheme: Scheme, reasons: list[str]) -> str:
    benefit = scheme.benefits[0] if scheme.benefits else scheme.summary
    rationale = reasons[0] if reasons else "The scheme matches the language of the query."
    return (
        f"{scheme.scheme_name} is relevant because {rationale.lower()} "
        f"It primarily helps through: {benefit}."
    )


def generate_recommendations(matches: list[tuple[Scheme, float, list[str]]]) -> tuple[list[RecommendationItem], PipelineAgentResult]:
    results = []
    for scheme, score, reasons in matches:
        results.append(
            RecommendationItem(
                scheme_id=scheme.scheme_id,
                scheme_name=scheme.scheme_name,
                category=scheme.category,
                summary=scheme.summary,
                score=score,
                match_reasons=reasons[:4],
                simplified_explanation=simplify_scheme(scheme, reasons),
                benefits=scheme.benefits[:3],
                eligibility_snapshot={
                    "location": scheme.eligibility.location,
                    "gender": scheme.eligibility.gender,
                    "occupations": scheme.eligibility.occupation,
                    "age_range": scheme.eligibility.age_range.model_dump(),
                },
                official_portal=scheme.official_portal,
            )
        )

    names = ", ".join(item.scheme_name for item in results) or "No response generated"
    agent = PipelineAgentResult(
        agent="Generation Agent",
        output=f"Generated simplified, grounded explanations for: {names}."
    )
    return results, agent


def run_agentic_pipeline(query: str, schemes: list[Scheme], profile: UserProfile) -> tuple[list[PipelineAgentResult], list[RecommendationItem]]:
    intent, intent_agents = extract_intent(query, profile)
    retrieved, retrieval_agent = retrieve_schemes(query, schemes, intent)
    filtered, filter_agent = filter_schemes(retrieved, profile)
    ranked, ranking_agent = rank_schemes(filtered or retrieved, profile)
    recommendations, generation_agent = generate_recommendations(ranked)

    orchestration = PipelineAgentResult(
        agent="Chat Agent",
        output="Orchestrated intent extraction, retrieval, filtering, reasoning, and grounded response generation."
    )
    agents = [orchestration, *intent_agents, retrieval_agent, filter_agent, ranking_agent, generation_agent]
    return agents, recommendations


def build_comparison(schemes: list[Scheme]) -> list[CompareScheme]:
    return [
        CompareScheme(
            scheme_id=scheme.scheme_id,
            scheme_name=scheme.scheme_name,
            category=scheme.category,
            summary=scheme.summary,
            benefits=scheme.benefits[:4],
            eligibility=scheme.eligibility,
            application_mode=scheme.application_mode,
            application_steps=scheme.application_steps,
            documents_required=scheme.documents_required,
            official_portal=scheme.official_portal,
        )
        for scheme in schemes
    ]


def _profile_keywords(profile: UserProfile) -> list[str]:
    words = []
    if profile.occupation:
        words.extend(tokenize(profile.occupation))
    if profile.wants_education_support:
        words.append("education")
    if profile.wants_healthcare:
        words.append("health")
    if profile.wants_housing:
        words.append("housing")
    if profile.wants_business_support:
        words.append("business")
    if profile.is_farmer:
        words.append("farmer")
    return words


def _eligibility_result_for_scheme(scheme: Scheme, profile: UserProfile) -> EligibilityReportItem:
    matched: list[str] = []
    unmet: list[str] = []

    profile_ok, profile_reasons = passes_profile_filters(scheme, profile)
    matched.extend(profile_reasons)

    if profile.age is not None:
        min_age = scheme.eligibility.age_range.min
        max_age = scheme.eligibility.age_range.max
        if min_age is not None and profile.age < min_age:
            unmet.append(f"Minimum age requirement is {min_age}.")
        if max_age is not None and profile.age > max_age:
            unmet.append(f"Maximum age limit is {max_age}.")

    if profile.gender and scheme.eligibility.gender:
        allowed = scheme.eligibility.gender.lower()
        if allowed not in {"any", "any, with dedicated support for women"} and profile.gender.lower() not in allowed:
            unmet.append(f"Gender condition indicates: {scheme.eligibility.gender}.")

    if profile.occupation and scheme.eligibility.occupation:
        occ = [value.lower() for value in scheme.eligibility.occupation]
        query_occ = tokenize(profile.occupation)
        if not any(token in occ for token in query_occ):
            unmet.append("Occupation does not strongly match declared beneficiary occupation.")

    if profile.location and scheme.eligibility.location:
        scope = scheme.eligibility.location.lower()
        requested = profile.location.lower()
        if "all india" not in scope and requested not in scope and "urban" not in scope and "rural" not in scope:
            unmet.append(f"Location may not align with scheme scope: {scheme.eligibility.location}.")

    keyword_score = 0.0
    profile_tokens = _profile_keywords(profile)
    if profile_tokens:
        category_tokens = tokenize(f"{scheme.category} {' '.join(scheme.tags)} {' '.join(scheme.target_beneficiaries)}")
        overlap = set(profile_tokens).intersection(category_tokens)
        keyword_score = min(0.35, 0.08 * len(overlap))
        if overlap:
            matched.append(f"Domain overlap found for: {', '.join(sorted(overlap))}.")

    score = 0.45 + keyword_score + (0.25 if profile_ok else 0.0) - min(0.35, len(unmet) * 0.1)
    score = max(0.0, min(1.0, round(score, 4)))
    eligible = profile_ok and len(unmet) == 0 and score >= 0.55

    if not matched:
        matched.append("Basic profile compatibility appears reasonable from available criteria.")

    summary = (
        f"{scheme.scheme_name} is {'likely eligible' if eligible else 'partially matched'} for the current profile."
    )

    return EligibilityReportItem(
        scheme_id=scheme.scheme_id,
        scheme_name=scheme.scheme_name,
        category=scheme.category,
        score=score,
        eligible=eligible,
        matched_criteria=matched[:4],
        unmet_criteria=unmet[:4],
        summary=summary,
        official_portal=scheme.official_portal,
    )


def generate_eligibility_report(schemes: list[Scheme], profile: UserProfile) -> EligibilityReportResponse:
    items = [_eligibility_result_for_scheme(scheme, profile) for scheme in schemes]
    items.sort(key=lambda item: item.score, reverse=True)

    top_items = items[:8]
    eligible_count = len([item for item in top_items if item.eligible])
    return EligibilityReportResponse(
        profile_used=profile,
        total_schemes_checked=len(schemes),
        eligible_count=eligible_count,
        report=top_items,
    )
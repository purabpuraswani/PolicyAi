export type PipelineAgentResult = {
  agent: string;
  output: string;
};

export type RecommendationItem = {
  scheme_id: string;
  scheme_name: string;
  category: string;
  summary: string;
  score: number;
  match_reasons: string[];
  simplified_explanation: string;
  benefits: string[];
  eligibility_snapshot: {
    location?: string;
    gender?: string;
    occupations?: string[];
    age_range?: {
      min?: number | null;
      max?: number | null;
    };
  };
  official_portal: string;
};

export type SearchResponse = {
  query: string;
  agents: PipelineAgentResult[];
  results: RecommendationItem[];
};

export type OverviewStats = {
  total_schemes: number;
  total_categories: number;
  categories: string[];
  data_source: string;
  ai_mode: string;
  vector_layer: string;
};

export type Scheme = {
  scheme_id: string;
  scheme_name: string;
  category: string;
  ministry: string;
  summary: string;
  benefits: string[];
  official_portal: string;
};

export type ComparisonScheme = {
  scheme_id: string;
  scheme_name: string;
  category: string;
  summary: string;
  benefits: string[];
  eligibility: {
    gender?: string;
    location?: string;
    occupation?: string[];
    other_conditions?: string[];
  };
  application_mode: string[];
  application_steps: string[];
  documents_required: string[];
  official_portal: string;
};

export type UserProfile = {
  age?: number;
  gender?: string;
  occupation?: string;
  location?: string;
  annual_income?: number;
  category?: string;
  is_farmer?: boolean;
  wants_healthcare?: boolean;
  wants_housing?: boolean;
  wants_education_support?: boolean;
  wants_business_support?: boolean;
};

export type UserRecord = {
  user_id: string;
  full_name: string;
  email: string;
  profile: UserProfile;
  created_at: string;
  updated_at: string;
};

export type AuthResponse = {
  user: UserRecord;
};

export type SchemeExplainResponse = {
  scheme_id: string;
  scheme_name: string;
  explanation: string;
  llm_used: boolean;
};

export type EligibilityReportItem = {
  scheme_id: string;
  scheme_name: string;
  category: string;
  score: number;
  eligible: boolean;
  matched_criteria: string[];
  unmet_criteria: string[];
  summary: string;
  official_portal: string;
};

export type EligibilityReportResponse = {
  profile_used: UserProfile;
  total_schemes_checked: number;
  eligible_count: number;
  report: EligibilityReportItem[];
};

export type PolicySimplifyResponse = {
  source_name: string;
  source_type: string;
  llm_used: boolean;
  bullets: string[];
  note?: string | null;
};

export type ChatHistoryItem = {
  role: "user" | "assistant";
  text: string;
};

export type LlmChatResponse = {
  answer: string;
  llm_used: boolean;
  model?: string | null;
  note?: string | null;
};
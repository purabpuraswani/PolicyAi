import type {
  AuthResponse,
  ChatHistoryItem,
  ComparisonScheme,
  EligibilityReportResponse,
  LlmChatResponse,
  OverviewStats,
  PolicySimplifyResponse,
  Scheme,
  SchemeExplainResponse,
  SearchResponse,
  UserProfile,
} from "../types";


declare global {
  interface Window {
    __POLICYAI_API_BASE_URL__?: string;
  }
}


const API_BASE_URL = window.__POLICYAI_API_BASE_URL__ ?? "http://localhost:8000";


async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || "Request failed");
  }

  return response.json() as Promise<T>;
}


async function requestForm<T>(path: string, formData: FormData): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || "Request failed");
  }

  return response.json() as Promise<T>;
}


export const api = {
  getOverview: () => request<OverviewStats>("/api/overview"),
  listSchemes: () => request<Scheme[]>("/api/schemes"),
  register: (fullName: string, email: string, password: string) =>
    request<AuthResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ full_name: fullName, email, password }),
    }),
  login: (email: string, password: string) =>
    request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  saveProfile: (userId: string, profile: UserProfile) =>
    request<AuthResponse>(`/api/users/${userId}/profile`, {
      method: "PUT",
      body: JSON.stringify({ profile }),
    }),
  recommend: (query: string, profile: UserProfile) =>
    request<SearchResponse>("/api/recommend", {
      method: "POST",
      body: JSON.stringify({ query, profile }),
    }),
  chatWithLlm: (message: string, profile: UserProfile, history: ChatHistoryItem[]) =>
    request<LlmChatResponse>("/api/chat/llm", {
      method: "POST",
      body: JSON.stringify({ message, profile, history }),
    }),
  eligibilityReport: (profile: UserProfile) =>
    request<EligibilityReportResponse>("/api/eligibility/report", {
      method: "POST",
      body: JSON.stringify({ query: "eligibility report", profile }),
    }),
  explainScheme: (schemeId: string, query: string) =>
    request<SchemeExplainResponse>("/api/schemes/explain", {
      method: "POST",
      body: JSON.stringify({ scheme_id: schemeId, query }),
    }),
  simplifyPolicy: (file: File, prompt?: string) => {
    const formData = new FormData();
    formData.append("file", file);
    if (prompt && prompt.trim()) {
      formData.append("prompt", prompt.trim());
    }
    return requestForm<PolicySimplifyResponse>("/api/policy/simplify", formData);
  },
  compare: (schemeIds: string[]) =>
    request<{ schemes: ComparisonScheme[] }>("/api/compare", {
      method: "POST",
      body: JSON.stringify({ scheme_ids: schemeIds }),
    }),
};
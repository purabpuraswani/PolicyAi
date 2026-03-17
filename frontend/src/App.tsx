import { FormEvent, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  Bell,
  Bot,
  CheckCircle2,
  Compass,
  LogOut,
  Search,
  Sparkles,
  UserCircle2,
} from "lucide-react";
import { api } from "./lib/api";
import type {
  ComparisonScheme,
  EligibilityReportResponse,
  OverviewStats,
  PolicySimplifyResponse,
  Scheme,
  SearchResponse,
  UserProfile,
  UserRecord,
} from "./types";


type MainView =
  | "dashboard"
  | "ai-assistant"
  | "policy-search"
  | "scheme-recommendations"
  | "eligibility-checker"
  | "user-profile";

type AuthMode = "login" | "register";

type ChatMessage = {
  role: "user" | "assistant";
  text: string;
};

type ChatThread = {
  id: string;
  title: string;
  updatedAt: string;
  messages: ChatMessage[];
};


type ProfileForm = {
  age: string;
  annualIncome: string;
  occupation: string;
  location: string;
  category: string;
  gender: string;
  needsEducation: boolean;
  needsHealthcare: boolean;
  needsHousing: boolean;
  needsBusiness: boolean;
  isFarmer: boolean;
};


const loginSeed = { fullName: "", email: "", password: "" };

const defaultAssistantMessage = "Hello, I am PolicyAI. Ask anything about policies and I will answer with live AI context.";


function createEmptyChatThread(): ChatThread {
  return {
    id: `chat-${Date.now()}`,
    title: "New chat",
    updatedAt: new Date().toISOString(),
    messages: [{ role: "assistant", text: defaultAssistantMessage }],
  };
}


function buildChatStorageKey(userId: string): string {
  return `policyai-chat-history:${userId}`;
}


function buildThreadTitle(prompt: string): string {
  const normalized = prompt.trim().replace(/\s+/g, " ");
  if (!normalized) {
    return "New chat";
  }
  return normalized.length > 42 ? `${normalized.slice(0, 42)}...` : normalized;
}


function profileToForm(profile: UserProfile): ProfileForm {
  return {
    age: profile.age !== undefined && profile.age !== null ? String(profile.age) : "",
    annualIncome:
      profile.annual_income !== undefined && profile.annual_income !== null
        ? String(profile.annual_income)
        : "",
    occupation: profile.occupation || "",
    location: profile.location || "",
    category: profile.category || "",
    gender: profile.gender || "",
    needsEducation: Boolean(profile.wants_education_support),
    needsHealthcare: Boolean(profile.wants_healthcare),
    needsHousing: Boolean(profile.wants_housing),
    needsBusiness: Boolean(profile.wants_business_support),
    isFarmer: Boolean(profile.is_farmer),
  };
}


function formToProfile(form: ProfileForm): UserProfile {
  return {
    age: form.age ? Number(form.age) : undefined,
    annual_income: form.annualIncome ? Number(form.annualIncome) : undefined,
    occupation: form.occupation || undefined,
    location: form.location || undefined,
    category: form.category || undefined,
    gender: form.gender || undefined,
    wants_education_support: form.needsEducation,
    wants_healthcare: form.needsHealthcare,
    wants_housing: form.needsHousing,
    wants_business_support: form.needsBusiness,
    is_farmer: form.isFarmer,
  };
}


function validateProfileForm(form: ProfileForm): string | null {
  if (!form.age.trim() || !/^\d+$/.test(form.age.trim())) {
    return "Age must be a valid number.";
  }
  if (!form.annualIncome.trim() || !/^\d+$/.test(form.annualIncome.trim())) {
    return "Annual income must be a valid number.";
  }

  const age = Number(form.age);
  const income = Number(form.annualIncome);

  if (age < 1 || age > 120) {
    return "Age should be between 1 and 120.";
  }
  if (income < 0 || income > 50000000) {
    return "Annual income should be between 0 and 5,00,00,000.";
  }
  if (!form.occupation.trim()) {
    return "Occupation is required.";
  }
  if (!form.location.trim()) {
    return "Location is required.";
  }
  return null;
}


function isProfileComplete(profile: UserProfile): boolean {
  return Boolean(profile.age && profile.annual_income !== undefined && profile.occupation && profile.location);
}


function buildProfilePrompt(question: string, profile: UserProfile): string {
  const profileContext = [
    profile.age ? `Age: ${profile.age}` : null,
    profile.annual_income !== undefined ? `Annual income: ${profile.annual_income}` : null,
    profile.occupation ? `Occupation: ${profile.occupation}` : null,
    profile.location ? `Location: ${profile.location}` : null,
    profile.category ? `Category: ${profile.category}` : null,
    profile.gender ? `Gender: ${profile.gender}` : null,
    profile.wants_education_support ? "Needs education support" : null,
    profile.wants_healthcare ? "Needs healthcare support" : null,
    profile.wants_housing ? "Needs housing support" : null,
    profile.wants_business_support ? "Needs business support" : null,
    profile.is_farmer ? "Farmer profile" : null,
  ]
    .filter(Boolean)
    .join(" | ");

  return `${question.trim()}\n\nUser profile: ${profileContext || "Not provided"}`;
}


function StatCard({ title, value, hint }: { title: string; value: string; hint: string }) {
  return (
    <div className="rounded-2xl border border-ink/10 bg-white p-4">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-ink/45">{title}</p>
      <p className="mt-2 text-3xl font-semibold text-ink">{value}</p>
      <p className="mt-1 text-xs text-moss">{hint}</p>
    </div>
  );
}


export default function App() {
  const [authMode, setAuthMode] = useState<AuthMode>("login");
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [loginForm, setLoginForm] = useState(loginSeed);
  const [currentUser, setCurrentUser] = useState<UserRecord | null>(null);

  const [activeView, setActiveView] = useState<MainView>("dashboard");
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [schemes, setSchemes] = useState<Scheme[]>([]);

  const [profile, setProfile] = useState<UserProfile>({});
  const [profileForm, setProfileForm] = useState<ProfileForm>(profileToForm({}));
  const [showProfilePopup, setShowProfilePopup] = useState(false);

  const [dashboardPrompt, setDashboardPrompt] = useState("");
  const [assistantPrompt, setAssistantPrompt] = useState("");
  const [chatThreads, setChatThreads] = useState<ChatThread[]>([createEmptyChatThread()]);
  const [activeChatId, setActiveChatId] = useState<string>(() => createEmptyChatThread().id);

  const [searchQuery, setSearchQuery] = useState("");
  const [searchResponse, setSearchResponse] = useState<SearchResponse | null>(null);
  const [eligibilityReport, setEligibilityReport] = useState<EligibilityReportResponse | null>(null);
  const [policyPdfFile, setPolicyPdfFile] = useState<File | null>(null);
  const [policyKeypoints, setPolicyKeypoints] = useState<PolicySimplifyResponse | null>(null);
  const [comparison, setComparison] = useState<ComparisonScheme[]>([]);
  const [selectedSchemeIds, setSelectedSchemeIds] = useState<string[]>([]);
  const [schemeExplainMap, setSchemeExplainMap] = useState<Record<string, { text: string; llmUsed: boolean }>>({});

  const [loadingAuth, setLoadingAuth] = useState(false);
  const [loadingProfileSave, setLoadingProfileSave] = useState(false);
  const [loadingChat, setLoadingChat] = useState(false);
  const [loadingSearch, setLoadingSearch] = useState(false);
  const [loadingEligibility, setLoadingEligibility] = useState(false);
  const [loadingPolicyKeypoints, setLoadingPolicyKeypoints] = useState(false);
  const [loadingComparison, setLoadingComparison] = useState(false);
  const [loadingExplainSchemeId, setLoadingExplainSchemeId] = useState<string | null>(null);

  const [error, setError] = useState<string | null>(null);

  const firstName = useMemo(() => (currentUser?.full_name || "Citizen").split(" ")[0], [currentUser]);
  const activeChatThread = useMemo(
    () => chatThreads.find((thread) => thread.id === activeChatId) ?? chatThreads[0] ?? createEmptyChatThread(),
    [activeChatId, chatThreads]
  );
  const chatMessages = activeChatThread?.messages ?? [{ role: "assistant", text: defaultAssistantMessage }];
  const featuredSchemes = useMemo(() => schemes.slice(0, 3), [schemes]);
  const categoryPreview = useMemo(() => (overview?.categories || []).slice(0, 6), [overview]);
  const profileSnapshot = useMemo(
    () => [
      profile.location ? `Location: ${profile.location}` : "Location not added",
      profile.occupation ? `Occupation: ${profile.occupation}` : "Occupation not added",
      profile.annual_income !== undefined ? `Income: Rs ${profile.annual_income.toLocaleString("en-IN")}` : "Income not added",
      profile.category ? `Category: ${profile.category}` : "Category not added",
    ],
    [profile]
  );
  const profileCompletionLabel = isProfileComplete(profile) ? "Profile ready for personalization" : "Complete profile for sharper results";

  useEffect(() => {
    async function bootstrap() {
      try {
        const [overviewData, schemeData] = await Promise.all([api.getOverview(), api.listSchemes()]);
        setOverview(overviewData);
        setSchemes(schemeData);
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : "Failed to load app data.");
      }
    }
    void bootstrap();
  }, []);

  useEffect(() => {
    if (!currentUser) {
      const emptyThread = createEmptyChatThread();
      setChatThreads([emptyThread]);
      setActiveChatId(emptyThread.id);
      return;
    }

    const storageKey = buildChatStorageKey(currentUser.user_id);
    const raw = window.localStorage.getItem(storageKey);
    if (!raw) {
      const emptyThread = createEmptyChatThread();
      setChatThreads([emptyThread]);
      setActiveChatId(emptyThread.id);
      return;
    }

    try {
      const parsed = JSON.parse(raw) as ChatThread[];
      if (!Array.isArray(parsed) || !parsed.length) {
        throw new Error("Empty history");
      }
      setChatThreads(parsed);
      setActiveChatId(parsed[0].id);
    } catch {
      const emptyThread = createEmptyChatThread();
      setChatThreads([emptyThread]);
      setActiveChatId(emptyThread.id);
    }
  }, [currentUser]);

  useEffect(() => {
    if (!currentUser || !chatThreads.length) {
      return;
    }
    window.localStorage.setItem(buildChatStorageKey(currentUser.user_id), JSON.stringify(chatThreads.slice(0, 12)));
  }, [chatThreads, currentUser]);

  const navItems: Array<{ key: MainView; label: string; icon: typeof Bot }> = [
    { key: "dashboard", label: "Dashboard", icon: Compass },
    { key: "ai-assistant", label: "AI Policy Assistant", icon: Bot },
    { key: "policy-search", label: "Policy Search", icon: Search },
    { key: "scheme-recommendations", label: "Scheme Recommendations", icon: Sparkles },
    { key: "eligibility-checker", label: "Eligibility Checker", icon: CheckCircle2 },
    { key: "user-profile", label: "User Profile", icon: UserCircle2 },
  ];

  const handleAuth = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!loginForm.email.trim() || !loginForm.password.trim()) {
      setError("Email and password are required.");
      return;
    }
    if (authMode === "register" && !loginForm.fullName.trim()) {
      setError("Full name is required for registration.");
      return;
    }

    setLoadingAuth(true);
    setError(null);

    try {
      const response =
        authMode === "register"
          ? await api.register(loginForm.fullName.trim(), loginForm.email.trim(), loginForm.password)
          : await api.login(loginForm.email.trim(), loginForm.password);

      setCurrentUser(response.user);
      setProfile(response.user.profile || {});
      setProfileForm(profileToForm(response.user.profile || {}));
      setIsAuthenticated(true);
      setShowProfilePopup(!isProfileComplete(response.user.profile || {}));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Authentication failed.");
    } finally {
      setLoadingAuth(false);
    }
  };

  const saveProfile = async (closePopup = false) => {
    if (!currentUser) {
      return;
    }

    const validation = validateProfileForm(profileForm);
    if (validation) {
      setError(validation);
      return;
    }

    setLoadingProfileSave(true);
    setError(null);

    try {
      const newProfile = formToProfile(profileForm);
      const response = await api.saveProfile(currentUser.user_id, newProfile);
      setCurrentUser(response.user);
      setProfile(response.user.profile);
      if (closePopup) {
        setShowProfilePopup(false);
      }
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Failed to save profile.");
    } finally {
      setLoadingProfileSave(false);
    }
  };

  const handleChatSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (assistantPrompt.trim().length < 2) {
      return;
    }

    setLoadingChat(true);
    setError(null);
    const prompt = assistantPrompt.trim();
    setAssistantPrompt("");
    const threadId = activeChatId;
    setChatThreads((current) =>
      current.map((thread) =>
        thread.id === threadId
          ? {
              ...thread,
              title: thread.messages.length <= 1 ? buildThreadTitle(prompt) : thread.title,
              updatedAt: new Date().toISOString(),
              messages: [...thread.messages, { role: "user", text: prompt }],
            }
          : thread
      )
    );

    try {
      const response = await api.chatWithLlm(prompt, profile, chatMessages.slice(-8));
      const answer = response.llm_used ? response.answer : `${response.answer}${response.note ? `\n\nNote: ${response.note}` : ""}`;
      setChatThreads((current) =>
        current.map((thread) =>
          thread.id === threadId
            ? {
                ...thread,
                updatedAt: new Date().toISOString(),
                messages: [...thread.messages, { role: "assistant", text: answer }],
              }
            : thread
        )
      );
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Chat request failed.");
    } finally {
      setLoadingChat(false);
    }
  };

  const handleNewChat = () => {
    const newThread = createEmptyChatThread();
    setChatThreads((current) => [newThread, ...current].slice(0, 12));
    setActiveChatId(newThread.id);
    setAssistantPrompt("");
    setActiveView("ai-assistant");
  };

  const handleOpenChatThread = (threadId: string) => {
    setActiveChatId(threadId);
    setAssistantPrompt("");
  };

  const handleDashboardAnalyze = () => {
    const prompt = dashboardPrompt.trim();
    setActiveView("ai-assistant");
    if (prompt) {
      setAssistantPrompt(prompt);
      setDashboardPrompt("");
    }
  };

  const handlePolicyPdfKeypoints = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!policyPdfFile) {
      setError("Please choose a policy PDF first.");
      return;
    }

    const isPdf = policyPdfFile.type === "application/pdf" || policyPdfFile.name.toLowerCase().endsWith(".pdf");
    if (!isPdf) {
      setError("Only PDF files are supported for policy key points.");
      return;
    }

    setLoadingPolicyKeypoints(true);
    setError(null);

    try {
      const response = await api.simplifyPolicy(
        policyPdfFile,
        "Read this policy PDF and return the key points in very easy words for a common citizen. Focus on benefits, eligibility, important rules, and how to apply."
      );
      setPolicyKeypoints(response);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Failed to extract policy key points.");
    } finally {
      setLoadingPolicyKeypoints(false);
    }
  };

  const handlePolicySearch = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (searchQuery.trim().length < 2) {
      return;
    }

    setLoadingSearch(true);
    setError(null);

    try {
      const response = await api.recommend(buildProfilePrompt(searchQuery, profile), profile);
      setSearchResponse(response);
      setSchemeExplainMap({});
      if (!selectedSchemeIds.length) {
        setSelectedSchemeIds(response.results.slice(0, 2).map((item) => item.scheme_id));
      }
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Search failed.");
    } finally {
      setLoadingSearch(false);
    }
  };

  const handleEligibilityCheck = async () => {
    setLoadingEligibility(true);
    setError(null);

    try {
      const report = await api.eligibilityReport(profile);
      setEligibilityReport(report);
      setActiveView("eligibility-checker");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Eligibility check failed.");
    } finally {
      setLoadingEligibility(false);
    }
  };

  const handleToggleCompare = (schemeId: string) => {
    setSelectedSchemeIds((current) => {
      if (current.includes(schemeId)) {
        return current.filter((value) => value !== schemeId);
      }
      if (current.length >= 4) {
        return current;
      }
      return [...current, schemeId];
    });
  };

  const handleCompare = async () => {
    if (selectedSchemeIds.length < 2) {
      setError("Select at least two schemes for comparison.");
      return;
    }

    setLoadingComparison(true);
    setError(null);

    try {
      const response = await api.compare(selectedSchemeIds);
      setComparison(response.schemes);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Comparison failed.");
    } finally {
      setLoadingComparison(false);
    }
  };

  const handleExplainScheme = async (schemeId: string, schemeName: string) => {
    setLoadingExplainSchemeId(schemeId);
    setError(null);

    try {
      const response = await api.explainScheme(
        schemeId,
        `Explain ${schemeName} for this user profile in a clean detailed style: ${JSON.stringify(profile)}`
      );
      setSchemeExplainMap((current) => ({
        ...current,
        [schemeId]: { text: response.explanation, llmUsed: response.llm_used },
      }));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Failed to explain scheme.");
    } finally {
      setLoadingExplainSchemeId(null);
    }
  };

  const handleLogout = () => {
    setIsAuthenticated(false);
    setCurrentUser(null);
    setProfile({});
    setProfileForm(profileToForm({}));
    setShowProfilePopup(false);
    setActiveView("dashboard");
    const emptyThread = createEmptyChatThread();
    setChatThreads([emptyThread]);
    setActiveChatId(emptyThread.id);
    setSearchResponse(null);
    setEligibilityReport(null);
    setPolicyPdfFile(null);
    setPolicyKeypoints(null);
    setComparison([]);
    setSelectedSchemeIds([]);
    setSchemeExplainMap({});
    setLoginForm(loginSeed);
  };

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-[linear-gradient(160deg,_#081a45_0%,_#0f2f72_55%,_#1b8ca4_100%)] px-4 py-10">
        <div className="mx-auto grid w-full max-w-6xl gap-6 rounded-[2rem] border border-white/20 bg-white/10 p-6 backdrop-blur-xl md:grid-cols-[1.2fr_1fr] md:p-10">
          <section className="rounded-3xl bg-[linear-gradient(120deg,_rgba(255,255,255,0.16),_rgba(255,255,255,0.06))] p-7 text-white">
            <p className="inline-flex rounded-full bg-white/15 px-3 py-1 text-xs font-semibold uppercase tracking-[0.22em]">PolicyAI</p>
            <h1 className="mt-5 font-display text-5xl font-bold leading-tight">AI Powered Public Policy Intelligence</h1>
            <p className="mt-4 max-w-xl text-sm leading-7 text-white/80">
              Discover government schemes and policies personalized for you using agentic AI, grounded data, and transparent eligibility logic.
            </p>
          </section>

          <section className="rounded-3xl bg-white p-6 md:p-8">
            <div className="flex items-center gap-2 rounded-full bg-mist p-1">
              <button
                type="button"
                onClick={() => setAuthMode("login")}
                className={`rounded-full px-4 py-2 text-sm font-semibold ${authMode === "login" ? "bg-ink text-mist" : "text-ink/70"}`}
              >
                Login
              </button>
              <button
                type="button"
                onClick={() => setAuthMode("register")}
                className={`rounded-full px-4 py-2 text-sm font-semibold ${authMode === "register" ? "bg-ink text-mist" : "text-ink/70"}`}
              >
                Register
              </button>
            </div>

            <h2 className="mt-5 font-display text-3xl font-semibold text-ink">
              {authMode === "login" ? "Welcome back" : "Create your account"}
            </h2>
            <p className="mt-1 text-sm text-ink/65">
              {authMode === "login"
                ? "Login to continue with your saved profile."
                : "Register as a new user and store your details."}
            </p>

            <form className="mt-6 grid gap-4" onSubmit={handleAuth}>
              {authMode === "register" ? (
                <input
                  type="text"
                  placeholder="Full name"
                  value={loginForm.fullName}
                  onChange={(event) => setLoginForm((current) => ({ ...current, fullName: event.target.value }))}
                  className="rounded-2xl border border-ink/10 bg-mist px-4 py-3 outline-none focus:border-clay"
                />
              ) : null}

              <input
                type="email"
                placeholder="Email"
                value={loginForm.email}
                onChange={(event) => setLoginForm((current) => ({ ...current, email: event.target.value }))}
                className="rounded-2xl border border-ink/10 bg-mist px-4 py-3 outline-none focus:border-clay"
              />
              <input
                type="password"
                placeholder="Password"
                value={loginForm.password}
                onChange={(event) => setLoginForm((current) => ({ ...current, password: event.target.value }))}
                className="rounded-2xl border border-ink/10 bg-mist px-4 py-3 outline-none focus:border-clay"
              />
              <button
                type="submit"
                disabled={loadingAuth}
                className="rounded-full bg-ink px-6 py-3 text-sm font-semibold text-mist transition hover:bg-moss disabled:opacity-70"
              >
                {loadingAuth ? "Please wait..." : authMode === "login" ? "Enter dashboard" : "Register and continue"}
              </button>
            </form>

            {error ? <p className="mt-3 text-sm text-red-700">{error}</p> : null}
          </section>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#f4f7fb] text-ink">
      <div className="grid min-h-screen md:grid-cols-[245px_1fr]">
        <aside className="flex flex-col bg-[#0b1c4a] px-4 py-5 text-white">
          <div className="px-3 pb-4">
            <p className="font-display text-2xl font-bold">PolicyAI</p>
            <p className="text-xs text-white/70">AI Powered Policy Intelligence</p>
          </div>

          <nav className="mt-3 flex-1 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeView === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setActiveView(item.key)}
                  className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm transition ${
                    active ? "bg-[#193574] text-[#42d4c6]" : "text-white/80 hover:bg-[#11295f]"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </button>
              );
            })}
          </nav>

          <button
            type="button"
            onClick={handleLogout}
            className="mt-3 flex items-center justify-center gap-2 rounded-xl border border-white/15 px-3 py-2 text-sm text-white/90"
          >
            <LogOut className="h-4 w-4" />
            Logout
          </button>
        </aside>

        <main className="flex min-h-screen flex-col">
          <header className="flex items-center justify-between border-b border-ink/10 bg-white px-6 py-3">
            <div className="w-full max-w-md rounded-xl bg-[#f2f5fa] px-4 py-2 text-sm text-ink/45">
              Search policies, schemes, SDG goals...
            </div>
            <div className="ml-4 flex items-center gap-3">
              <button type="button" className="rounded-full bg-[#f2f5fa] p-2 text-ink/70">
                <Bell className="h-4 w-4" />
              </button>
              <div className="rounded-full bg-[#21428b] px-3 py-2 text-xs font-semibold text-white">{firstName.slice(0, 2).toUpperCase()}</div>
            </div>
          </header>

          <section className="flex-1 px-6 py-6">
            {error ? (
              <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                <AlertCircle className="h-4 w-4" />
                {error}
              </div>
            ) : null}

            {activeView === "dashboard" ? (
              <div className="space-y-6">
                <div className="overflow-hidden rounded-[2rem] bg-[linear-gradient(120deg,_#17387f_0%,_#1f4f97_45%,_#22a7a2_100%)] p-6 text-white shadow-[0_24px_60px_rgba(20,56,120,0.18)]">
                  <div className="grid gap-6 xl:grid-cols-[1.5fr_0.8fr]">
                    <div>
                      <div className="flex flex-wrap gap-2 text-xs font-semibold uppercase tracking-[0.16em] text-white/75">
                        <span className="rounded-full border border-white/20 bg-white/10 px-3 py-1">Live AI Assistance</span>
                        <span className="rounded-full border border-white/20 bg-white/10 px-3 py-1">Grounded Scheme Data</span>
                        <span className="rounded-full border border-white/20 bg-white/10 px-3 py-1">PDF Key Points</span>
                      </div>
                      <h1 className="mt-5 text-5xl font-bold leading-tight">AI Powered Public Policy Intelligence</h1>
                      <p className="mt-3 max-w-3xl text-sm leading-7 text-white/85">
                        Discover government schemes and policies personalized for you using AI, profile signals, and cleaner citizen-friendly responses.
                      </p>
                      <div className="mt-5 flex gap-2">
                        <input
                          value={dashboardPrompt}
                          onChange={(event) => setDashboardPrompt(event.target.value)}
                          className="w-full rounded-xl border border-white/70 bg-white px-4 py-3 text-sm text-ink placeholder:text-ink/45 outline-none"
                          placeholder="Ask PolicyAI like: I am a student starting an agriculture startup. Which schemes can support me?"
                        />
                        <button
                          type="button"
                          onClick={handleDashboardAnalyze}
                          className="rounded-xl bg-[#2bbca7] px-5 py-3 text-sm font-semibold text-white shadow-[0_10px_25px_rgba(23,188,167,0.25)]"
                        >
                          Analyze with AI
                        </button>
                      </div>
                    </div>

                    <div className="grid gap-3 rounded-2xl border border-white/12 bg-white/10 p-4 backdrop-blur-sm">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-white/70">Welcome</p>
                        <p className="mt-2 text-2xl font-semibold">{firstName}, your dashboard is live</p>
                      </div>
                      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-1">
                        <div className="rounded-2xl bg-white/10 p-4">
                          <p className="text-xs uppercase tracking-[0.14em] text-white/65">Profile Status</p>
                          <p className="mt-2 text-sm font-semibold text-white">{profileCompletionLabel}</p>
                        </div>
                        <div className="rounded-2xl bg-white/10 p-4">
                          <p className="text-xs uppercase tracking-[0.14em] text-white/65">Coverage</p>
                          <p className="mt-2 text-sm font-semibold text-white">
                            {overview?.total_categories || 0} categories and {overview?.total_schemes || 0} active schemes available now.
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
                  <StatCard title="Policies Analyzed" value={String((overview?.total_schemes || 0) * 156)} hint="+12% this month" />
                  <StatCard title="Active Government Schemes" value={String(overview?.total_schemes || 0)} hint="Data layer live" />
                  <StatCard title="SDG Goals Covered" value={String(Math.min((overview?.total_categories || 0) + 1, 17))} hint="Mapped categories" />
                  <StatCard title="Citizens Assisted" value="5,430" hint="+340 this week" />
                </div>

                <div className="grid gap-4 xl:grid-cols-[1.15fr_1fr]">
                  <section className="rounded-2xl border border-ink/10 bg-white p-5">
                    <div className="flex items-center justify-between gap-3">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-moss">Quick Actions</p>
                        <h3 className="mt-2 text-2xl font-semibold text-ink">Start from what you need</h3>
                      </div>
                    </div>
                    <div className="mt-4 grid gap-3 md:grid-cols-3">
                      <button
                        type="button"
                        onClick={() => setActiveView("ai-assistant")}
                        className="rounded-2xl border border-[#dce7fb] bg-[linear-gradient(135deg,_#f8fbff,_#eef4ff)] p-4 text-left transition hover:border-[#8fb0e9]"
                      >
                        <p className="text-sm font-semibold text-ink">Ask the AI Assistant</p>
                        <p className="mt-2 text-xs leading-6 text-ink/65">Get structured answers and policy guidance in clean language.</p>
                      </button>
                      <button
                        type="button"
                        onClick={() => setActiveView("scheme-recommendations")}
                        className="rounded-2xl border border-[#dff1ec] bg-[linear-gradient(135deg,_#f6fcfb,_#ecfaf5)] p-4 text-left transition hover:border-[#7fd4c7]"
                      >
                        <p className="text-sm font-semibold text-ink">Find matching schemes</p>
                        <p className="mt-2 text-xs leading-6 text-ink/65">Use your profile to shortlist the most relevant government schemes.</p>
                      </button>
                      <button
                        type="button"
                        onClick={() => setActiveView("eligibility-checker")}
                        className="rounded-2xl border border-[#f2e2c7] bg-[linear-gradient(135deg,_#fffaf1,_#fff3dd)] p-4 text-left transition hover:border-[#e6c17d]"
                      >
                        <p className="text-sm font-semibold text-ink">Check eligibility</p>
                        <p className="mt-2 text-xs leading-6 text-ink/65">See matched and unmet criteria before you apply anywhere.</p>
                      </button>
                    </div>
                  </section>

                  <section className="rounded-2xl border border-ink/10 bg-white p-5">
                    <p className="text-xs font-semibold uppercase tracking-[0.16em] text-moss">Profile Snapshot</p>
                    <h3 className="mt-2 text-2xl font-semibold text-ink">Personalization status</h3>
                    <div className="mt-4 space-y-3">
                      {profileSnapshot.map((item) => (
                        <div key={item} className="rounded-xl bg-[#f7f9fc] px-4 py-3 text-sm text-ink/75">
                          {item}
                        </div>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => setActiveView("user-profile")}
                      className="mt-4 rounded-xl bg-[#0b1c4a] px-4 py-2.5 text-sm font-semibold text-white"
                    >
                      Update Profile
                    </button>
                  </section>
                </div>

                <div className="grid gap-4 xl:grid-cols-[1.15fr_0.85fr]">
                  <section className="rounded-2xl border border-ink/10 bg-white p-5">
                    <div className="flex items-center justify-between gap-3">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-moss">Featured Schemes</p>
                        <h3 className="mt-2 text-2xl font-semibold text-ink">High-interest scheme categories</h3>
                      </div>
                      <button
                        type="button"
                        onClick={() => setActiveView("policy-search")}
                        className="rounded-full border border-ink/10 px-4 py-2 text-xs font-semibold text-ink/70"
                      >
                        View all schemes
                      </button>
                    </div>

                    <div className="mt-4 grid gap-3 md:grid-cols-3">
                      {featuredSchemes.map((scheme) => (
                        <article key={scheme.scheme_id} className="rounded-2xl border border-ink/10 bg-[#fbfcfe] p-4">
                          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-moss">{scheme.category}</p>
                          <h4 className="mt-2 text-lg font-semibold text-ink">{scheme.scheme_name}</h4>
                          <p className="mt-2 text-sm leading-6 text-ink/70">{scheme.summary}</p>
                          <button
                            type="button"
                            onClick={() => {
                              setActiveView("scheme-recommendations");
                              setSearchQuery(scheme.scheme_name);
                            }}
                            className="mt-4 rounded-full bg-[#eff4ff] px-3 py-1.5 text-xs font-semibold text-[#1f4f97]"
                          >
                            Explore scheme
                          </button>
                        </article>
                      ))}
                    </div>
                  </section>

                  <section className="rounded-2xl border border-ink/10 bg-white p-5">
                    <p className="text-xs font-semibold uppercase tracking-[0.16em] text-moss">Coverage Map</p>
                    <h3 className="mt-2 text-2xl font-semibold text-ink">Categories in your database</h3>
                    <div className="mt-4 flex flex-wrap gap-2">
                      {categoryPreview.map((category) => (
                        <span key={category} className="rounded-full bg-[#eef4ff] px-3 py-2 text-xs font-semibold text-[#1f4f97]">
                          {category}
                        </span>
                      ))}
                    </div>
                    <div className="mt-5 rounded-2xl bg-[linear-gradient(135deg,_#0b1c4a,_#17387f)] p-4 text-white">
                      <p className="text-xs uppercase tracking-[0.16em] text-white/65">Why this dashboard matters</p>
                      <p className="mt-2 text-sm leading-7 text-white/85">
                        Use the home screen to move quickly between AI help, recommendations, eligibility checks, and PDF policy summaries without hunting through menus.
                      </p>
                    </div>
                  </section>
                </div>
              </div>
            ) : null}

            {activeView === "ai-assistant" ? (
              <div className="grid gap-4 xl:grid-cols-[280px_1fr]">
                <aside className="rounded-2xl border border-ink/10 bg-white p-4">
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-moss">Chat History</p>
                      <h3 className="mt-1 text-xl font-semibold text-ink">Recent conversations</h3>
                    </div>
                    <button
                      type="button"
                      onClick={handleNewChat}
                      className="rounded-full bg-[#0b1c4a] px-3 py-2 text-xs font-semibold text-white"
                    >
                      New chat
                    </button>
                  </div>

                  <div className="mt-4 space-y-2">
                    {chatThreads.map((thread) => {
                      const isActive = thread.id === activeChatId;
                      return (
                        <button
                          key={thread.id}
                          type="button"
                          onClick={() => handleOpenChatThread(thread.id)}
                          className={`w-full rounded-2xl border px-3 py-3 text-left transition ${
                            isActive ? "border-[#8db5ff] bg-[#eef4ff]" : "border-ink/10 bg-[#fafbfd] hover:bg-[#f4f7fb]"
                          }`}
                        >
                          <p className="truncate text-sm font-semibold text-ink">{thread.title}</p>
                          <p className="mt-1 text-xs text-ink/50">{new Date(thread.updatedAt).toLocaleString()}</p>
                        </button>
                      );
                    })}
                  </div>
                </aside>

                <div className="rounded-2xl border border-ink/10 bg-white p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 className="text-4xl font-semibold text-ink">AI Policy Assistant</h2>
                      <p className="mt-2 text-sm text-ink/60">Open past chats, continue a thread, or start a new one.</p>
                    </div>
                    <p className="rounded-full bg-[#eef4ff] px-3 py-1 text-xs font-semibold text-[#1f4f97]">{activeChatThread.title}</p>
                  </div>

                  <form onSubmit={handlePolicyPdfKeypoints} className="mt-4 rounded-2xl border border-ink/10 bg-[linear-gradient(135deg,_#f8fbff,_#eef6ff)] p-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <p className="text-sm font-semibold text-ink">Policy PDF Key Points</p>
                        <p className="mt-1 max-w-2xl text-xs leading-6 text-ink/65">
                          Upload a government policy PDF and get the main points in easy, citizen-friendly language.
                        </p>
                      </div>
                      <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-[#1f4f97]">PDF only</span>
                    </div>

                    <div className="mt-4 flex flex-col gap-3 md:flex-row">
                      <label className="flex-1 cursor-pointer rounded-xl border border-dashed border-[#9bb4df] bg-white px-4 py-3 text-sm text-ink/70 hover:border-[#2f6fb8]">
                        <span className="block font-medium text-ink">{policyPdfFile ? policyPdfFile.name : "Choose a policy PDF"}</span>
                        <span className="mt-1 block text-xs text-ink/50">Upload one PDF to extract clear key points.</span>
                        <input
                          type="file"
                          accept="application/pdf,.pdf"
                          onChange={(event) => setPolicyPdfFile(event.target.files?.[0] ?? null)}
                          className="hidden"
                        />
                      </label>
                      <button
                        type="submit"
                        disabled={loadingPolicyKeypoints}
                        className="rounded-xl bg-[#1f4f97] px-5 py-3 text-sm font-semibold text-white disabled:opacity-70"
                      >
                        {loadingPolicyKeypoints ? "Reading PDF..." : "Get Key Points"}
                      </button>
                    </div>

                    {policyKeypoints ? (
                      <div className="mt-4 rounded-xl border border-white/70 bg-white p-4">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-moss">
                            {policyKeypoints.llm_used ? "AI Key Points" : "Basic Key Points"}
                          </p>
                          <p className="text-xs text-ink/50">{policyKeypoints.source_name}</p>
                        </div>
                        {policyKeypoints.note ? <p className="mt-2 text-xs text-amber-700">{policyKeypoints.note}</p> : null}
                        <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-7 text-ink/80">
                          {policyKeypoints.bullets.map((bullet) => (
                            <li key={bullet}>{bullet}</li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                  </form>

                  <div className="mt-4 h-[58vh] space-y-3 overflow-y-auto rounded-xl bg-[#f8fafc] p-4">
                    {chatMessages.map((msg, idx) => (
                      <div key={`${msg.role}-${idx}`} className="flex gap-3">
                        <div className="mt-0.5 rounded-full bg-[#2f6fb8] p-2 text-white">
                          <Bot className="h-4 w-4" />
                        </div>
                        <div className={`max-w-4xl whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-7 ${msg.role === "assistant" ? "bg-white text-ink/85" : "bg-[#1f4f97] text-white"}`}>
                          {msg.text}
                        </div>
                      </div>
                    ))}
                  </div>
                  <form onSubmit={handleChatSubmit} className="mt-4 flex gap-2">
                    <input
                      value={assistantPrompt}
                      onChange={(event) => setAssistantPrompt(event.target.value)}
                      className="w-full rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
                      placeholder="Ask about policy eligibility, support amount, application path..."
                    />
                    <button
                      type="submit"
                      disabled={loadingChat}
                      className="rounded-xl bg-[#1f4f97] px-4 py-3 text-sm font-semibold text-white disabled:opacity-70"
                    >
                      {loadingChat ? "Thinking..." : "Send"}
                    </button>
                  </form>
                </div>
              </div>
            ) : null}

            {activeView === "policy-search" || activeView === "scheme-recommendations" ? (
              <div className="space-y-4">
                <h2 className="text-4xl font-semibold text-ink">
                  {activeView === "policy-search" ? "Policy Search" : "Scheme Recommendations"}
                </h2>
                <form onSubmit={handlePolicySearch} className="rounded-2xl border border-ink/10 bg-white p-4">
                  <input
                    value={searchQuery}
                    onChange={(event) => setSearchQuery(event.target.value)}
                    className="w-full rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
                    placeholder="Search policies by name, sector, or keyword..."
                  />
                  <button
                    type="submit"
                    disabled={loadingSearch}
                    className="mt-3 rounded-xl bg-[#1f4f97] px-4 py-2 text-sm font-semibold text-white disabled:opacity-70"
                  >
                    {loadingSearch ? "Searching..." : "Search"}
                  </button>
                </form>

                {searchResponse ? (
                  <div className="grid gap-4 xl:grid-cols-3">
                    {searchResponse.results.map((item) => (
                      <article key={item.scheme_id} className="rounded-2xl border border-ink/10 bg-white p-4">
                        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-moss">{item.category}</p>
                        <h3 className="mt-2 text-xl font-semibold text-ink">{item.scheme_name}</h3>
                        <p className="mt-2 text-sm text-ink/75">{item.summary}</p>
                        <p className="mt-2 text-xs text-ink/60">Eligibility fit: {Math.round(item.score * 100)}%</p>
                        <div className="mt-3 flex flex-wrap gap-2">
                          <button
                            type="button"
                            onClick={() => handleToggleCompare(item.scheme_id)}
                            className={`rounded-full px-3 py-1 text-xs font-semibold ${
                              selectedSchemeIds.includes(item.scheme_id) ? "bg-[#2bbca7] text-white" : "bg-[#1f4f97] text-white"
                            }`}
                          >
                            {selectedSchemeIds.includes(item.scheme_id) ? "Selected" : "Select"}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleExplainScheme(item.scheme_id, item.scheme_name)}
                            disabled={loadingExplainSchemeId === item.scheme_id}
                            className="rounded-full border border-ink/20 px-3 py-1 text-xs font-semibold text-ink/75 disabled:opacity-60"
                          >
                            {loadingExplainSchemeId === item.scheme_id ? "Explaining..." : "Ask AI"}
                          </button>
                        </div>
                        {schemeExplainMap[item.scheme_id] ? (
                          <div className="mt-3 rounded-xl bg-[#f8fafc] p-3 text-sm leading-6 text-ink/80">
                            <p className="text-xs font-semibold uppercase tracking-[0.15em] text-moss">
                              {schemeExplainMap[item.scheme_id].llmUsed ? "Gemini Response" : "Grounded Explanation"}
                            </p>
                            <p className="mt-1">{schemeExplainMap[item.scheme_id].text}</p>
                          </div>
                        ) : null}
                      </article>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-ink/65">Run a search to see scheme cards.</p>
                )}

                <div className="rounded-2xl border border-ink/10 bg-white p-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xl font-semibold text-ink">Compare Selected Schemes</h3>
                    <button
                      type="button"
                      onClick={handleCompare}
                      disabled={loadingComparison || selectedSchemeIds.length < 2}
                      className="rounded-xl bg-[#2bbca7] px-4 py-2 text-sm font-semibold text-white disabled:opacity-70"
                    >
                      {loadingComparison ? "Comparing..." : "Compare"}
                    </button>
                  </div>

                  {comparison.length > 0 ? (
                    <div className="mt-3 overflow-x-auto">
                      <table className="min-w-full border-separate border-spacing-0">
                        <thead>
                          <tr>
                            <th className="rounded-l-xl bg-[#0b1c4a] px-3 py-2 text-left text-xs uppercase tracking-[0.12em] text-white">Field</th>
                            {comparison.map((scheme, index) => (
                              <th
                                key={scheme.scheme_id}
                                className={`${index === comparison.length - 1 ? "rounded-r-xl" : ""} bg-[#0b1c4a] px-3 py-2 text-left text-xs uppercase tracking-[0.12em] text-white`}
                              >
                                {scheme.scheme_name}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {[
                            ["Category", (scheme: ComparisonScheme) => scheme.category],
                            ["Benefits", (scheme: ComparisonScheme) => scheme.benefits.join("; ")],
                            ["Documents", (scheme: ComparisonScheme) => scheme.documents_required.join("; ")],
                          ].map(([label, resolver]) => (
                            <tr key={label as string}>
                              <td className="border-b border-ink/10 bg-[#f6f8fc] px-3 py-2 text-sm font-semibold text-ink">{label as string}</td>
                              {comparison.map((scheme) => (
                                <td key={`${scheme.scheme_id}-${label as string}`} className="border-b border-ink/10 bg-white px-3 py-2 text-sm text-ink/75">
                                  {(resolver as (scheme: ComparisonScheme) => string)(scheme)}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="mt-3 text-sm text-ink/65">Select at least two schemes to compare.</p>
                  )}
                </div>
              </div>
            ) : null}

            {activeView === "eligibility-checker" ? (
              <div className="mx-auto max-w-3xl rounded-2xl border border-ink/10 bg-white p-6">
                <h2 className="text-4xl font-semibold text-ink">Eligibility Checker</h2>
                <p className="mt-2 text-sm text-ink/60">Cross-check your profile and discover eligible schemes with matched and unmet criteria.</p>
                <div className="mt-4 grid gap-3">
                  <input value={currentUser?.full_name || ""} readOnly className="rounded-xl border border-ink/10 bg-[#f1f5fa] px-4 py-3 text-sm" />
                  <input value={profileForm.occupation} readOnly className="rounded-xl border border-ink/10 bg-[#f1f5fa] px-4 py-3 text-sm" />
                  <input value={profileForm.location} readOnly className="rounded-xl border border-ink/10 bg-[#f1f5fa] px-4 py-3 text-sm" />
                  <input value={profileForm.annualIncome} readOnly className="rounded-xl border border-ink/10 bg-[#f1f5fa] px-4 py-3 text-sm" />
                </div>
                <button
                  type="button"
                  onClick={handleEligibilityCheck}
                  disabled={loadingEligibility}
                  className="mt-4 w-full rounded-xl bg-[linear-gradient(120deg,_#1a3c83,_#20a8a3)] px-4 py-3 text-sm font-semibold text-white disabled:opacity-70"
                >
                  {loadingEligibility ? "Checking..." : "Check Eligible Schemes"}
                </button>

                {eligibilityReport ? (
                  <div className="mt-5 rounded-2xl border border-ink/10 bg-[#f8fafc] p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-ink">
                        Eligible: {eligibilityReport.eligible_count} of {eligibilityReport.report.length} shortlisted schemes
                      </p>
                      <p className="text-xs text-ink/60">Checked across {eligibilityReport.total_schemes_checked} schemes</p>
                    </div>
                    <div className="mt-4 space-y-3">
                      {eligibilityReport.report.map((item) => (
                        <article key={item.scheme_id} className="rounded-xl border border-ink/10 bg-white p-3">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <h3 className="text-base font-semibold text-ink">{item.scheme_name}</h3>
                            <span className={`rounded-full px-3 py-1 text-xs font-semibold ${item.eligible ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"}`}>
                              {item.eligible ? "Eligible" : "Review required"} ({Math.round(item.score * 100)}%)
                            </span>
                          </div>
                          <p className="mt-1 text-sm text-ink/70">{item.summary}</p>
                          <p className="mt-2 text-xs font-semibold uppercase tracking-[0.14em] text-moss">Matched criteria</p>
                          <p className="text-sm text-ink/75">{item.matched_criteria.join("; ") || "No matched criteria available."}</p>
                          {item.unmet_criteria.length ? (
                            <>
                              <p className="mt-2 text-xs font-semibold uppercase tracking-[0.14em] text-red-600">Unmet criteria</p>
                              <p className="text-sm text-red-700/90">{item.unmet_criteria.join("; ")}</p>
                            </>
                          ) : null}
                          <a className="mt-2 inline-block text-xs font-semibold text-[#1f4f97]" href={item.official_portal} target="_blank" rel="noreferrer">
                            Open official scheme page
                          </a>
                        </article>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}

            {activeView === "user-profile" ? (
              <div className="mx-auto max-w-4xl rounded-2xl border border-ink/10 bg-white p-6">
                <h2 className="text-4xl font-semibold text-ink">User Profile</h2>
                <p className="mt-2 text-sm text-ink/60">Age and income are validated numeric fields to avoid accidental incremental values.</p>

                <div className="mt-5 grid gap-3 md:grid-cols-2">
                  <input
                    type="text"
                    inputMode="numeric"
                    placeholder="Age"
                    value={profileForm.age}
                    onChange={(event) => setProfileForm((current) => ({ ...current, age: event.target.value.replace(/\D/g, "") }))}
                    className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
                  />
                  <input
                    type="text"
                    inputMode="numeric"
                    placeholder="Annual income"
                    value={profileForm.annualIncome}
                    onChange={(event) =>
                      setProfileForm((current) => ({ ...current, annualIncome: event.target.value.replace(/\D/g, "") }))
                    }
                    className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
                  />
                  <input
                    type="text"
                    placeholder="Occupation"
                    value={profileForm.occupation}
                    onChange={(event) => setProfileForm((current) => ({ ...current, occupation: event.target.value }))}
                    className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
                  />
                  <input
                    type="text"
                    placeholder="Location"
                    value={profileForm.location}
                    onChange={(event) => setProfileForm((current) => ({ ...current, location: event.target.value }))}
                    className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
                  />
                  <input
                    type="text"
                    placeholder="Category"
                    value={profileForm.category}
                    onChange={(event) => setProfileForm((current) => ({ ...current, category: event.target.value }))}
                    className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
                  />
                  <input
                    type="text"
                    placeholder="Gender"
                    value={profileForm.gender}
                    onChange={(event) => setProfileForm((current) => ({ ...current, gender: event.target.value }))}
                    className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
                  />
                </div>

                <div className="mt-4 grid gap-3 md:grid-cols-2">
                  {[
                    ["needsEducation", "Needs education support"],
                    ["needsHealthcare", "Needs healthcare support"],
                    ["needsHousing", "Needs housing support"],
                    ["needsBusiness", "Needs business support"],
                    ["isFarmer", "Farmer profile"],
                  ].map(([key, label]) => (
                    <label key={key} className="flex items-center gap-3 rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm text-ink/80">
                      <input
                        type="checkbox"
                        checked={Boolean(profileForm[key as keyof ProfileForm])}
                        onChange={(event) =>
                          setProfileForm((current) => ({ ...current, [key]: event.target.checked }))
                        }
                        className="h-4 w-4 accent-[#1f4f97]"
                      />
                      {label}
                    </label>
                  ))}
                </div>

                <div className="mt-5 flex gap-3">
                  <button
                    type="button"
                    onClick={() => void saveProfile(false)}
                    disabled={loadingProfileSave}
                    className="rounded-xl bg-[#1f4f97] px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-70"
                  >
                    {loadingProfileSave ? "Saving..." : "Save profile"}
                  </button>
                  <button
                    type="button"
                    onClick={handleEligibilityCheck}
                    className="rounded-xl bg-[#2bbca7] px-5 py-2.5 text-sm font-semibold text-white"
                  >
                    Run eligibility
                  </button>
                </div>
              </div>
            ) : null}

          </section>
        </main>
      </div>

      {showProfilePopup ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#061230]/55 p-4 backdrop-blur-sm">
          <div className="w-full max-w-3xl rounded-3xl bg-white p-6 shadow-soft">
            <h3 className="text-3xl font-semibold text-ink">Complete your profile first</h3>
            <p className="mt-1 text-sm text-ink/65">
              This helps us cross-check eligibility and provide personalized recommendations.
            </p>

            <div className="mt-4 grid gap-3 md:grid-cols-2">
              <input
                type="text"
                inputMode="numeric"
                placeholder="Age"
                value={profileForm.age}
                onChange={(event) => setProfileForm((current) => ({ ...current, age: event.target.value.replace(/\D/g, "") }))}
                className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
              />
              <input
                type="text"
                inputMode="numeric"
                placeholder="Annual income"
                value={profileForm.annualIncome}
                onChange={(event) =>
                  setProfileForm((current) => ({ ...current, annualIncome: event.target.value.replace(/\D/g, "") }))
                }
                className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
              />
              <input
                type="text"
                placeholder="Occupation"
                value={profileForm.occupation}
                onChange={(event) => setProfileForm((current) => ({ ...current, occupation: event.target.value }))}
                className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
              />
              <input
                type="text"
                placeholder="Location"
                value={profileForm.location}
                onChange={(event) => setProfileForm((current) => ({ ...current, location: event.target.value }))}
                className="rounded-xl border border-ink/10 bg-[#f8fafc] px-4 py-3 text-sm outline-none focus:border-[#2f6fb8]"
              />
            </div>

            <div className="mt-5 flex gap-3">
              <button
                type="button"
                onClick={() => void saveProfile(true)}
                disabled={loadingProfileSave}
                className="rounded-xl bg-[#1f4f97] px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-70"
              >
                {loadingProfileSave ? "Saving..." : "Save and continue"}
              </button>
              <button
                type="button"
                onClick={handleLogout}
                className="rounded-xl border border-ink/15 px-5 py-2.5 text-sm font-semibold text-ink/75"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

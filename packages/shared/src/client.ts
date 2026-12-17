import type {
  AuthTokensResponse,
  Brand,
  BrandInput,
  CreatorProfile,
  CreatorUpdatePayload,
  Deal,
  DealCreateInput,
  DealDetail,
  DealReminder,
  JevRules,
  NotificationItem,
  PerformanceSummary,
  PersonaQuestionsResponse,
  PersonaSubmitResponse,
  PlatformSourceStatus,
  PostFeedback,
  RevenueInsights,
  RevenueReport,
  RunPipelineResponse,
  TokenUsageSummary,
  TopicDetail,
  TopicItem,
  TopicsListResponse,
  TrendItem,
} from "./types";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export interface TokenStorage {
  getAccessToken: () => string | null;
  getRefreshToken: () => string | null;
  setTokens: (access: string, refresh: string) => void;
  clearTokens: () => void;
}

export class CreatorAgentClient {
  private baseUrl: string;
  private storage: TokenStorage;
  private refreshPromise: Promise<string | null> | null = null;

  constructor(baseUrl: string, storage: TokenStorage) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
    this.storage = storage;
  }

  getStreamUrl(): string {
    const token = this.storage.getAccessToken() || "";
    return `${this.baseUrl}/api/v1/stream/topics?token=${encodeURIComponent(token)}`;
  }

  getExportCsvUrl(): string {
    return `${this.baseUrl}/api/v1/reports/export.csv`;
  }

  private async tryRefresh(): Promise<string | null> {
    if (this.refreshPromise) return this.refreshPromise;
    const rt = this.storage.getRefreshToken();
    if (!rt) return null;

    this.refreshPromise = (async () => {
      try {
        const res = await fetch(`${this.baseUrl}/api/v1/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: rt }),
        });
        if (!res.ok) {
          this.storage.clearTokens();
          return null;
        }
        const data = (await res.json()) as AuthTokensResponse;
        this.storage.setTokens(data.access_token, data.refresh_token);
        return data.access_token;
      } catch {
        return null;
      } finally {
        this.refreshPromise = null;
      }
    })();

    return this.refreshPromise;
  }

  async request<T>(path: string, init: RequestInit = {}, auth = true): Promise<T> {
    const headers = new Headers(init.headers);
    if (!headers.has("Content-Type") && init.body && !(init.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
    if (auth) {
      const token = this.storage.getAccessToken();
      if (token) headers.set("Authorization", `Bearer ${token}`);
    }

    let res = await fetch(`${this.baseUrl}${path}`, { ...init, headers });
    if (res.status === 401 && auth) {
      const fresh = await this.tryRefresh();
      if (fresh) {
        headers.set("Authorization", `Bearer ${fresh}`);
        res = await fetch(`${this.baseUrl}${path}`, { ...init, headers });
      }
    }

    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const errJson = await res.json();
        detail = errJson.detail || JSON.stringify(errJson);
      } catch {
        // ignore non-json
      }
      throw new ApiError(res.status, detail);
    }

    if (res.status === 204) {
      return undefined as T;
    }
    return (await res.json()) as T;
  }

  async downloadCsv(path: string): Promise<string> {
    const token = this.storage.getAccessToken();
    const res = await fetch(`${this.baseUrl}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new ApiError(res.status, "Failed to export CSV");
    return await res.text();
  }

  // Auth
  getAuthConfig() {
    return this.request<{ demo_enabled: boolean }>("/api/v1/auth/config", {}, false);
  }

  register(email: string, password: string, display_name: string) {
    return this.request<AuthTokensResponse>(
      "/api/v1/auth/register",
      { method: "POST", body: JSON.stringify({ email, password, display_name }) },
      false
    );
  }

  login(email: string, password: string) {
    return this.request<AuthTokensResponse>(
      "/api/v1/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
      false
    );
  }

  demoLogin() {
    return this.request<AuthTokensResponse>("/api/v1/auth/demo", { method: "POST" }, false);
  }

  forgotPassword(email: string) {
    return this.request<{ message: string }>(
      "/api/v1/auth/forgot-password",
      { method: "POST", body: JSON.stringify({ email }) },
      false
    );
  }

  resetPassword(token: string, new_password: string) {
    return this.request<{ message: string }>(
      "/api/v1/auth/reset-password",
      { method: "POST", body: JSON.stringify({ token, new_password }) },
      false
    );
  }

  logout(refreshToken: string) {
    return this.request<void>(
      "/api/v1/auth/logout",
      { method: "POST", body: JSON.stringify({ refresh_token: refreshToken }) },
      false
    );
  }

  // Creator & Persona
  getCreator() {
    return this.request<CreatorProfile>("/api/v1/creator");
  }

  updateCreator(payload: CreatorUpdatePayload) {
    return this.request<CreatorProfile>("/api/v1/creator", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  getPersonaQuestions() {
    return this.request<PersonaQuestionsResponse>("/api/v1/persona/questions/next");
  }

  submitPersonaAnswers(payload: {
    answers: Array<{ question_key: string; answer_text: string }>;
    confirm: boolean;
    persona_overrides?: CreatorUpdatePayload;
  }) {
    return this.request<PersonaSubmitResponse>("/api/v1/persona/answers", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  // Topics & Trends
  getTopTopics(limit = 10) {
    return this.request<TopicsListResponse>(`/api/v1/topics/top?limit=${limit}`);
  }

  listTopics(params: {
    sort?: string;
    platform?: string;
    format?: string;
    min_score?: number;
    max_score?: number;
    page?: number;
    page_size?: number;
  }) {
    const qs = new URLSearchParams();
    if (params.sort) qs.set("sort", params.sort);
    if (params.platform) qs.set("platform", params.platform);
    if (params.format) qs.set("format", params.format);
    if (params.min_score !== undefined) qs.set("min_score", String(params.min_score));
    if (params.max_score !== undefined) qs.set("max_score", String(params.max_score));
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    return this.request<TopicsListResponse>(`/api/v1/topics?${qs.toString()}`);
  }

  getTopicDetail(id: number) {
    return this.request<TopicDetail>(`/api/v1/topics/${id}`);
  }

  runPipeline() {
    return this.request<RunPipelineResponse>("/api/v1/topics/run", { method: "POST" });
  }

  topicAction(id: number, action: "accept" | "reject" | "save" | "posted") {
    return this.request<{ id: number; status: string }>(`/api/v1/topics/${id}/${action}`, {
      method: "POST",
    });
  }

  listTrends(params: { platform?: string; region?: string; niche?: string; days?: number }) {
    const qs = new URLSearchParams();
    if (params.platform) qs.set("platform", params.platform);
    if (params.region) qs.set("region", params.region);
    if (params.niche) qs.set("niche", params.niche);
    if (params.days) qs.set("days", String(Math.min(6, params.days)));
    return this.request<TrendItem[]>(`/api/v1/trends?${qs.toString()}`);
  }

  listPlatformSources() {
    return this.request<PlatformSourceStatus[]>("/api/v1/trends/sources");
  }

  createIdeaFromTrend(trendId: number, payload: { format?: string; custom_note?: string }) {
    return this.request<TopicItem>(`/api/v1/trends/${trendId}/idea`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  // Performance
  logDraftFeedback(
    draftId: number,
    payload: {
      posted_url: string;
      views: number;
      likes: number;
      comments: number;
      shares: number;
      watch_time_pct: number;
    }
  ) {
    return this.request<PostFeedback>(`/api/v1/drafts/${draftId}/feedback`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  getPerformanceSummary() {
    return this.request<PerformanceSummary>("/api/v1/performance/summary");
  }

  // Jev & Tokens
  getJevRules() {
    return this.request<JevRules>("/api/v1/jev/rules");
  }

  updateJevRules(yaml_text: string) {
    return this.request<JevRules>("/api/v1/jev/rules", {
      method: "PUT",
      body: JSON.stringify({ yaml_text }),
    });
  }

  getTokenUsage() {
    return this.request<TokenUsageSummary>("/api/v1/tokens/usage");
  }

  // Brands & Deals
  listBrands() {
    return this.request<Brand[]>("/api/v1/brands");
  }

  createBrand(payload: BrandInput) {
    return this.request<Brand>("/api/v1/brands", { method: "POST", body: JSON.stringify(payload) });
  }

  updateBrand(id: number, payload: Partial<BrandInput>) {
    return this.request<Brand>(`/api/v1/brands/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  listDeals(status?: string) {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return this.request<Deal[]>(`/api/v1/deals${qs}`);
  }

  listUpcomingDueDeals(withinDays = 14) {
    return this.request<Deal[]>(`/api/v1/deals/upcoming-due?within_days=${withinDays}`);
  }

  getDealDetail(id: number) {
    return this.request<DealDetail>(`/api/v1/deals/${id}`);
  }

  createDeal(payload: DealCreateInput) {
    return this.request<DealDetail>("/api/v1/deals", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  updateDeal(id: number, payload: Partial<DealCreateInput>) {
    return this.request<DealDetail>(`/api/v1/deals/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  deleteDeal(id: number) {
    return this.request<void>(`/api/v1/deals/${id}`, { method: "DELETE" });
  }

  addPayment(
    dealId: number,
    payload: { amount: number; received_at: string; method: string; notes?: string }
  ) {
    return this.request<DealDetail>(`/api/v1/deals/${dealId}/payments`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  replaceDealReminders(
    dealId: number,
    reminders: Array<{ audience: "creator" | "brand"; kind: string; remind_at: string; channel: "email" | "in_app" }>
  ) {
    return this.request<DealReminder[]>(`/api/v1/deals/${dealId}/reminders`, {
      method: "PUT",
      body: JSON.stringify({ reminders }),
    });
  }

  processRemindersNow() {
    return this.request<{ marked_overdue: number; sent_reminders: number; followups_scheduled: number }>(
      "/api/v1/deals/reminders/process",
      { method: "POST" }
    );
  }

  // Reports & Notifications
  getRevenueReport(period: "month" | "quarter" | "year" = "month") {
    return this.request<RevenueReport>(`/api/v1/reports/revenue?period=${period}`);
  }

  getRevenueInsights() {
    return this.request<RevenueInsights>("/api/v1/reports/insights");
  }

  listNotifications(unreadOnly = false) {
    return this.request<NotificationItem[]>(`/api/v1/notifications?unread_only=${unreadOnly}`);
  }

  markNotificationRead(id: number) {
    return this.request<NotificationItem>(`/api/v1/notifications/${id}/read`, { method: "POST" });
  }

  markAllNotificationsRead() {
    return this.request<{ marked_read: number }>("/api/v1/notifications/read-all", { method: "POST" });
  }
}

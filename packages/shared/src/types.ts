export type GoalType = "money" | "fame" | "growth" | "other";
export type AgentStatusType = "running" | "paused";
export type DealStatus = "negotiating" | "active" | "invoiced" | "paid" | "overdue" | "cancelled";

export interface AuthUser {
  id: number;
  email: string;
  created_at: string;
}

export interface AuthTokensResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: AuthUser;
  onboarded: boolean;
}

export interface CreatorProfile {
  id: number;
  user_id: number;
  display_name: string;
  niche: string;
  audience: string;
  tone: string;
  goal: GoalType | string;
  languages: string[];
  platforms: string[];
  topics_to_avoid: string[];
  persona_json: Record<string, unknown>;
  feedback_weights_json: {
    formats?: Record<string, number>;
    platforms?: Record<string, number>;
    sample_count?: number;
    updated_at?: string;
  };
  agent_status: AgentStatusType | string;
  email_digest_timing: string;
  email_alerts_enabled: boolean;
  last_agent_run_at: string | null;
  onboarded_at: string | null;
}

export interface CreatorUpdatePayload {
  display_name?: string;
  niche?: string;
  audience?: string;
  tone?: string;
  goal?: GoalType;
  languages?: string[];
  platforms?: string[];
  topics_to_avoid?: string[];
  agent_status?: AgentStatusType;
  email_digest_timing?: string;
  email_alerts_enabled?: boolean;
}

export interface PersonaQuestion {
  key: string;
  step: number;
  total_steps: number;
  prompt: string;
  helper: string;
  input_type: "text" | "multi_select" | "single_select" | "tags";
  options: string[];
  current_answer: string;
}

export interface PersonaQuestionsResponse {
  questions: PersonaQuestion[];
  next_question: PersonaQuestion | null;
  completed_count: number;
  total_count: number;
}

export interface PersonaSubmitResponse {
  creator: CreatorProfile;
  generated_topics_count: number;
}

export interface TrendItem {
  id: number;
  platform: string;
  external_id: string;
  url: string;
  title: string;
  creator_handle: string;
  niche: string;
  views: number;
  likes: number;
  comments: number;
  shares: number;
  velocity: number;
  engagement_rate: number;
  age_days: number;
  published_at: string;
  scraped_at: string;
  region: string;
}

export interface IdeaScore {
  relevance: number;
  virality: number;
  goal_fit: number;
  novelty: number;
  feasibility: number;
  total: number;
  validated: boolean;
  noul_checks: Record<string, number>;
  jev_choice_prob: number;
  jev_confidence: number;
  low_confidence_fallback: boolean;
  rule_version: number;
  scored_at: string;
}

export interface TopicItem {
  id: number;
  idea_id: number;
  rank: number;
  status: string;
  is_jev_top5: boolean;
  is_final_pick: boolean;
  rule_version: number;
  why_picked: string;
  batch_id: string;
  generated_at: string;
  title: string;
  angle: string;
  hook: string;
  outline: string[];
  format: string;
  platforms: string[];
  rationale: string;
  source_count: number;
  score: IdeaScore;
}

export interface TopicDetail extends TopicItem {
  sources: TrendItem[];
}

export interface TopicsListResponse {
  items: TopicItem[];
  total: number;
  page: number;
  page_size: number;
  last_updated_at: string | null;
  agent_status: string;
  active_rule_version: number;
}

export interface RunPipelineResponse {
  status: string;
  collected_count: number;
  dropped_stale_count: number;
  generated_ideas_count: number;
  scored_count: number;
  final_pick_draft_id: number | null;
  rule_version: number;
  budget_exceeded: boolean;
}

export interface PostFeedback {
  id: number;
  draft_id: number;
  topic_title: string;
  topic_format: string;
  posted_url: string;
  views: number;
  likes: number;
  comments: number;
  shares: number;
  watch_time_pct: number;
  reported_at: string;
}

export interface PerformanceSummary {
  total_posted: number;
  total_accepted: number;
  avg_views: number;
  avg_watch_time_pct: number;
  best_format: string | null;
  format_breakdown: Array<{
    format: string;
    posts: number;
    avg_views: number;
    avg_watch_time_pct: number;
  }>;
  trend_series: Array<{
    date: string;
    title: string;
    views: number;
    watch_time_pct: number;
  }>;
  feedback_weights: CreatorProfile["feedback_weights_json"];
  recent_drafts: TopicItem[];
  feedback_logs: PostFeedback[];
}

export interface JevRules {
  version: number;
  yaml_text: string;
  parsed: Record<string, unknown>;
  active: boolean;
  created_at: string;
}

export interface TokenUsageSummary {
  creator_tokens_today: number;
  creator_daily_budget: number;
  global_tokens_today: number;
  global_daily_budget: number;
  creator_cost_today_usd: number;
  recent_logs: Array<{
    id: number;
    job_name: string;
    model: string;
    input_tokens: number;
    output_tokens: number;
    cost_est: number;
    cached: boolean;
    created_at: string;
  }>;
}

export interface PlatformSourceStatus {
  platform: string;
  collector_class: string;
  enabled: boolean;
  quota_used_today: number;
  quota_daily_limit: number;
  last_run_at: string | null;
}

export interface Brand {
  id: number;
  name: string;
  contact_name: string;
  contact_email: string;
  agency_name: string;
  agency_number: string;
  category: string;
  total_deals: number;
  total_revenue: number;
  created_at: string;
}

export interface BrandInput {
  name: string;
  contact_name?: string;
  contact_email?: string;
  agency_name?: string;
  agency_number?: string;
  category?: string;
}

export interface DealReminder {
  id: number;
  deal_id: number;
  audience: "creator" | "brand" | string;
  kind: string;
  remind_at: string;
  sent_at: string | null;
  channel: "email" | "in_app" | string;
}

export interface Payment {
  id: number;
  deal_id: number;
  amount: number;
  received_at: string;
  method: string;
  notes: string;
}

export interface Deal {
  id: number;
  brand_id: number;
  brand_name: string;
  brand_category: string;
  title: string;
  agency_name: string;
  agency_number: string;
  price_amount: number;
  currency: string;
  gst_percent: number;
  gst_amount: number;
  total_amount: number;
  paid_amount: number;
  payment_terms_days: number;
  invoice_date: string;
  due_date: string;
  days_until_due: number;
  status: DealStatus | string;
  notes: string;
  created_at: string;
}

export interface DealDetail extends Deal {
  brand: Brand;
  reminders: DealReminder[];
  payments: Payment[];
}

export interface DealCreateInput {
  brand_id?: number;
  new_brand?: BrandInput;
  title: string;
  agency_name?: string;
  agency_number?: string;
  price_amount: number;
  currency?: string;
  gst_percent?: number;
  payment_terms_days: number;
  invoice_date: string;
  due_date?: string;
  status?: DealStatus;
  notes?: string;
}

export interface RevenueBucket {
  label: string;
  period_key: string;
  revenue_total: number;
  subtotal_price: number;
  gst_total: number;
  deal_count: number;
  paid_count: number;
}

export interface RevenueReport {
  period: string;
  currency: string;
  buckets: RevenueBucket[];
  total_revenue: number;
  collected_revenue: number;
  outstanding_revenue: number;
}

export interface RevenueInsights {
  best_month: RevenueBucket | null;
  best_quarter: RevenueBucket | null;
  lowest_month: RevenueBucket | null;
  top_drivers: Array<{
    brand: string;
    category: string;
    revenue: number;
    deals: number;
    avg_deal_size: number;
  }>;
  dips_and_planning: string[];
  outlook_summary: string;
}

export interface NotificationItem {
  id: number;
  kind: string;
  title: string;
  body: string;
  link: string;
  read_at: string | null;
  created_at: string;
}

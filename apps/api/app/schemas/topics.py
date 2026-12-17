from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class TrendItemOut(BaseModel):
    id: int
    platform: str
    external_id: str
    url: str
    title: str
    creator_handle: str
    niche: str
    views: int
    likes: int
    comments: int
    shares: int
    velocity: float
    engagement_rate: float
    age_days: float
    published_at: datetime
    scraped_at: datetime
    region: str


class IdeaScoreOut(BaseModel):
    relevance: float
    virality: float
    goal_fit: float
    novelty: float
    feasibility: float
    total: float
    validated: bool
    noul_checks: dict[str, float]
    jev_choice_prob: float
    jev_confidence: float
    low_confidence_fallback: bool
    rule_version: int
    scored_at: datetime


class TopicItemOut(BaseModel):
    id: int  # draft id
    idea_id: int
    rank: int
    status: str
    is_jev_top5: bool
    is_final_pick: bool
    rule_version: int
    why_picked: str
    batch_id: str
    generated_at: datetime
    title: str
    angle: str
    hook: str
    outline: list[str]
    format: str
    platforms: list[str]
    rationale: str
    source_count: int
    score: IdeaScoreOut


class TopicDetailOut(TopicItemOut):
    sources: list[TrendItemOut]


class TopicsListResponse(BaseModel):
    items: list[TopicItemOut]
    total: int
    page: int
    page_size: int
    last_updated_at: datetime | None
    agent_status: str
    active_rule_version: int


class TopicActionResponse(BaseModel):
    id: int
    status: str


class CreateIdeaFromTrendRequest(BaseModel):
    format: str | None = None
    custom_note: str | None = None


class PostFeedbackCreate(BaseModel):
    posted_url: str = Field(min_length=4, max_length=512)
    views: int = Field(ge=0)
    likes: int = Field(ge=0)
    comments: int = Field(ge=0)
    shares: int = Field(ge=0)
    watch_time_pct: float = Field(ge=0.0, le=100.0)


class PostFeedbackOut(BaseModel):
    id: int
    draft_id: int
    topic_title: str
    topic_format: str
    posted_url: str
    views: int
    likes: int
    comments: int
    shares: int
    watch_time_pct: float
    reported_at: datetime


class PerformanceSummaryOut(BaseModel):
    total_posted: int
    total_accepted: int
    avg_views: float
    avg_watch_time_pct: float
    best_format: str | None
    format_breakdown: list[dict[str, Any]]
    trend_series: list[dict[str, Any]]
    feedback_weights: dict[str, Any]
    recent_drafts: list[TopicItemOut]
    feedback_logs: list[PostFeedbackOut]


class JevRulesOut(BaseModel):
    version: int
    yaml_text: str
    parsed: dict[str, Any]
    active: bool
    created_at: datetime


class JevRulesUpdateRequest(BaseModel):
    yaml_text: str


class TokenUsageSummaryOut(BaseModel):
    creator_tokens_today: int
    creator_daily_budget: int
    global_tokens_today: int
    global_daily_budget: int
    creator_cost_today_usd: float
    recent_logs: list[dict[str, Any]]


class RunPipelineResponse(BaseModel):
    status: str
    collected_count: int
    dropped_stale_count: int
    generated_ideas_count: int
    scored_count: int
    final_pick_draft_id: int | None
    rule_version: int
    budget_exceeded: bool = False

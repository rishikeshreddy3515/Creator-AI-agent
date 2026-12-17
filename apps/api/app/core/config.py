from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_jev_rules_path() -> str:
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "docs" / "jev_rules.yaml"
        if candidate.exists():
            return str(candidate)
    bundled = here.parent / "jev_rules.yaml"
    if bundled.exists():
        return str(bundled)
    return "/app/docs/jev_rules.yaml"


def _normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "Creator Trend Agent API"
    app_url: str = "http://localhost:5173"
    api_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Security
    jwt_secret: str = "dev-only-secret-change-in-production-64-chars-minimum-1234567890"
    jwt_algorithm: str = "HS256"
    jwt_access_expire_minutes: int = 60
    jwt_refresh_expire_days: int = 14
    auth_rate_limit_per_min: int = 60

    # Database & Redis
    database_url: str = "sqlite+pysqlite:///./data/creator_agent.db"
    redis_url: str = "redis://localhost:6379/0"

    # Freshness, retention & Jev schedule
    freshness_max_age_days: int = 6
    raw_retention_days: int = 14
    draft_interval_hours: int = 2
    min_score_display: float = 0.0

    # Token budget controls
    daily_token_budget_per_creator: int = 25000
    global_daily_token_budget: int = 250000

    # Jev rules & providers
    jev_rules_path: str = Field(default_factory=_default_jev_rules_path)
    jev_provider: str = "local"  # local | typesafe | openrouter | cloudflare
    jev_api_key: str = ""
    jev_model: str = "typesafe/jev-1.14"
    cloudflare_account_id: str = ""

    # LLM (generation only)
    llm_provider: str = "local"  # local | openai_compatible
    llm_api_base: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"

    # Official platform collectors
    enable_youtube_collector: bool = True
    youtube_api_key: str = ""
    youtube_daily_quota: int = 10000

    enable_tiktok_collector: bool = True
    tiktok_client_key: str = ""
    tiktok_client_secret: str = ""
    tiktok_daily_quota: int = 1000

    enable_x_collector: bool = True
    x_bearer_token: str = ""
    x_daily_quota: int = 1500

    # Notifier
    notifier_provider: str = "log"  # log | smtp
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_from: str = "alerts@creator-agent.local"

    # Seed demo account automatically in non-strict setups
    seed_demo_on_startup: bool = True

    # Scheduled Vercel Cron / internal trigger secret
    cron_secret: str = ""

    def model_post_init(self, __context: Any) -> None:
        if self.database_url == "sqlite+pysqlite:///./data/creator_agent.db":
            fallback_db = (
                os.getenv("POSTGRES_URL")
                or os.getenv("POSTGRES_PRISMA_URL")
                or os.getenv("SUPABASE_DB_URL")
            )
            if fallback_db:
                self.database_url = fallback_db
        self.database_url = _normalize_database_url(self.database_url)
        if os.getenv("VERCEL") and not os.getenv("REDIS_URL") and self.redis_url == "redis://localhost:6379/0":
            self.redis_url = ""

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

from __future__ import annotations

import logging
import sys
import structlog
from prometheus_client import Counter, Gauge, Histogram

REQUEST_COUNT = Counter(
    "creator_agent_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "creator_agent_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "path"],
)
PIPELINE_RUNS = Counter(
    "creator_agent_pipeline_runs_total",
    "Pipeline executions by stage and status",
    ["stage", "status"],
)
TOKEN_USAGE_TOTAL = Counter(
    "creator_agent_tokens_total",
    "Tokens consumed by model and job",
    ["model", "job_name"],
)
ACTIVE_TRENDS_GAUGE = Gauge(
    "creator_agent_fresh_trends_count",
    "Count of scraped viral items within 6-day freshness window",
)


def configure_logging() -> None:
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO,
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str):
    return structlog.get_logger(name)

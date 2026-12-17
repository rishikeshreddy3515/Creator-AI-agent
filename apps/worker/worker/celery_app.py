from __future__ import annotations

import os
from celery import Celery
from celery.schedules import crontab

redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
draft_interval_hours = max(1, int(os.getenv("DRAFT_INTERVAL_HOURS", "2")))

celery_app = Celery(
    "creator_agent_worker",
    broker=redis_url,
    backend=redis_url,
    include=["worker.tasks"],
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_routes={
        "worker.tasks.collect_all_platforms": {"queue": "collectors"},
        "worker.tasks.run_hourly_creator_pipelines": {"queue": "llm"},
        "worker.tasks.run_jev_final_picks": {"queue": "llm"},
        "worker.tasks.run_nightly_feedback_weights": {"queue": "llm"},
        "worker.tasks.process_deal_reminders_task": {"queue": "notifications"},
        "worker.tasks.purge_expired_raw_items": {"queue": "collectors"},
    },
    beat_schedule={
        "collect-viral-trends-every-30m": {
            "task": "worker.tasks.collect_all_platforms",
            "schedule": crontab(minute="*/30"),
        },
        "creator-pipeline-hourly": {
            "task": "worker.tasks.run_hourly_creator_pipelines",
            "schedule": crontab(minute=5),
        },
        "jev-final-pick-interval": {
            "task": "worker.tasks.run_jev_final_picks",
            "schedule": crontab(minute=15, hour=f"*/{draft_interval_hours}"),
        },
        "deal-reminders-every-15m": {
            "task": "worker.tasks.process_deal_reminders_task",
            "schedule": crontab(minute="*/15"),
        },
        "nightly-feedback-tuning": {
            "task": "worker.tasks.run_nightly_feedback_weights",
            "schedule": crontab(minute=30, hour=1),
        },
        "nightly-purge-raw-items-14d": {
            "task": "worker.tasks.purge_expired_raw_items",
            "schedule": crontab(minute=45, hour=2),
        },
    },
)

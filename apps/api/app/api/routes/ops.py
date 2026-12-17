from __future__ import annotations

import hmac
import os
from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_creator
from app.core.config import get_settings
from app.core.time import utcnow
from app.db.models import Creator, JobLog
from app.db.session import get_db
from app.services.collectors import collect_fresh_trends, purge_old_raw_items
from app.services.deals_service import process_due_reminders
from app.services.jev_engine import recompute_feedback_weights, run_creator_pipeline

router = APIRouter(tags=["ops"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    if os.getenv("VERCEL") and get_settings().database_url.startswith("sqlite"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DATABASE_URL is not configured in Vercel Project Environment Variables.",
        )
    db.execute(text("SELECT 1"))
    return {"status": "ok", "ts": utcnow().isoformat()}


@router.get("/metrics")
def prometheus_metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.get("/api/v1/admin/jobs")
def list_recent_jobs(
    _creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    rows = db.query(JobLog).order_by(JobLog.started_at.desc()).limit(30).all()
    return [
        {
            "id": r.id,
            "job_name": r.job_name,
            "started_at": r.started_at,
            "finished_at": r.finished_at,
            "status": r.status,
            "stats": r.stats,
        }
        for r in rows
    ]


@router.api_route("/api/v1/internal/cron-tick", methods=["GET", "POST"])
def run_scheduled_cron_tick(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    secret = get_settings().cron_secret
    expected = f"Bearer {secret}" if secret else ""
    if not secret or not authorization or not hmac.compare_digest(authorization, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid cron authorization")

    collect_stats = collect_fresh_trends(db)
    creators = (
        db.query(Creator)
        .filter(Creator.agent_status == "running", Creator.onboarded_at.isnot(None))
        .all()
    )
    processed = 0
    for creator in creators:
        run_creator_pipeline(db, creator, force_collect=False)
        recompute_feedback_weights(db, creator)
        processed += 1
    reminder_stats = process_due_reminders(db)
    deleted_raw = purge_old_raw_items(db)
    return {
        "status": "ok",
        "collected": collect_stats,
        "creators_processed": processed,
        "reminders": reminder_stats,
        "deleted_raw_items": deleted_raw,
    }

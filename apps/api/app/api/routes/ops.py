from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_creator
from app.core.time import utcnow
from app.db.models import Creator, JobLog
from app.db.session import get_db

router = APIRouter(tags=["ops"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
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

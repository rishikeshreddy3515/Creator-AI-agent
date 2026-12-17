from __future__ import annotations

import sys
from pathlib import Path

# Ensure apps/api is importable when running celery directly from repo root or container
API_ROOT = Path(__file__).resolve().parents[2] / "api"
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.db.models import Creator  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services.collectors import collect_fresh_trends, purge_old_raw_items  # noqa: E402
from app.services.deals_service import process_due_reminders  # noqa: E402
from app.services.jev_engine import recompute_feedback_weights, run_creator_pipeline  # noqa: E402
from worker.celery_app import celery_app  # noqa: E402


@celery_app.task(name="worker.tasks.collect_all_platforms")
def collect_all_platforms() -> dict[str, int]:
    with SessionLocal() as db:
        return collect_fresh_trends(db)


@celery_app.task(name="worker.tasks.run_hourly_creator_pipelines")
def run_hourly_creator_pipelines() -> dict[str, int]:
    with SessionLocal() as db:
        creators = (
            db.query(Creator)
            .filter(Creator.agent_status == "running", Creator.onboarded_at.isnot(None))
            .all()
        )
        processed = 0
        for creator in creators:
            run_creator_pipeline(db, creator, force_collect=False)
            processed += 1
        return {"creators_processed": processed}


@celery_app.task(name="worker.tasks.run_jev_final_picks")
def run_jev_final_picks() -> dict[str, int]:
    return run_hourly_creator_pipelines()


@celery_app.task(name="worker.tasks.run_nightly_feedback_weights")
def run_nightly_feedback_weights() -> dict[str, int]:
    with SessionLocal() as db:
        creators = db.query(Creator).all()
        for c in creators:
            recompute_feedback_weights(db, c)
        return {"creators_updated": len(creators)}


@celery_app.task(name="worker.tasks.process_deal_reminders_task")
def process_deal_reminders_task() -> dict[str, int]:
    with SessionLocal() as db:
        return process_due_reminders(db)


@celery_app.task(name="worker.tasks.purge_expired_raw_items")
def purge_expired_raw_items() -> dict[str, int]:
    with SessionLocal() as db:
        deleted = purge_old_raw_items(db)
        return {"deleted_raw_items": deleted}

from __future__ import annotations

import csv
import io
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_creator
from app.core.time import utcnow
from app.db.models import Creator, Deal, Notification
from app.db.session import get_db
from app.schemas.reports import NotificationOut, RevenueInsightsOut, RevenueReportOut
from app.services.deals_service import build_revenue_insights, build_revenue_report

router = APIRouter(tags=["reports-and-notifications"])


@router.get("/reports/revenue", response_model=RevenueReportOut)
def get_revenue_report(
    period: Literal["month", "quarter", "year"] = Query(default="month"),
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    return RevenueReportOut(**build_revenue_report(db, creator, period=period))


@router.get("/reports/insights", response_model=RevenueInsightsOut)
def get_revenue_insights(
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    return RevenueInsightsOut(**build_revenue_insights(db, creator))


@router.get("/reports/export.csv")
def export_deals_csv(
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    deals = (
        db.query(Deal)
        .filter(Deal.creator_id == creator.id)
        .order_by(Deal.invoice_date.desc())
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Deal ID",
            "Title",
            "Brand",
            "Category",
            "Agency",
            "Price",
            "GST %",
            "GST Amount",
            "Total Amount",
            "Currency",
            "Terms (Days)",
            "Invoice Date",
            "Due Date",
            "Status",
        ]
    )
    for d in deals:
        writer.writerow(
            [
                d.id,
                d.title,
                d.brand.name if d.brand else "",
                d.brand.category if d.brand else "",
                d.agency_name,
                float(d.price_amount),
                d.gst_percent,
                float(d.gst_amount),
                float(d.total_amount),
                d.currency,
                d.payment_terms_days,
                d.invoice_date.isoformat(),
                d.due_date.isoformat(),
                d.status,
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=brand_deals_revenue.csv"},
    )


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    unread_only: bool = Query(default=False),
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    q = db.query(Notification).filter(Notification.creator_id == creator.id)
    if unread_only:
        q = q.filter(Notification.read_at.is_(None))
    rows = q.order_by(Notification.created_at.desc()).limit(60).all()
    return [
        NotificationOut(
            id=n.id,
            kind=n.kind,
            title=n.title,
            body=n.body,
            link=n.link,
            read_at=n.read_at,
            created_at=n.created_at,
        )
        for n in rows
    ]


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    note = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.creator_id == creator.id)
        .first()
    )
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    note.read_at = note.read_at or utcnow()
    db.commit()
    db.refresh(note)
    return NotificationOut(
        id=note.id,
        kind=note.kind,
        title=note.title,
        body=note.body,
        link=note.link,
        read_at=note.read_at,
        created_at=note.created_at,
    )


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    now = utcnow()
    updated = (
        db.query(Notification)
        .filter(Notification.creator_id == creator.id, Notification.read_at.is_(None))
        .update({Notification.read_at: now})
    )
    db.commit()
    return {"marked_read": updated}

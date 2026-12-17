from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.time import ensure_utc, utcnow
from app.db.models import Brand, Creator, Deal, DealReminder, Payment
from app.services.notifier import create_in_app_notification, get_notifier


def compute_deal_amounts(price_amount: float, gst_percent: float) -> tuple[float, float, float]:
    price = round(float(price_amount), 2)
    gst_pct = round(float(gst_percent), 2)
    gst_amt = round(price * (gst_pct / 100.0), 2)
    total_amt = round(price + gst_amt, 2)
    return price, gst_amt, total_amt


def compute_due_date(invoice_date: date, payment_terms_days: int, explicit_due_date: date | None = None) -> date:
    if explicit_due_date is not None:
        return explicit_due_date
    return invoice_date + timedelta(days=int(payment_terms_days))


def schedule_default_reminders(db: Session, deal: Deal, replace_unsent: bool = False) -> list[DealReminder]:
    if replace_unsent:
        (
            db.query(DealReminder)
            .filter(DealReminder.deal_id == deal.id, DealReminder.sent_at.is_(None))
            .delete()
        )

    if deal.status in {"paid", "cancelled"}:
        return []

    def _at_morning(d: date) -> datetime:
        return datetime.combine(d, time(9, 0), tzinfo=timezone.utc)

    offsets = [
        ("due_7d", -7),
        ("due_1d", -1),
        ("due_today", 0),
        ("overdue_3d", 3),
    ]
    created: list[DealReminder] = []
    for kind, offset in offsets:
        target_dt = _at_morning(deal.due_date + timedelta(days=offset))
        for audience in ("creator", "brand"):
            rem = DealReminder(
                deal_id=deal.id,
                audience=audience,
                kind=kind,
                remind_at=target_dt,
                channel="email",
            )
            db.add(rem)
            created.append(rem)
    return created


def process_due_reminders(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Marks overdue deals and dispatches due reminders for creator + brand."""
    ref_now = ensure_utc(now) or utcnow()
    today = ref_now.date()
    notifier = get_notifier()

    # 1. Mark overdue deals
    marked_overdue = 0
    active_deals = (
        db.query(Deal)
        .filter(Deal.status.in_(["active", "invoiced"]))
        .all()
    )
    for deal in active_deals:
        paid_sum = sum(float(p.amount) for p in deal.payments)
        if paid_sum >= float(deal.total_amount):
            deal.status = "paid"
            continue
        if deal.due_date < today:
            deal.status = "overdue"
            marked_overdue += 1
            create_in_app_notification(
                db,
                creator_id=deal.creator_id,
                kind="payment_overdue",
                title=f"Payment overdue: {deal.title}",
                body=f"{deal.brand.name if deal.brand else 'Brand'} invoice of {deal.currency} {float(deal.total_amount):,.2f} was due {deal.due_date.isoformat()}.",
                link=f"/deals/{deal.id}",
            )

    # 2. Fire due reminders
    due_reminders = (
        db.query(DealReminder)
        .filter(DealReminder.sent_at.is_(None), DealReminder.remind_at <= ref_now)
        .all()
    )
    sent_count = 0
    followups_scheduled = 0

    for rem in due_reminders:
        deal = rem.deal
        if not deal or deal.status in {"paid", "cancelled"}:
            rem.sent_at = ref_now
            continue

        paid_sum = sum(float(p.amount) for p in deal.payments)
        balance = max(0.0, float(deal.total_amount) - paid_sum)
        if balance <= 0:
            deal.status = "paid"
            rem.sent_at = ref_now
            continue

        brand = deal.brand
        creator = deal.creator
        if rem.audience == "creator":
            if not creator or creator.email_alerts_enabled:
                to_email = creator.user.email if creator and creator.user else "creator@local"
                subject = f"[{rem.kind.replace('_', ' ').title()}] {deal.title} — {deal.currency} {balance:,.2f}"
                body = (
                    f"Reminder for your brand deal '{deal.title}' with {brand.name if brand else 'brand'}.\n"
                    f"Total: {deal.currency} {float(deal.total_amount):,.2f} (Balance: {deal.currency} {balance:,.2f})\n"
                    f"Due date: {deal.due_date.isoformat()} | Status: {deal.status}."
                )
                notifier.send_email(to_email, subject, body)
            if rem.kind in {"due_7d", "due_1d", "due_today"}:
                create_in_app_notification(
                    db,
                    creator_id=deal.creator_id,
                    kind="payment_due_soon",
                    title=f"Payment due reminder ({deal.due_date.isoformat()}): {deal.title}",
                    body=f"Balance {deal.currency} {balance:,.2f} from {brand.name if brand else 'brand'}.",
                    link=f"/deals/{deal.id}",
                )
        else:
            to_email = brand.contact_email if brand and brand.contact_email else "billing@brand.example"
            subject = f"Payment Reminder: Invoice for {deal.title} (Due {deal.due_date.isoformat()})"
            body = (
                f"Hello {brand.contact_name or 'Team'},\n\n"
                f"This is a polite reminder regarding invoice '{deal.title}' "
                f"for {deal.currency} {balance:,.2f} (including GST), due on {deal.due_date.isoformat()}.\n\n"
                f"Thank you,\n{creator.display_name if creator else 'Creator'}"
            )
            notifier.send_email(to_email, subject, body)

        rem.sent_at = ref_now
        sent_count += 1

        # If overdue, schedule next reminder 3 days out automatically
        if deal.due_date < today and rem.kind.startswith("overdue"):
            next_dt = ref_now + timedelta(days=3)
            nxt = DealReminder(
                deal_id=deal.id,
                audience=rem.audience,
                kind="overdue_3d",
                remind_at=next_dt,
                channel=rem.channel,
            )
            db.add(nxt)
            followups_scheduled += 1

    db.commit()
    return {
        "marked_overdue": marked_overdue,
        "sent_reminders": sent_count,
        "followups_scheduled": followups_scheduled,
    }


def build_revenue_report(db: Session, creator: Creator, period: str = "month") -> dict[str, Any]:
    deals = (
        db.query(Deal)
        .filter(Deal.creator_id == creator.id, Deal.status != "cancelled")
        .order_by(Deal.invoice_date.asc())
        .all()
    )
    currency = deals[0].currency if deals else "INR"
    buckets_map: dict[str, dict[str, Any]] = {}

    total_rev = 0.0
    collected_rev = 0.0
    outstanding_rev = 0.0

    for deal in deals:
        dt = deal.invoice_date
        if period == "quarter":
            q = ((dt.month - 1) // 3) + 1
            key = f"{dt.year}-Q{q}"
            label = f"Q{q} {dt.year}"
        elif period == "year":
            key = f"{dt.year}"
            label = f"{dt.year}"
        else:
            key = dt.strftime("%Y-%m")
            label = dt.strftime("%b %Y")

        b = buckets_map.setdefault(
            key,
            {
                "label": label,
                "period_key": key,
                "revenue_total": 0.0,
                "subtotal_price": 0.0,
                "gst_total": 0.0,
                "deal_count": 0,
                "paid_count": 0,
            },
        )
        total_amt = float(deal.total_amount)
        price_amt = float(deal.price_amount)
        gst_amt = float(deal.gst_amount)
        paid_amt = sum(float(p.amount) for p in deal.payments)

        b["revenue_total"] = round(b["revenue_total"] + total_amt, 2)
        b["subtotal_price"] = round(b["subtotal_price"] + price_amt, 2)
        b["gst_total"] = round(b["gst_total"] + gst_amt, 2)
        b["deal_count"] += 1
        if deal.status == "paid" or paid_amt >= total_amt:
            b["paid_count"] += 1

        total_rev += total_amt
        collected_rev += min(total_amt, paid_amt)
        if deal.status != "paid":
            outstanding_rev += max(0.0, total_amt - paid_amt)

    buckets = [buckets_map[k] for k in sorted(buckets_map.keys())]
    return {
        "period": period,
        "currency": currency,
        "buckets": buckets,
        "total_revenue": round(total_rev, 2),
        "collected_revenue": round(collected_rev, 2),
        "outstanding_revenue": round(outstanding_rev, 2),
    }


def build_revenue_insights(db: Session, creator: Creator) -> dict[str, Any]:
    deals = (
        db.query(Deal)
        .filter(Deal.creator_id == creator.id, Deal.status != "cancelled")
        .all()
    )
    if not deals:
        return {
            "best_month": None,
            "best_quarter": None,
            "lowest_month": None,
            "top_drivers": [],
            "dips_and_planning": ["Add brand deals to uncover seasonal peaks, dips, and top-performing categories."],
            "outlook_summary": "No deal revenue recorded yet.",
        }

    monthly_rep = build_revenue_report(db, creator, period="month")["buckets"]
    quarterly_rep = build_revenue_report(db, creator, period="quarter")["buckets"]

    best_month = max(monthly_rep, key=lambda b: b["revenue_total"]) if monthly_rep else None
    lowest_month = min(monthly_rep, key=lambda b: b["revenue_total"]) if monthly_rep else None
    best_quarter = max(quarterly_rep, key=lambda b: b["revenue_total"]) if quarterly_rep else None

    # Driver analysis by brand + category in best quarter
    by_brand: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"brand": "", "category": "", "revenue": 0.0, "deals": 0, "avg_deal_size": 0.0}
    )
    for d in deals:
        bname = d.brand.name if d.brand else "Unknown"
        cat = d.brand.category if d.brand else "General"
        entry = by_brand[bname]
        entry["brand"] = bname
        entry["category"] = cat
        entry["revenue"] = round(entry["revenue"] + float(d.total_amount), 2)
        entry["deals"] += 1

    top_drivers = sorted(by_brand.values(), key=lambda x: x["revenue"], reverse=True)
    for item in top_drivers:
        item["avg_deal_size"] = round(item["revenue"] / max(1, item["deals"]), 2)

    dips_notes: list[str] = []
    if best_month and lowest_month and best_month["period_key"] != lowest_month["period_key"]:
        ratio = best_month["revenue_total"] / max(1.0, lowest_month["revenue_total"])
        dips_notes.append(
            f"Peak month {best_month['label']} ({best_month['revenue_total']:,.0f}) outperformed "
            f"{lowest_month['label']} ({lowest_month['revenue_total']:,.0f}) by {ratio:.1f}x."
        )
        dips_notes.append(
            f"Plan retainer pitches or digital product drops 45 days ahead of {lowest_month['label'].split()[0]} to smooth seasonal dips."
        )
    if best_quarter and top_drivers:
        lead = top_drivers[0]
        dips_notes.append(
            f"{best_quarter['label']} was driven primarily by {lead['brand']} ({lead['category']}) "
            f"contributing {lead['revenue']:,.0f} across {lead['deals']} deal(s)."
        )

    currency = deals[0].currency
    total_all = sum(float(d.total_amount) for d in deals)
    avg_monthly = total_all / max(1, len(monthly_rep))
    outlook = (
        f"Projected baseline next year at current cadence: ~{currency} {avg_monthly * 12:,.0f}/year "
        f"(avg {currency} {avg_monthly:,.0f}/month across {len(deals)} deals)."
    )

    return {
        "best_month": best_month,
        "best_quarter": best_quarter,
        "lowest_month": lowest_month,
        "top_drivers": top_drivers[:5],
        "dips_and_planning": dips_notes,
        "outlook_summary": outlook,
    }

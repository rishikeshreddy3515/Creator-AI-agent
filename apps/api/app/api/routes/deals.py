from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_creator
from app.core.time import utcnow
from app.db.models import Brand, Creator, Deal, DealReminder, Payment
from app.db.session import get_db
from app.schemas.deals import (
    BrandCreate,
    BrandOut,
    BrandUpdate,
    DealCreate,
    DealDetailOut,
    DealOut,
    DealReminderOut,
    DealRemindersUpdateRequest,
    DealUpdate,
    PaymentCreate,
    PaymentOut,
)
from app.services.deals_service import (
    compute_deal_amounts,
    compute_due_date,
    process_due_reminders,
    schedule_default_reminders,
)

router = APIRouter(tags=["deals-and-brands"])


def _serialize_brand(b: Brand) -> BrandOut:
    active_deals = [d for d in b.deals if d.status != "cancelled"]
    total_rev = round(sum(float(d.total_amount) for d in active_deals), 2)
    return BrandOut(
        id=b.id,
        name=b.name,
        contact_name=b.contact_name,
        contact_email=b.contact_email,
        agency_name=b.agency_name,
        agency_number=b.agency_number,
        category=b.category,
        total_deals=len(active_deals),
        total_revenue=total_rev,
        created_at=b.created_at,
    )


def _serialize_deal(d: Deal) -> DealOut:
    today = utcnow().date()
    paid_amt = round(sum(float(p.amount) for p in d.payments), 2)
    days_until = (d.due_date - today).days
    return DealOut(
        id=d.id,
        brand_id=d.brand_id,
        brand_name=d.brand.name if d.brand else "",
        brand_category=d.brand.category if d.brand else "General",
        title=d.title,
        agency_name=d.agency_name,
        agency_number=d.agency_number,
        price_amount=round(float(d.price_amount), 2),
        currency=d.currency,
        gst_percent=d.gst_percent,
        gst_amount=round(float(d.gst_amount), 2),
        total_amount=round(float(d.total_amount), 2),
        paid_amount=paid_amt,
        payment_terms_days=d.payment_terms_days,
        invoice_date=d.invoice_date,
        due_date=d.due_date,
        days_until_due=days_until,
        status=d.status,
        notes=d.notes,
        created_at=d.created_at,
    )


@router.get("/brands", response_model=list[BrandOut])
def list_brands(creator: Creator = Depends(get_current_creator), db: Session = Depends(get_db)):
    rows = db.query(Brand).filter(Brand.creator_id == creator.id).order_by(Brand.name.asc()).all()
    return [_serialize_brand(b) for b in rows]


@router.post("/brands", response_model=BrandOut, status_code=status.HTTP_201_CREATED)
def create_brand(
    payload: BrandCreate,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    brand = Brand(
        creator_id=creator.id,
        name=payload.name.strip(),
        contact_name=payload.contact_name.strip(),
        contact_email=payload.contact_email.strip(),
        agency_name=payload.agency_name.strip(),
        agency_number=payload.agency_number.strip(),
        category=payload.category.strip() or "General",
    )
    db.add(brand)
    db.commit()
    db.refresh(brand)
    return _serialize_brand(brand)


@router.put("/brands/{brand_id}", response_model=BrandOut)
def update_brand(
    brand_id: int,
    payload: BrandUpdate,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    brand = db.query(Brand).filter(Brand.id == brand_id, Brand.creator_id == creator.id).first()
    if not brand:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Brand not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(brand, k, v)
    db.commit()
    db.refresh(brand)
    return _serialize_brand(brand)


@router.get("/deals", response_model=list[DealOut])
def list_deals(
    status_filter: str | None = Query(default=None, alias="status"),
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    q = db.query(Deal).filter(Deal.creator_id == creator.id)
    if status_filter:
        q = q.filter(Deal.status == status_filter)
    rows = q.order_by(Deal.due_date.asc(), Deal.created_at.desc()).all()
    return [_serialize_deal(d) for d in rows]


@router.get("/deals/upcoming-due", response_model=list[DealOut])
def list_upcoming_due_deals(
    within_days: int = Query(default=14, ge=1, le=90),
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Deal)
        .filter(
            Deal.creator_id == creator.id,
            Deal.status.in_(["active", "invoiced", "overdue"]),
        )
        .order_by(Deal.due_date.asc())
        .all()
    )
    serialized = [_serialize_deal(d) for d in rows]
    return [d for d in serialized if d.days_until_due <= within_days]


@router.post("/deals", response_model=DealDetailOut, status_code=status.HTTP_201_CREATED)
def create_deal(
    payload: DealCreate,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    brand: Brand | None = None
    if payload.brand_id is not None:
        brand = db.query(Brand).filter(Brand.id == payload.brand_id, Brand.creator_id == creator.id).first()
        if not brand:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected brand not found")
    elif payload.new_brand is not None:
        brand = Brand(
            creator_id=creator.id,
            name=payload.new_brand.name.strip(),
            contact_name=payload.new_brand.contact_name.strip(),
            contact_email=payload.new_brand.contact_email.strip(),
            agency_name=(payload.new_brand.agency_name or payload.agency_name).strip(),
            agency_number=(payload.new_brand.agency_number or payload.agency_number).strip(),
            category=payload.new_brand.category.strip() or "General",
        )
        db.add(brand)
        db.flush()
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide brand_id or new_brand")

    p_amt, g_amt, t_amt = compute_deal_amounts(payload.price_amount, payload.gst_percent)
    due = compute_due_date(payload.invoice_date, payload.payment_terms_days, payload.due_date)
    status_val = payload.status
    if status_val in {"active", "invoiced"} and due < utcnow().date():
        status_val = "overdue"

    deal = Deal(
        creator_id=creator.id,
        brand_id=brand.id,
        title=payload.title.strip(),
        agency_name=(payload.agency_name or brand.agency_name).strip(),
        agency_number=(payload.agency_number or brand.agency_number).strip(),
        price_amount=p_amt,
        currency=payload.currency.upper(),
        gst_percent=round(payload.gst_percent, 2),
        gst_amount=g_amt,
        total_amount=t_amt,
        payment_terms_days=payload.payment_terms_days,
        invoice_date=payload.invoice_date,
        due_date=due,
        status=status_val,
        notes=payload.notes.strip(),
    )
    db.add(deal)
    db.flush()

    schedule_default_reminders(db, deal)
    db.commit()
    db.refresh(deal)
    return get_deal_detail(deal.id, creator=creator, db=db)


@router.get("/deals/{deal_id}", response_model=DealDetailOut)
def get_deal_detail(
    deal_id: int,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    deal = db.query(Deal).filter(Deal.id == deal_id, Deal.creator_id == creator.id).first()
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    base = _serialize_deal(deal)
    reminders = (
        db.query(DealReminder)
        .filter(DealReminder.deal_id == deal.id)
        .order_by(DealReminder.remind_at.asc())
        .all()
    )
    payments = (
        db.query(Payment)
        .filter(Payment.deal_id == deal.id)
        .order_by(Payment.received_at.desc())
        .all()
    )
    return DealDetailOut(
        **base.model_dump(),
        brand=_serialize_brand(deal.brand),
        reminders=[
            DealReminderOut(
                id=r.id,
                deal_id=r.deal_id,
                audience=r.audience,
                kind=r.kind,
                remind_at=r.remind_at,
                sent_at=r.sent_at,
                channel=r.channel,
            )
            for r in reminders
        ],
        payments=[
            PaymentOut(
                id=p.id,
                deal_id=p.deal_id,
                amount=round(float(p.amount), 2),
                received_at=p.received_at,
                method=p.method,
                notes=p.notes,
            )
            for p in payments
        ],
    )


@router.put("/deals/{deal_id}", response_model=DealDetailOut)
def update_deal(
    deal_id: int,
    payload: DealUpdate,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    deal = db.query(Deal).filter(Deal.id == deal_id, Deal.creator_id == creator.id).first()
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")

    data = payload.model_dump(exclude_unset=True)
    recompute_dates = False
    for k, v in data.items():
        if k in {"invoice_date", "payment_terms_days", "due_date"}:
            recompute_dates = True
        setattr(deal, k, v)

    p_amt, g_amt, t_amt = compute_deal_amounts(float(deal.price_amount), float(deal.gst_percent))
    deal.price_amount = p_amt
    deal.gst_amount = g_amt
    deal.total_amount = t_amt

    if recompute_dates and "due_date" not in data:
        deal.due_date = compute_due_date(deal.invoice_date, deal.payment_terms_days, None)

    if recompute_dates:
        schedule_default_reminders(db, deal, replace_unsent=True)

    db.commit()
    return get_deal_detail(deal.id, creator=creator, db=db)


@router.delete("/deals/{deal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_deal(
    deal_id: int,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    deal = db.query(Deal).filter(Deal.id == deal_id, Deal.creator_id == creator.id).first()
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    db.delete(deal)
    db.commit()
    return None


@router.post("/deals/{deal_id}/payments", response_model=DealDetailOut, status_code=status.HTTP_201_CREATED)
def add_deal_payment(
    deal_id: int,
    payload: PaymentCreate,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    deal = db.query(Deal).filter(Deal.id == deal_id, Deal.creator_id == creator.id).first()
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")

    pay = Payment(
        deal_id=deal.id,
        amount=round(payload.amount, 2),
        received_at=payload.received_at,
        method=payload.method,
        notes=payload.notes,
    )
    db.add(pay)
    db.flush()

    total_paid = sum(float(p.amount) for p in deal.payments)
    if total_paid >= float(deal.total_amount):
        deal.status = "paid"
        now = utcnow()
        (
            db.query(DealReminder)
            .filter(DealReminder.deal_id == deal.id, DealReminder.sent_at.is_(None))
            .update({DealReminder.sent_at: now})
        )

    db.commit()
    return get_deal_detail(deal.id, creator=creator, db=db)


@router.get("/deals/{deal_id}/reminders", response_model=list[DealReminderOut])
def get_deal_reminders(
    deal_id: int,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    deal = db.query(Deal).filter(Deal.id == deal_id, Deal.creator_id == creator.id).first()
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    rows = db.query(DealReminder).filter(DealReminder.deal_id == deal.id).order_by(DealReminder.remind_at.asc()).all()
    return [
        DealReminderOut(
            id=r.id,
            deal_id=r.deal_id,
            audience=r.audience,
            kind=r.kind,
            remind_at=r.remind_at,
            sent_at=r.sent_at,
            channel=r.channel,
        )
        for r in rows
    ]


@router.put("/deals/{deal_id}/reminders", response_model=list[DealReminderOut])
def replace_deal_reminders(
    deal_id: int,
    payload: DealRemindersUpdateRequest,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    deal = db.query(Deal).filter(Deal.id == deal_id, Deal.creator_id == creator.id).first()
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")

    db.query(DealReminder).filter(DealReminder.deal_id == deal.id, DealReminder.sent_at.is_(None)).delete()
    for item in payload.reminders:
        db.add(
            DealReminder(
                deal_id=deal.id,
                audience=item.audience,
                kind=item.kind,
                remind_at=item.remind_at,
                channel=item.channel,
            )
        )
    db.commit()
    return get_deal_reminders(deal.id, creator=creator, db=db)


@router.post("/deals/reminders/process")
def trigger_reminder_sweep(
    _creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    return process_due_reminders(db)

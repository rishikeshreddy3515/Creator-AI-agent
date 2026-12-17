from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, Field


DealStatus = Literal["negotiating", "active", "invoiced", "paid", "overdue", "cancelled"]


class BrandCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    contact_name: str = ""
    contact_email: str = ""
    agency_name: str = ""
    agency_number: str = ""
    category: str = "General"


class BrandUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    contact_name: str | None = None
    contact_email: str | None = None
    agency_name: str | None = None
    agency_number: str | None = None
    category: str | None = None


class BrandOut(BaseModel):
    id: int
    name: str
    contact_name: str
    contact_email: str
    agency_name: str
    agency_number: str
    category: str
    total_deals: int
    total_revenue: float
    created_at: datetime


class DealCreate(BaseModel):
    brand_id: int | None = None
    new_brand: BrandCreate | None = None
    title: str = Field(min_length=1, max_length=200)
    agency_name: str = ""
    agency_number: str = ""
    price_amount: float = Field(gt=0)
    currency: str = "INR"
    gst_percent: float = Field(default=18.0, ge=0.0, le=50.0)
    payment_terms_days: int = Field(default=30, ge=0, le=365)
    invoice_date: date
    due_date: date | None = None
    status: DealStatus = "invoiced"
    notes: str = ""


class DealUpdate(BaseModel):
    brand_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    agency_name: str | None = None
    agency_number: str | None = None
    price_amount: float | None = Field(default=None, gt=0)
    currency: str | None = None
    gst_percent: float | None = Field(default=None, ge=0.0, le=50.0)
    payment_terms_days: int | None = Field(default=None, ge=0, le=365)
    invoice_date: date | None = None
    due_date: date | None = None
    status: DealStatus | None = None
    notes: str | None = None


class DealReminderOut(BaseModel):
    id: int
    deal_id: int
    audience: str
    kind: str
    remind_at: datetime
    sent_at: datetime | None
    channel: str


class DealReminderUpdateItem(BaseModel):
    audience: Literal["creator", "brand"]
    kind: str = "custom"
    remind_at: datetime
    channel: Literal["email", "in_app"] = "email"


class DealRemindersUpdateRequest(BaseModel):
    reminders: list[DealReminderUpdateItem]


class PaymentCreate(BaseModel):
    amount: float = Field(gt=0)
    received_at: date
    method: str = "Bank Transfer"
    notes: str = ""


class PaymentOut(BaseModel):
    id: int
    deal_id: int
    amount: float
    received_at: date
    method: str
    notes: str


class DealOut(BaseModel):
    id: int
    brand_id: int
    brand_name: str
    brand_category: str
    title: str
    agency_name: str
    agency_number: str
    price_amount: float
    currency: str
    gst_percent: float
    gst_amount: float
    total_amount: float
    paid_amount: float
    payment_terms_days: int
    invoice_date: date
    due_date: date
    days_until_due: int
    status: str
    notes: str
    created_at: datetime


class DealDetailOut(DealOut):
    brand: BrandOut
    reminders: list[DealReminderOut]
    payments: list[PaymentOut]

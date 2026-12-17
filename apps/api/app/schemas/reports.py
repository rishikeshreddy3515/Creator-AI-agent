from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel


class RevenueBucket(BaseModel):
    label: str
    period_key: str
    revenue_total: float
    subtotal_price: float
    gst_total: float
    deal_count: int
    paid_count: int


class RevenueReportOut(BaseModel):
    period: str
    currency: str
    buckets: list[RevenueBucket]
    total_revenue: float
    collected_revenue: float
    outstanding_revenue: float


class RevenueInsightsOut(BaseModel):
    best_month: dict[str, Any] | None
    best_quarter: dict[str, Any] | None
    lowest_month: dict[str, Any] | None
    top_drivers: list[dict[str, Any]]
    dips_and_planning: list[str]
    outlook_summary: str


class NotificationOut(BaseModel):
    id: int
    kind: str
    title: str
    body: str
    link: str
    read_at: datetime | None
    created_at: datetime

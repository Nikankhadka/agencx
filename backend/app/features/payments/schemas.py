"""Payments API shapes.

Payment rows carry no card data: only the ledger facts (kind, amount, state,
provider, timestamps). Requests never carry a total the caller computed - a
refund names an optional amount, which the service caps against what was paid.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

PaymentKind = Literal["deposit", "balance", "full", "refund"]
PaymentState = Literal["due", "processing", "paid", "failed", "refunded"]


class PaymentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    order_id: UUID
    order_ref: str
    quote_id: UUID | None
    kind: str
    amount_cents: int
    currency: str
    state: str
    provider: str
    provider_ref: str | None
    paid_at: datetime | None
    created_at: datetime
    updated_at: datetime


class RefundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_cents: int | None = Field(default=None, gt=0)


class PublicPaymentResponse(BaseModel):
    """The pay page's whole view: no tenant id, no order id, no card data."""

    model_config = ConfigDict(extra="forbid")

    business_name: str
    slug: str
    order_ref: str
    kind: str
    amount_cents: int
    currency: str
    state: str
    paid_at: datetime | None

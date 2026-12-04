"""Order API shapes.

Every request model is ``extra="forbid"``: a body that carries a monetary
amount, ``state``, or ``payment_state`` is a 422, because those are written by
the pricing engine and the orders service, never by the caller.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.features.payments.schemas import PaymentResponse

FulfillmentMode = Literal[
    "in_house", "pickup", "delivery", "onsite", "remote", "digital", "shipping"
]
TimeMode = Literal["none", "asap", "slot", "window", "scheduled"]
AcceptanceMode = Literal["auto", "owner", "deposit"]


class OrderLineCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offering_id: UUID
    quantity: int = Field(ge=1, le=999)


class OrderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: UUID | None = None
    customer_ref: str | None = None
    lines: list[OrderLineCreate] = Field(min_length=1)
    fulfillment_mode: FulfillmentMode | None = None
    time_mode: TimeMode | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    timezone: str | None = None
    acceptance: AcceptanceMode = "auto"


class OrderLineResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    offering_id: UUID | None
    name_snapshot: str
    quantity: int
    unit_price_cents: int
    line_total_cents: int
    line_state: str
    modifiers: dict[str, Any]
    notes: str


class OrderSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    ref_code: str
    kind: str
    status: str
    state: str
    customer_ref: str | None
    conversation_id: UUID | None
    lead_id: UUID | None
    quote_id: UUID | None
    fulfillment_mode: str | None
    time_mode: str | None
    promise_at: datetime | None
    starts_at: datetime | None
    ends_at: datetime | None
    timezone: str | None
    acceptance_mode: str
    total_cents: int | None
    payment_state: str
    details: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    accepted_at: datetime | None
    confirmed_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None


class OrderResponse(OrderSummaryResponse):
    model_config = ConfigDict(extra="forbid")

    lines: list[OrderLineResponse]
    payments: list[PaymentResponse] = Field(default_factory=list)

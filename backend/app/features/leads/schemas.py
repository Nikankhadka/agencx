"""Lead API shapes. ``source`` is the channel, never a vertical."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

LeadSource = Literal["chat", "form", "phone", "walk_in", "social", "other"]
LeadIntent = Literal["order", "booking", "quote", "contact"]
LeadStatus = Literal["new", "contacted", "quoted", "won", "lost", "expired"]


class LeadCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: UUID | None = None
    source: LeadSource = "chat"
    intent: LeadIntent
    customer_name: str | None = None
    customer_email: str | None = None
    customer_phone: str | None = None
    offering_id: UUID | None = None
    preferred_start: datetime | None = None
    preferred_end: datetime | None = None
    notes: str = ""


class LeadResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    conversation_id: UUID | None
    source: str
    intent: str
    customer_name: str | None
    customer_email: str | None
    customer_phone: str | None
    offering_id: UUID | None
    preferred_start: datetime | None
    preferred_end: datetime | None
    notes: str
    status: str
    order_id: UUID | None
    created_at: datetime
    updated_at: datetime

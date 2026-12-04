"""Lead persistence: one row for chat, form, phone, walk-in, and social demand."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from app.shared import db

_COLUMNS = """
    id, conversation_id, source, intent, customer_name, customer_email,
    customer_phone, offering_id, preferred_start, preferred_end, notes, status,
    order_id, created_at, updated_at
"""

_SOURCES = frozenset({"chat", "form", "phone", "walk_in", "social", "other"})
_INTENTS = frozenset({"order", "booking", "quote", "contact"})
_STATUSES = frozenset({"new", "contacted", "quoted", "won", "lost", "expired"})


class LeadError(Exception):
    """Base class for domain failures the controller maps to HTTP."""


class LeadValidationError(LeadError):
    """The request cannot be turned into a lead."""


async def create_lead(
    *,
    tenant_id: UUID | str,
    intent: str,
    source: str = "chat",
    conversation_id: UUID | str | None = None,
    customer_name: str | None = None,
    customer_email: str | None = None,
    customer_phone: str | None = None,
    offering_id: UUID | str | None = None,
    preferred_start: datetime | None = None,
    preferred_end: datetime | None = None,
    notes: str = "",
    status: str = "new",
    role: str = "tenant_admin",
) -> dict[str, Any]:
    if source not in _SOURCES:
        raise LeadValidationError(f"unknown lead source {source!r}")
    if intent not in _INTENTS:
        raise LeadValidationError(f"unknown lead intent {intent!r}")
    if status not in _STATUSES:
        raise LeadValidationError(f"unknown lead status {status!r}")
    if preferred_start and preferred_end and preferred_end < preferred_start:
        raise LeadValidationError("preferred_end must not precede preferred_start")

    async with db.tenant_context(tenant_id, role) as conn:
        if offering_id is not None:
            owned = await conn.fetchval(
                "select 1 from offerings where tenant_id = $1 and id = $2",
                tenant_id,
                offering_id,
            )
            if owned is None:
                raise LeadValidationError("offering not found for this tenant")
        row = await conn.fetchrow(
            f"""
            insert into leads (
              tenant_id, conversation_id, source, intent, customer_name,
              customer_email, customer_phone, offering_id, preferred_start,
              preferred_end, notes, status
            ) values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
            returning {_COLUMNS}
            """,
            tenant_id,
            conversation_id,
            source,
            intent,
            customer_name,
            customer_email,
            customer_phone,
            offering_id,
            preferred_start,
            preferred_end,
            notes,
            status,
        )
    assert row is not None
    return dict(row)


async def list_leads(
    *,
    tenant_id: UUID | str,
    status: str | None = None,
    limit: int = 50,
    role: str = "tenant_admin",
) -> list[dict[str, Any]]:
    if status is not None and status not in _STATUSES:
        raise LeadValidationError(f"unknown lead status {status!r}")
    async with db.tenant_context(tenant_id, role) as conn:
        if status is None:
            rows = await conn.fetch(
                f"select {_COLUMNS} from leads where tenant_id = $1 "
                "order by created_at desc limit $2",
                tenant_id,
                limit,
            )
        else:
            rows = await conn.fetch(
                f"select {_COLUMNS} from leads where tenant_id = $1 and status = $2 "
                "order by created_at desc limit $3",
                tenant_id,
                status,
                limit,
            )
    return [dict(row) for row in rows]


async def get_lead(
    *, tenant_id: UUID | str, lead_id: UUID | str, role: str = "tenant_admin"
) -> dict[str, Any] | None:
    async with db.tenant_context(tenant_id, role) as conn:
        row = await conn.fetchrow(
            f"select {_COLUMNS} from leads where tenant_id = $1 and id = $2",
            tenant_id,
            lead_id,
        )
    return dict(row) if row is not None else None

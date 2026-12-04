"""Owner routes for the calendar projection and blocked/extra time.

``GET /api/schedule`` reads orders; ``POST /api/availability/exceptions`` writes
one absolute interval. Availability itself has no HTTP route yet: the chat tools
call the service directly, and the owner's calendar reads the order projection.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict

from app.features.orders import service as orders_service
from app.features.orders.schemas import OrderSummaryResponse
from app.features.scheduling import service
from app.shared import auth

router = APIRouter(tags=["scheduling"])

Owner = Annotated[auth.AuthedTenantAdmin, Depends(auth.require_owner)]

_MAX_SCHEDULE_SPAN = timedelta(days=31)
_DEFAULT_SCHEDULE_SPAN = timedelta(days=7)


class AvailabilityExceptionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pool_id: UUID
    starts_at: datetime
    ends_at: datetime
    kind: Literal["blocked", "extra"]
    note: str = ""


class AvailabilityExceptionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    pool_id: UUID
    starts_at: datetime
    ends_at: datetime
    kind: str
    note: str
    created_at: datetime


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def resolve_schedule_range(
    from_: datetime | None, to: datetime | None, now: datetime
) -> tuple[datetime, datetime]:
    """Default, normalize to UTC, and validate a schedule range.

    Normalizing first turns a mixed aware/naive pair into a comparison rather
    than a ``TypeError``; a bad range is always the same ``422``.
    """
    if from_ is None and to is None:
        from_, to = now, now + _DEFAULT_SCHEDULE_SPAN
    elif from_ is None and to is not None:
        from_ = to - _DEFAULT_SCHEDULE_SPAN
    elif from_ is not None and to is None:
        to = from_ + _DEFAULT_SCHEDULE_SPAN
    assert from_ is not None and to is not None
    from_ = _as_utc(from_)
    to = _as_utc(to)
    if to <= from_:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="to must be after from",
        )
    if to - from_ > _MAX_SCHEDULE_SPAN:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="schedule range cannot exceed 31 days",
        )
    return from_, to


@router.get("/api/schedule", response_model=list[OrderSummaryResponse])
async def get_schedule(
    owner: Owner,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: datetime | None = None,
) -> list[OrderSummaryResponse]:
    from_, to = resolve_schedule_range(from_, to, datetime.now(UTC))

    rows = await orders_service.list_schedule(
        tenant_id=owner.tenant_id,
        from_=from_,
        to=to,
        role=owner.role,
    )
    return [OrderSummaryResponse(**row) for row in rows]


@router.post(
    "/api/availability/exceptions",
    response_model=AvailabilityExceptionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_availability_exception(
    body: AvailabilityExceptionCreate, owner: Owner
) -> AvailabilityExceptionResponse:
    try:
        record = await service.create_exception(
            tenant_id=owner.tenant_id,
            pool_id=body.pool_id,
            starts_at=body.starts_at,
            ends_at=body.ends_at,
            kind=body.kind,
            note=body.note,
        )
    except service.PoolNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="capacity pool not found"
        ) from exc
    except service.AvailabilityValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return AvailabilityExceptionResponse(
        id=record.id,
        pool_id=record.pool_id,
        starts_at=record.starts_at,
        ends_at=record.ends_at,
        kind=record.kind,
        note=record.note,
        created_at=record.created_at,
    )

"""Internal shapes for the capacity kernel.

There is no HTTP surface in slice C. These dataclasses name the rows the service
passes between its steps, so the reserve transaction reads as a sequence rather
than a pile of dictionaries.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class CapacityPool:
    id: UUID
    kind: str
    capacity: int


@dataclass(frozen=True)
class CapacityRequirement:
    pool_id: UUID
    kind: str
    offering_id: UUID
    quantity_per_unit: int
    per_order: int


@dataclass(frozen=True)
class PendingHold:
    pool_id: UUID
    order_line_id: UUID | None
    quantity: int
    starts_at: datetime | None
    ends_at: datetime | None
    idempotency_key: str


@dataclass(frozen=True)
class Hold:
    id: UUID
    pool_id: UUID
    order_line_id: UUID | None
    quantity: int
    state: str
    starts_at: datetime | None
    ends_at: datetime | None
    expires_at: datetime | None
    idempotency_key: str


@dataclass(frozen=True)
class CapacitySnapshot:
    """What ``available`` returns: the pool and its currently free quantity."""

    pool_id: UUID
    kind: str
    capacity: int
    available: int

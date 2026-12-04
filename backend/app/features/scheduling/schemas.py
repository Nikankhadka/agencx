"""Scheduling shapes: derived availability, never a stored slot.

``check_availability`` returns one :class:`AvailabilityResult`; a slot is a
plain value the caller can render or discard. Nothing here is written back to
the database - a hold is the only reservation record (D53).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class SlotCandidate:
    """One bookable interval. ``start``/``end`` are the service duration."""

    start: datetime
    end: datetime
    timezone: str
    resource_id: UUID | None = None


@dataclass(frozen=True)
class AvailabilityResult:
    """What the chat and storefront read: stock state, slots, or a promise."""

    timezone: str
    sold_out: bool
    slots: list[SlotCandidate]
    promise_at: datetime | None = None


@dataclass(frozen=True)
class AvailabilityExceptionRecord:
    """One blocked or extra interval, as created by the owner."""

    id: UUID
    pool_id: UUID
    starts_at: datetime
    ends_at: datetime
    kind: str
    note: str
    created_at: datetime

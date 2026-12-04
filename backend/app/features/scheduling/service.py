"""Ticket 32 slice D: derive availability, never store a slot.

A pool owns weekly :class:`availability_rules` windows and absolute
:class:`availability_exceptions`. This service combines those with live holds
and the offering's duration, buffers, and lead time to produce up to three
bookable candidates. It writes nothing: the hold is the only reservation record,
so deleting or releasing a hold makes its slot reappear immediately (D53).

Timezone handling uses :mod:`zoneinfo`. A local time that does not exist (the
spring-forward gap) is skipped, and an ambiguous local time resolves with
``fold=0`` (the first occurrence), so two runs on the same clock produce the
same slots.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.features.capacity import service as capacity_service
from app.features.onboarding.selling_modes import ORDERING_DEFAULTS
from app.shared import db

from .schemas import AvailabilityExceptionRecord, AvailabilityResult, SlotCandidate

_DEFAULT_SLOT_INCREMENT_MINUTES = int(ORDERING_DEFAULTS["slot_increment_minutes"])
_MAX_HORIZON_DAYS = 366
_MAX_SLOT_CANDIDATES = 3
# ponytail: a full calendar is walked one candidate at a time. Small businesses
# book tens of slots a day; if a large tenant makes this hot, fetch the day's
# holds once and check overlap in memory.
_MAX_CANDIDATE_CHECKS = 5000


class AvailabilityError(Exception):
    """Base domain failure; ``code`` is the stable reason."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class OfferingNotFound(AvailabilityError):
    """No active offering with this id for this tenant."""

    def __init__(self) -> None:
        super().__init__("offering_not_found")


class PoolNotFound(AvailabilityError):
    """No capacity pool with this id for this tenant."""

    def __init__(self) -> None:
        super().__init__("pool_not_found")


class AvailabilityValidationError(AvailabilityError):
    """The request cannot be turned into availability (bad range or kind)."""


def _minutes(value: Any, fallback: int) -> int:
    try:
        return max(int(value), 0)
    except (TypeError, ValueError):
        return fallback


def _lead_time(offering_value: Any, tenant_default: int) -> int:
    """An offering's lead time, falling back when it is unset.

    ``offerings.lead_time_minutes`` is NOT NULL default 0, so ``0`` is the
    storage's "unset" rather than a tenant override. A non-positive offering
    value therefore means the tenant default applies; the default itself may
    legitimately be ``0``.
    """
    try:
        minutes = int(offering_value)
    except (TypeError, ValueError):
        return tenant_default
    return minutes if minutes > 0 else tenant_default


def _tenant_timezone(defaults: dict[str, Any]) -> tuple[str, ZoneInfo]:
    name = str(defaults.get("timezone") or ORDERING_DEFAULTS["timezone"])
    try:
        return name, ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        fallback = str(ORDERING_DEFAULTS["timezone"])
        return fallback, ZoneInfo(fallback)


def _as_aware(value: datetime, tz: ZoneInfo) -> datetime:
    return value.replace(tzinfo=tz) if value.tzinfo is None else value


def _localize(naive: datetime, tz: ZoneInfo, *, fold: int = 0) -> datetime | None:
    """Turn a local wall time into an aware instant, or ``None`` if it does not exist.

    ``fold=0`` is the explicit choice for the repeated hour: the first occurrence
    wins, so a fall-back day produces each local time once.
    """
    aware = naive.replace(tzinfo=tz, fold=fold)
    if aware.astimezone(UTC).astimezone(tz).replace(tzinfo=None) != naive:
        return None
    return aware


def _floor_local(moment: datetime, tz: ZoneInfo, minutes: int) -> datetime:
    """Floor an instant to a wall-clock grid in ``tz`` (DST-safe via epoch seconds)."""
    step = max(minutes, 1) * 60
    seconds = int(moment.timestamp())
    return datetime.fromtimestamp(seconds - seconds % step, tz=UTC).astimezone(tz)


def _merge_windows(windows: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    merged: list[tuple[datetime, datetime]] = []
    for start, end in sorted(windows):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _pool_needs(requirements: list[Any], quantity: int) -> dict[UUID, int]:
    needs: dict[UUID, int] = {}
    for requirement in requirements:
        needs[requirement.pool_id] = (
            needs.get(requirement.pool_id, 0)
            + quantity * requirement.quantity_per_unit
            + requirement.per_order
        )
    return needs


async def _offering(conn: db.AppConnection, tenant_id: UUID | str, offering_id: UUID) -> Any:
    row = await conn.fetchrow(
        """
        select id, name, stock_mode, sold_out, time_mode, duration_minutes,
               buffer_before_minutes, buffer_after_minutes, capacity_per_slot,
               lead_time_minutes
          from offerings
         where tenant_id = $1 and id = $2 and active
        """,
        tenant_id,
        offering_id,
    )
    if row is None:
        raise OfferingNotFound()
    return row


async def _pool_rows(
    conn: db.AppConnection, tenant_id: UUID | str, pool_ids: list[UUID]
) -> dict[UUID, Any]:
    if not pool_ids:
        return {}
    rows = await conn.fetch(
        """
        select id, kind, capacity, bucket_minutes, timezone
          from capacity_pools
         where tenant_id = $1 and id = any($2::uuid[]) and active
        """,
        tenant_id,
        pool_ids,
    )
    return {row["id"]: row for row in rows}


async def _earliest_promise(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    throughput: list[Any],
    pools: dict[UUID, Any],
    tz: ZoneInfo,
    *,
    quantity: int,
    lead_time: int,
    now: datetime,
    to: datetime,
    slot_increment: int,
) -> datetime | None:
    needs = _pool_needs(throughput, quantity)
    buckets = {
        requirement.pool_id: _minutes(pools[requirement.pool_id]["bucket_minutes"], slot_increment)
        for requirement in throughput
    }
    step = max(min(buckets.values(), default=slot_increment), 1)
    candidate = _floor_local(now, tz, step)
    horizon = to if to > now else now + timedelta(days=7)
    for _ in range(_MAX_CANDIDATE_CHECKS):
        if candidate >= horizon:
            return None
        fits = True
        for pool_id, bucket_minutes in buckets.items():
            bucket_start = _floor_local(candidate, tz, bucket_minutes)
            snapshot = await capacity_service.available(
                conn,
                tenant_id,
                pool_id,
                bucket_start,
                bucket_start + timedelta(minutes=bucket_minutes),
            )
            if snapshot.available < needs[pool_id]:
                fits = False
                break
        if fits:
            return candidate + timedelta(minutes=lead_time)
        candidate += timedelta(minutes=step)
    return None


def _rule_windows(
    rules: list[Any],
    extras: list[Any],
    day: date,
    tz: ZoneInfo,
) -> list[tuple[datetime, datetime]]:
    """Allowed local-naive windows for one pool on one day: rules plus extras."""
    day_start = datetime.combine(day, time.min)
    day_end = day_start + timedelta(days=1)
    windows: list[tuple[datetime, datetime]] = []

    for rule in rules:
        if int(rule["weekday"]) != day.weekday():
            continue
        effective_from = rule["effective_from"]
        effective_to = rule["effective_to"]
        if effective_from is not None and day < effective_from:
            continue
        if effective_to is not None and day > effective_to:
            continue
        try:
            rule_tz = ZoneInfo(str(rule["timezone"]))
        except (ZoneInfoNotFoundError, ValueError):
            rule_tz = tz
        start = _localize(datetime.combine(day, rule["starts_at"]), rule_tz)
        end = _localize(datetime.combine(day, rule["ends_at"]), rule_tz)
        if start is None or end is None:
            continue
        local_start = max(start.astimezone(tz).replace(tzinfo=None), day_start)
        local_end = min(end.astimezone(tz).replace(tzinfo=None), day_end)
        if local_start < local_end:
            windows.append((local_start, local_end))

    for exception in extras:
        start = exception["starts_at"].astimezone(tz).replace(tzinfo=None)
        end = exception["ends_at"].astimezone(tz).replace(tzinfo=None)
        local_start = max(start, day_start)
        local_end = min(end, day_end)
        if local_start < local_end:
            windows.append((local_start, local_end))

    return _merge_windows(windows)


def _inside(windows: list[tuple[datetime, datetime]], start: datetime, end: datetime) -> bool:
    return any(window_start <= start and end <= window_end for window_start, window_end in windows)


def _blocked(blocked: list[tuple[datetime, datetime]], start: datetime, end: datetime) -> bool:
    return any(
        blocked_start < end and blocked_end > start for blocked_start, blocked_end in blocked
    )


async def _slot_candidates(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    requirements: list[Any],
    pools: dict[UUID, Any],
    tz: ZoneInfo,
    tz_name: str,
    *,
    duration: int,
    buffer_before: int,
    buffer_after: int,
    quantity: int,
    lead_time: int,
    now: datetime,
    from_: datetime,
    to: datetime,
    slot_increment: int,
) -> list[SlotCandidate]:
    pool_ids = [requirement.pool_id for requirement in requirements]
    rules = await conn.fetch(
        """
        select pool_id, weekday, starts_at, ends_at, timezone, effective_from, effective_to
          from availability_rules
         where tenant_id = $1 and pool_id = any($2::uuid[])
        """,
        tenant_id,
        pool_ids,
    )
    exceptions = await conn.fetch(
        """
        select pool_id, starts_at, ends_at, kind
          from availability_exceptions
         where tenant_id = $1 and pool_id = any($2::uuid[])
           and starts_at < $3 and ends_at > $4
        """,
        tenant_id,
        pool_ids,
        to,
        from_,
    )
    rules_by_pool: dict[UUID, list[Any]] = {pool_id: [] for pool_id in pool_ids}
    extras_by_pool: dict[UUID, list[Any]] = {pool_id: [] for pool_id in pool_ids}
    blocked_by_pool: dict[UUID, list[tuple[datetime, datetime]]] = {
        pool_id: [] for pool_id in pool_ids
    }
    for row in rules:
        rules_by_pool[row["pool_id"]].append(row)
    for row in exceptions:
        if str(row["kind"]) == "extra":
            extras_by_pool[row["pool_id"]].append(row)
        else:
            blocked_by_pool[row["pool_id"]].append((row["starts_at"], row["ends_at"]))

    needs = _pool_needs(requirements, quantity)
    resource_pool_ids = {
        requirement.pool_id
        for requirement in requirements
        if pools[requirement.pool_id]["kind"] == "resource"
    }
    resource_id = next(iter(resource_pool_ids)) if len(resource_pool_ids) == 1 else None
    earliest = now + timedelta(minutes=lead_time)

    first_day = from_.astimezone(tz).date()
    last_day = to.astimezone(tz).date()
    checks = 0
    found: list[SlotCandidate] = []

    day = first_day
    while day <= last_day and len(found) < _MAX_SLOT_CANDIDATES:
        windows_by_pool = {
            pool_id: _rule_windows(rules_by_pool[pool_id], extras_by_pool[pool_id], day, tz)
            for pool_id in pool_ids
        }
        # Generate from every pool's windows (they normally share a grid); the
        # candidate still has to fit every pool below.
        source_windows = sorted(
            {window for windows in windows_by_pool.values() for window in windows}
        )
        starts: list[datetime] = []
        for window_start, window_end in source_windows:
            local = window_start
            while local + timedelta(minutes=duration) <= window_end:
                starts.append(local)
                local += timedelta(minutes=slot_increment)
        for local in sorted(set(starts)):
            if len(found) >= _MAX_SLOT_CANDIDATES or checks >= _MAX_CANDIDATE_CHECKS:
                break
            checks += 1
            start_aware = _localize(local, tz)
            end_local = local + timedelta(minutes=duration)
            end_aware = _localize(end_local, tz)
            if start_aware is None or end_aware is None:
                continue
            if start_aware < from_ or start_aware >= to or start_aware < earliest:
                continue
            buffered_start_local = local - timedelta(minutes=buffer_before)
            buffered_end_local = end_local + timedelta(minutes=buffer_after)
            buffered_start = _localize(buffered_start_local, tz)
            buffered_end = _localize(buffered_end_local, tz)
            if buffered_start is None or buffered_end is None:
                continue
            valid = True
            for pool_id in pool_ids:
                if not _inside(windows_by_pool[pool_id], buffered_start_local, buffered_end_local):
                    valid = False
                    break
                if _blocked(blocked_by_pool[pool_id], buffered_start, buffered_end):
                    valid = False
                    break
                snapshot = await capacity_service.available(
                    conn, tenant_id, pool_id, buffered_start, buffered_end
                )
                if snapshot.available < needs[pool_id]:
                    valid = False
                    break
            if valid:
                found.append(
                    SlotCandidate(
                        start=start_aware,
                        end=end_aware,
                        timezone=tz_name,
                        resource_id=resource_id,
                    )
                )
        day += timedelta(days=1)

    found.sort(key=lambda candidate: candidate.start)
    return found[:_MAX_SLOT_CANDIDATES]


async def _check_availability(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    offering_id: UUID,
    from_: datetime,
    to: datetime,
    *,
    quantity: int,
    now: datetime,
) -> AvailabilityResult:
    if quantity < 1:
        raise AvailabilityValidationError("quantity must be at least 1")
    if to <= from_:
        raise AvailabilityValidationError("to must be after from")
    if to - from_ > timedelta(days=_MAX_HORIZON_DAYS):
        raise AvailabilityValidationError("range is too wide")

    defaults = await capacity_service.ordering_defaults(conn, tenant_id)
    tz_name, tz = _tenant_timezone(defaults)
    now = _as_aware(now, tz)
    from_ = _as_aware(from_, tz)
    to = _as_aware(to, tz)
    offering = await _offering(conn, tenant_id, offering_id)
    offering_requirements = await capacity_service.requirements(conn, tenant_id, offering_id)
    stock_requirements = [r for r in offering_requirements if r.kind == "stock"]
    interval_requirements = [r for r in offering_requirements if r.kind != "stock"]
    lead_time = _lead_time(
        offering["lead_time_minutes"], _minutes(defaults.get("lead_time_minutes"), 0)
    )
    slot_increment = max(
        1,
        _minutes(defaults.get("slot_increment_minutes"), _DEFAULT_SLOT_INCREMENT_MINUTES),
    )

    stock_mode = str(offering["stock_mode"])
    if stock_mode == "flag" and bool(offering["sold_out"]):
        return AvailabilityResult(timezone=tz_name, sold_out=True, slots=[])
    if stock_mode == "counted":
        if not stock_requirements:
            return AvailabilityResult(timezone=tz_name, sold_out=True, slots=[])
        for pool_id, needed in _pool_needs(stock_requirements, quantity).items():
            snapshot = await capacity_service.available(conn, tenant_id, pool_id)
            if snapshot.available < needed:
                return AvailabilityResult(timezone=tz_name, sold_out=True, slots=[])

    pool_ids = sorted({requirement.pool_id for requirement in interval_requirements})
    pools = await _pool_rows(conn, tenant_id, pool_ids)
    if len(pools) != len(pool_ids):
        # A requirement pointing at a missing or inactive pool has nothing to
        # offer rather than a 500; the owner fixes the configuration.
        return AvailabilityResult(timezone=tz_name, sold_out=False, slots=[])

    throughput = [
        requirement
        for requirement in interval_requirements
        if pools[requirement.pool_id]["kind"] == "throughput"
    ]
    slot_like = [
        requirement
        for requirement in interval_requirements
        if pools[requirement.pool_id]["kind"] in ("slot", "resource")
    ]

    promise_at: datetime | None = None
    if throughput:
        promise_at = await _earliest_promise(
            conn,
            tenant_id,
            throughput,
            pools,
            tz,
            quantity=quantity,
            lead_time=lead_time,
            now=now,
            to=to,
            slot_increment=slot_increment,
        )

    duration = _minutes(offering["duration_minutes"], 0)
    slots: list[SlotCandidate] = []
    if slot_like and duration > 0:
        slots = await _slot_candidates(
            conn,
            tenant_id,
            slot_like,
            pools,
            tz,
            tz_name,
            duration=duration,
            buffer_before=_minutes(offering["buffer_before_minutes"], 0),
            buffer_after=_minutes(offering["buffer_after_minutes"], 0),
            quantity=quantity,
            lead_time=lead_time,
            now=now,
            from_=from_,
            to=to,
            slot_increment=slot_increment,
        )

    return AvailabilityResult(timezone=tz_name, sold_out=False, slots=slots, promise_at=promise_at)


async def check_availability(
    tenant_id: UUID | str,
    offering_id: UUID,
    from_: datetime,
    to: datetime,
    quantity: int = 1,
    role: str = "customer",
    now: datetime | None = None,
) -> AvailabilityResult:
    """Derive stock state, up to three slots, and an asap promise.

    A read only: holds, rules, and exceptions are never written, so the caller
    can re-run it freely. ``now`` is a test seam for DST and lead-time cases;
    production callers omit it.
    """
    async with db.tenant_context(tenant_id, role) as conn:
        return await _check_availability(
            conn,
            tenant_id,
            offering_id,
            from_,
            to,
            quantity=quantity,
            now=now or datetime.now(UTC),
        )


async def create_exception(
    tenant_id: UUID | str,
    pool_id: UUID,
    starts_at: datetime,
    ends_at: datetime,
    kind: str,
    note: str = "",
) -> AvailabilityExceptionRecord:
    """Create one blocked or extra interval on a pool the tenant owns."""
    if kind not in {"blocked", "extra"}:
        raise AvailabilityValidationError("kind must be blocked or extra")
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=UTC)
    if ends_at.tzinfo is None:
        ends_at = ends_at.replace(tzinfo=UTC)
    if starts_at >= ends_at:
        raise AvailabilityValidationError("starts_at must be before ends_at")

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        owned = await conn.fetchval(
            "select 1 from capacity_pools where tenant_id = $1 and id = $2",
            tenant_id,
            pool_id,
        )
        if owned is None:
            raise PoolNotFound()
        row = await conn.fetchrow(
            """
            insert into availability_exceptions
              (tenant_id, pool_id, starts_at, ends_at, kind, note)
            values ($1, $2, $3, $4, $5, $6)
            returning id, pool_id, starts_at, ends_at, kind, note, created_at
            """,
            tenant_id,
            pool_id,
            starts_at,
            ends_at,
            kind,
            note,
        )
    assert row is not None
    return AvailabilityExceptionRecord(
        id=row["id"],
        pool_id=row["pool_id"],
        starts_at=row["starts_at"],
        ends_at=row["ends_at"],
        kind=str(row["kind"]),
        note=str(row["note"]),
        created_at=row["created_at"],
    )

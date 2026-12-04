"""Ticket 32 slice D: derived availability, DST, and the schedule projection."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

import asyncpg
import pytest
import pytest_asyncio
from fastapi import HTTPException

from app.features.capacity import service as capacity
from app.features.orders import service as orders
from app.features.scheduling import service as scheduling
from app.features.scheduling.api import resolve_schedule_range
from app.features.scheduling.schemas import AvailabilityResult
from app.shared import db
from tests.conftest import _app_dsn_for

pytestmark = pytest.mark.db


@pytest_asyncio.fixture
async def app_pool(migrated_db: str) -> AsyncIterator[None]:
    await db.create_pool(dsn=_app_dsn_for(migrated_db), min_size=1, max_size=6)
    try:
        yield
    finally:
        await db.close_pool()


def _local(zone: str, year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=ZoneInfo(zone))


async def _tenant(
    conn: asyncpg.Connection[Any],
    prefix: str,
    *,
    timezone: str = "UTC",
    lead_time_minutes: int = 0,
) -> Any:
    tenant_id = await conn.fetchval(
        "insert into tenants (slug, name) values ($1, $2) returning id",
        f"{prefix}-{uuid4().hex[:8]}",
        prefix,
    )
    config = {
        "ordering": {
            "defaults": {
                "timezone": timezone,
                "slot_increment_minutes": 15,
                "lead_time_minutes": lead_time_minutes,
            }
        }
    }
    await conn.execute(
        "insert into tenant_config (tenant_id, config) values ($1, $2::jsonb)",
        tenant_id,
        json.dumps(config),
    )
    return tenant_id


async def _offering(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    *,
    name: str = "Service",
    stock_mode: str = "none",
    sold_out: bool = False,
    time_mode: str = "slot",
    duration_minutes: int = 30,
    buffer_before_minutes: int = 0,
    buffer_after_minutes: int = 0,
    lead_time_minutes: int = 0,
) -> Any:
    return await conn.fetchval(
        """
        insert into offerings (
          tenant_id, name, price_cents, stock_mode, sold_out, time_mode,
          duration_minutes, buffer_before_minutes, buffer_after_minutes,
          lead_time_minutes
        ) values ($1, $2, 500, $3, $4, $5, $6, $7, $8, $9)
        returning id
        """,
        tenant_id,
        name,
        stock_mode,
        sold_out,
        time_mode,
        duration_minutes if duration_minutes > 0 else None,
        buffer_before_minutes,
        buffer_after_minutes,
        lead_time_minutes,
    )


async def _pool(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    kind: str,
    capacity_value: int,
    *,
    offering_id: Any = None,
    bucket_minutes: int | None = None,
) -> Any:
    return await conn.fetchval(
        """
        insert into capacity_pools
          (tenant_id, kind, name, capacity, offering_id, bucket_minutes)
        values ($1, $2, $3, $4, $5, $6) returning id
        """,
        tenant_id,
        kind,
        f"{kind}-pool",
        capacity_value,
        offering_id,
        bucket_minutes,
    )


async def _requirement(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    offering_id: Any,
    pool_id: Any,
    *,
    quantity_per_unit: int = 1,
    per_order: int = 0,
) -> None:
    await conn.execute(
        """
        insert into offering_capacity_requirements
          (tenant_id, offering_id, pool_id, quantity_per_unit, per_order)
        values ($1, $2, $3, $4, $5)
        """,
        tenant_id,
        offering_id,
        pool_id,
        quantity_per_unit,
        per_order,
    )


async def _rule(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    pool_id: Any,
    weekday: int,
    starts: time,
    ends: time,
    *,
    timezone: str = "UTC",
    effective_from: date | None = None,
    effective_to: date | None = None,
) -> None:
    await conn.execute(
        """
        insert into availability_rules
          (tenant_id, pool_id, weekday, starts_at, ends_at, timezone,
           effective_from, effective_to)
        values ($1, $2, $3, $4, $5, $6, $7, $8)
        """,
        tenant_id,
        pool_id,
        weekday,
        starts,
        ends,
        timezone,
        effective_from,
        effective_to,
    )


async def _exception(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    pool_id: Any,
    starts_at: datetime,
    ends_at: datetime,
    kind: str,
    *,
    note: str = "",
) -> Any:
    return await conn.fetchval(
        """
        insert into availability_exceptions
          (tenant_id, pool_id, starts_at, ends_at, kind, note)
        values ($1, $2, $3, $4, $5, $6) returning id
        """,
        tenant_id,
        pool_id,
        starts_at,
        ends_at,
        kind,
        note,
    )


async def _order(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    *,
    state: str = "confirmed",
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
    promise_at: datetime | None = None,
) -> Any:
    return await conn.fetchval(
        """
        insert into orders
          (tenant_id, ref_code, kind, status, state, starts_at, ends_at, promise_at)
        values ($1, $2, 'order', 'Confirmed', $3, $4, $5, $6) returning id
        """,
        tenant_id,
        f"O-{uuid4().hex.upper()}",
        state,
        starts_at,
        ends_at,
        promise_at,
    )


async def _hold(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    pool_id: Any,
    *,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
    quantity: int = 1,
    state: str = "committed",
) -> tuple[Any, Any]:
    order_id = await _order(conn, tenant_id, starts_at=starts_at, ends_at=ends_at)
    hold_id = await conn.fetchval(
        """
        insert into capacity_holds
          (tenant_id, order_id, pool_id, quantity, starts_at, ends_at, state,
           idempotency_key)
        values ($1, $2, $3, $4, $5, $6, $7, $8) returning id
        """,
        tenant_id,
        order_id,
        pool_id,
        quantity,
        starts_at,
        ends_at,
        state,
        f"hold-{uuid4().hex}",
    )
    return order_id, hold_id


async def _check(
    tenant_id: Any,
    offering_id: Any,
    from_: datetime,
    to: datetime,
    *,
    quantity: int = 1,
    role: str = "tenant_admin",
    now: datetime | None = None,
) -> AvailabilityResult:
    return await scheduling.check_availability(
        tenant_id,
        offering_id,
        from_,
        to,
        quantity=quantity,
        role=role,
        now=now,
    )


async def _slot_clock(result: AvailabilityResult, zone: str) -> list[str]:
    tz = ZoneInfo(zone)
    return [slot.start.astimezone(tz).strftime("%H:%M") for slot in result.slots]


async def test_buffers_extend_the_occupied_interval(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-buffers")
    offering_id = await _offering(
        superuser_conn,
        tenant_id,
        duration_minutes=30,
        buffer_before_minutes=15,
        buffer_after_minutes=15,
    )
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    await _rule(
        superuser_conn,
        tenant_id,
        pool_id,
        0,
        time(9, 0),
        time(12, 0),
    )

    from_ = _local("UTC", 2026, 12, 7)
    to = _local("UTC", 2026, 12, 8)
    now = _local("UTC", 2026, 12, 6)
    result = await _check(tenant_id, offering_id, from_, to, now=now)
    assert await _slot_clock(result, "UTC") == ["09:15", "09:30", "09:45"]

    # A booking at 09:15-09:45 occupies 09:00-10:00 once the 15-minute buffers
    # are applied, so the next bookable start is 10:00.
    await _hold(
        superuser_conn,
        tenant_id,
        pool_id,
        starts_at=_local("UTC", 2026, 12, 7, 9, 15),
        ends_at=_local("UTC", 2026, 12, 7, 9, 45),
    )
    full = await _check(tenant_id, offering_id, from_, to, now=now)
    assert await _slot_clock(full, "UTC") == ["10:00", "10:15", "10:30"]


async def test_existing_hold_protects_unequal_buffers(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    # Offering A needs a 30-minute after-buffer; B has no before-buffer. Both
    # share one slot pool with capacity 1. A's hold is written over its buffered
    # interval (09:00-10:00), so B cannot start at 09:30 even though B's own
    # candidate-side window would not overlap the raw 09:00-09:30 service.
    tenant_id = await _tenant(superuser_conn, "avail-unequal-buffers")
    offering_a = await _offering(
        superuser_conn, tenant_id, name="A", duration_minutes=30, buffer_after_minutes=30
    )
    offering_b = await _offering(
        superuser_conn, tenant_id, name="B", duration_minutes=30, buffer_before_minutes=0
    )
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1)
    await _requirement(superuser_conn, tenant_id, offering_a, pool_id)
    await _requirement(superuser_conn, tenant_id, offering_b, pool_id)
    await _rule(superuser_conn, tenant_id, pool_id, 0, time(9, 0), time(11, 0))

    await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_a, quantity=1)],
        time_mode="slot",
        starts_at=_local("UTC", 2026, 12, 7, 9, 0),
        ends_at=_local("UTC", 2026, 12, 7, 9, 30),
        acceptance="auto",
        role="tenant_admin",
    )

    result = await _check(
        tenant_id,
        offering_b,
        _local("UTC", 2026, 12, 7),
        _local("UTC", 2026, 12, 8),
        now=_local("UTC", 2026, 12, 6),
    )
    assert await _slot_clock(result, "UTC") == ["10:00", "10:15", "10:30"]


async def test_offering_lead_time_zero_falls_back_to_the_tenant_default(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-lead-default", lead_time_minutes=30)
    offering_id = await _offering(
        superuser_conn, tenant_id, duration_minutes=30, lead_time_minutes=0
    )
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    await _rule(superuser_conn, tenant_id, pool_id, 0, time(9, 0), time(11, 0))

    result = await _check(
        tenant_id,
        offering_id,
        _local("UTC", 2026, 12, 7, 9, 0),
        _local("UTC", 2026, 12, 8),
        now=_local("UTC", 2026, 12, 7, 9, 0),
    )
    assert await _slot_clock(result, "UTC") == ["09:30", "09:45", "10:00"]


async def test_offering_lead_time_overrides_the_tenant_default(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-lead-override", lead_time_minutes=30)
    offering_id = await _offering(
        superuser_conn, tenant_id, duration_minutes=30, lead_time_minutes=20
    )
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    await _rule(superuser_conn, tenant_id, pool_id, 0, time(9, 0), time(11, 0))

    result = await _check(
        tenant_id,
        offering_id,
        _local("UTC", 2026, 12, 7, 9, 0),
        _local("UTC", 2026, 12, 8),
        now=_local("UTC", 2026, 12, 7, 9, 10),
    )
    assert await _slot_clock(result, "UTC") == ["09:30", "09:45", "10:00"]


async def test_blocked_exception_removes_slots(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-blocked")
    offering_id = await _offering(superuser_conn, tenant_id, duration_minutes=30)
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    await _rule(superuser_conn, tenant_id, pool_id, 0, time(9, 0), time(12, 0))
    await _exception(
        superuser_conn,
        tenant_id,
        pool_id,
        _local("UTC", 2026, 12, 7, 9, 0),
        _local("UTC", 2026, 12, 7, 10, 0),
        "blocked",
    )

    result = await _check(
        tenant_id,
        offering_id,
        _local("UTC", 2026, 12, 7),
        _local("UTC", 2026, 12, 8),
        now=_local("UTC", 2026, 12, 6),
    )
    assert await _slot_clock(result, "UTC") == ["10:00", "10:15", "10:30"]


async def test_extra_exception_adds_a_window(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-extra")
    offering_id = await _offering(superuser_conn, tenant_id, duration_minutes=30)
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    await _rule(superuser_conn, tenant_id, pool_id, 0, time(9, 0), time(10, 0))
    await _exception(
        superuser_conn,
        tenant_id,
        pool_id,
        _local("UTC", 2026, 12, 7, 14, 0),
        _local("UTC", 2026, 12, 7, 15, 0),
        "extra",
    )

    result = await _check(
        tenant_id,
        offering_id,
        _local("UTC", 2026, 12, 7, 13, 0),
        _local("UTC", 2026, 12, 7, 16, 0),
        now=_local("UTC", 2026, 12, 6),
    )
    assert await _slot_clock(result, "UTC") == ["14:00", "14:15", "14:30"]


async def _sydney_slot_setup(
    conn: asyncpg.Connection[Any],
    prefix: str,
    *,
    weekday: int,
    starts: time,
    ends: time,
    duration: int,
) -> tuple[Any, Any]:
    tenant_id = await _tenant(conn, prefix, timezone="Australia/Sydney")
    offering_id = await _offering(conn, tenant_id, duration_minutes=duration)
    pool_id = await _pool(conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(conn, tenant_id, offering_id, pool_id)
    await _rule(conn, tenant_id, pool_id, weekday, starts, ends, timezone="Australia/Sydney")
    return tenant_id, offering_id


async def test_dst_spring_forward_skips_the_missing_hour(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    # Sydney jumps 02:00 -> 03:00 on 2026-10-04.
    tenant_id, offering_id = await _sydney_slot_setup(
        superuser_conn,
        "avail-dst-spring",
        weekday=6,
        starts=time(0, 0),
        ends=time(6, 0),
        duration=15,
    )
    result = await _check(
        tenant_id,
        offering_id,
        _local("Australia/Sydney", 2026, 10, 4, 1, 45),
        _local("Australia/Sydney", 2026, 10, 4, 4, 0),
        now=_local("Australia/Sydney", 2026, 10, 3),
    )
    assert await _slot_clock(result, "Australia/Sydney") == ["03:00", "03:15", "03:30"]
    assert result.timezone == "Australia/Sydney"


async def test_dst_fall_back_resolves_the_repeated_hour_with_fold_zero(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    # Sydney repeats 02:00-03:00 on 2026-04-05; fold=0 is the first occurrence.
    tenant_id, offering_id = await _sydney_slot_setup(
        superuser_conn,
        "avail-dst-fall",
        weekday=6,
        starts=time(0, 0),
        ends=time(5, 0),
        duration=15,
    )
    result = await _check(
        tenant_id,
        offering_id,
        _local("Australia/Sydney", 2026, 4, 5, 1, 30),
        _local("Australia/Sydney", 2026, 4, 5, 4, 0),
        now=_local("Australia/Sydney", 2026, 4, 4),
    )
    assert await _slot_clock(result, "Australia/Sydney") == ["01:30", "01:45", "02:00"]
    repeated = result.slots[2].start
    assert repeated.fold == 0
    assert repeated.utcoffset() == timedelta(hours=11)


async def test_releasing_the_hold_restores_the_slot_and_nothing_is_persisted(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-derived")
    offering_id = await _offering(superuser_conn, tenant_id, duration_minutes=30)
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    await _rule(superuser_conn, tenant_id, pool_id, 0, time(9, 0), time(10, 0))
    order_id, _ = await _hold(
        superuser_conn,
        tenant_id,
        pool_id,
        starts_at=_local("UTC", 2026, 12, 7, 9, 0),
        ends_at=_local("UTC", 2026, 12, 7, 9, 30),
    )
    before = await superuser_conn.fetchval(
        "select count(*) from capacity_holds where tenant_id = $1", tenant_id
    )

    full = await _check(
        tenant_id,
        offering_id,
        _local("UTC", 2026, 12, 7),
        _local("UTC", 2026, 12, 8),
        now=_local("UTC", 2026, 12, 6),
    )
    assert await _slot_clock(full, "UTC") == ["09:30"]

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        assert await capacity.release(conn, tenant_id, order_id) == 1

    restored = await _check(
        tenant_id,
        offering_id,
        _local("UTC", 2026, 12, 7),
        _local("UTC", 2026, 12, 8),
        now=_local("UTC", 2026, 12, 6),
    )
    assert await _slot_clock(restored, "UTC") == ["09:00", "09:15", "09:30"]
    after = await superuser_conn.fetchval(
        "select count(*) from capacity_holds where tenant_id = $1", tenant_id
    )
    assert after == before, "check_availability must not persist a slot"


async def test_counted_stock_rejects_when_short(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-stock")
    offering_id = await _offering(
        superuser_conn, tenant_id, stock_mode="counted", time_mode="none", duration_minutes=0
    )
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 2, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)

    from_ = _local("UTC", 2026, 12, 7)
    to = _local("UTC", 2026, 12, 8)
    enough = await _check(tenant_id, offering_id, from_, to, quantity=2)
    assert enough.sold_out is False
    short = await _check(tenant_id, offering_id, from_, to, quantity=3)
    assert short.sold_out is True


async def test_asap_promise_uses_the_earliest_bucket_with_capacity(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-asap")
    offering_id = await _offering(
        superuser_conn,
        tenant_id,
        time_mode="asap",
        duration_minutes=0,
        lead_time_minutes=10,
    )
    pool_id = await _pool(
        superuser_conn,
        tenant_id,
        "throughput",
        1,
        offering_id=offering_id,
        bucket_minutes=15,
    )
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    await _hold(
        superuser_conn,
        tenant_id,
        pool_id,
        starts_at=_local("UTC", 2026, 12, 7, 9, 0),
        ends_at=_local("UTC", 2026, 12, 7, 9, 15),
    )

    now = _local("UTC", 2026, 12, 7, 9, 7)
    result = await _check(tenant_id, offering_id, now, now + timedelta(days=1), now=now)
    assert result.promise_at == _local("UTC", 2026, 12, 7, 9, 25)


async def test_list_schedule_groups_only_time_commitments(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-schedule")
    window_start = _local("UTC", 2026, 12, 7, 8, 0)
    window_end = _local("UTC", 2026, 12, 7, 18, 0)

    # A window order started before `from` but still overlaps the range, so it
    # belongs on that day's calendar.
    window = await _order(
        superuser_conn,
        tenant_id,
        starts_at=_local("UTC", 2026, 12, 7, 7, 0),
        ends_at=_local("UTC", 2026, 12, 7, 9, 0),
    )
    await _order(
        superuser_conn,
        tenant_id,
        starts_at=_local("UTC", 2026, 12, 7, 6, 0),
        ends_at=_local("UTC", 2026, 12, 7, 7, 30),
    )
    second = await _order(
        superuser_conn,
        tenant_id,
        starts_at=_local("UTC", 2026, 12, 7, 13, 0),
        ends_at=_local("UTC", 2026, 12, 7, 13, 30),
    )
    first = await _order(
        superuser_conn,
        tenant_id,
        promise_at=_local("UTC", 2026, 12, 7, 9, 0),
    )
    await _order(
        superuser_conn,
        tenant_id,
        starts_at=_local("UTC", 2026, 12, 8, 9, 0),
    )
    for state in ("cancelled", "declined", "expired"):
        await _order(
            superuser_conn,
            tenant_id,
            state=state,
            starts_at=_local("UTC", 2026, 12, 7, 10, 0),
        )

    rows = await orders.list_schedule(
        tenant_id=tenant_id, from_=window_start, to=window_end, role="tenant_admin"
    )
    assert [row["id"] for row in rows] == [window, first, second]


def test_schedule_range_normalizes_naive_bounds_and_guards_the_span() -> None:
    now = _local("UTC", 2026, 12, 7)
    start, end = resolve_schedule_range(
        datetime(2026, 12, 7, 9), _local("UTC", 2026, 12, 7, 10), now
    )
    assert start.tzinfo is not None and end.tzinfo is not None
    assert end - start == timedelta(hours=1)

    with pytest.raises(HTTPException) as too_wide:
        resolve_schedule_range(now, now + timedelta(days=32), now)
    assert too_wide.value.status_code == 422

    with pytest.raises(HTTPException) as reversed_:
        resolve_schedule_range(_local("UTC", 2026, 12, 7, 10), now, now)
    assert reversed_.value.status_code == 422


async def test_create_exception_validates_pool_and_interval(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-exception")
    other_tenant = await _tenant(superuser_conn, "avail-exception-other")
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1)
    foreign_pool = await _pool(superuser_conn, other_tenant, "slot", 1)

    starts = _local("UTC", 2026, 12, 7, 12, 0)
    ends = _local("UTC", 2026, 12, 7, 13, 0)
    created = await scheduling.create_exception(
        tenant_id, pool_id, starts, ends, "blocked", note="Lunch"
    )
    assert created.pool_id == pool_id and created.kind == "blocked"

    with pytest.raises(scheduling.AvailabilityValidationError):
        await scheduling.create_exception(tenant_id, pool_id, starts, starts, "blocked")
    with pytest.raises(scheduling.AvailabilityValidationError):
        await scheduling.create_exception(tenant_id, pool_id, starts, ends, "maybe")
    with pytest.raises(scheduling.PoolNotFound):
        await scheduling.create_exception(tenant_id, foreign_pool, starts, ends, "blocked")


async def test_customer_role_can_read_availability(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "avail-customer-read")
    offering_id = await _offering(superuser_conn, tenant_id, duration_minutes=30)
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    await _rule(superuser_conn, tenant_id, pool_id, 0, time(9, 0), time(10, 0))
    await _exception(
        superuser_conn,
        tenant_id,
        pool_id,
        _local("UTC", 2026, 12, 7, 9, 30),
        _local("UTC", 2026, 12, 7, 10, 0),
        "blocked",
    )

    result = await _check(
        tenant_id,
        offering_id,
        _local("UTC", 2026, 12, 7),
        _local("UTC", 2026, 12, 8),
        role="customer",
        now=_local("UTC", 2026, 12, 6),
    )
    assert await _slot_clock(result, "UTC") == ["09:00"]

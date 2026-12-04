"""Ticket 32 slice C: the capacity kernel - stock, intervals, and holds."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import asyncpg
import pytest
import pytest_asyncio

from app.features.capacity import service as capacity
from app.features.orders import service as orders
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


async def _tenant(conn: asyncpg.Connection[Any], prefix: str) -> Any:
    return await conn.fetchval(
        "insert into tenants (slug, name) values ($1, $2) returning id",
        f"{prefix}-{uuid4().hex[:8]}",
        prefix,
    )


async def _offering(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    *,
    name: str = "Dish",
    price_cents: int = 500,
    stock_mode: str = "none",
    sold_out: bool = False,
    time_mode: str = "none",
    buffer_before_minutes: int = 0,
    buffer_after_minutes: int = 0,
) -> Any:
    return await conn.fetchval(
        """
        insert into offerings (
          tenant_id, name, price_cents, stock_mode, sold_out, time_mode,
          buffer_before_minutes, buffer_after_minutes
        )
        values ($1, $2, $3, $4, $5, $6, $7, $8) returning id
        """,
        tenant_id,
        name,
        price_cents,
        stock_mode,
        sold_out,
        time_mode,
        buffer_before_minutes,
        buffer_after_minutes,
    )


async def _pool(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    kind: str,
    capacity_value: int,
    *,
    offering_id: Any = None,
) -> Any:
    return await conn.fetchval(
        """
        insert into capacity_pools (tenant_id, kind, name, capacity, offering_id)
        values ($1, $2, $3, $4, $5) returning id
        """,
        tenant_id,
        kind,
        f"{kind}-pool",
        capacity_value,
        offering_id,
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


async def _draft_order(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    offering_id: Any,
    *,
    quantity: int = 1,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
) -> Any:
    order_id = await conn.fetchval(
        """
        insert into orders
          (tenant_id, ref_code, kind, status, state, starts_at, ends_at)
        values ($1, $2, 'order', 'Draft', 'draft', $3, $4) returning id
        """,
        tenant_id,
        f"O-{uuid4().hex.upper()}",
        starts_at,
        ends_at,
    )
    await conn.execute(
        """
        insert into order_lines
          (tenant_id, order_id, offering_id, name_snapshot, quantity,
           unit_price_cents, line_total_cents)
        values ($1, $2, $3, 'Dish', $4, 500, $5)
        """,
        tenant_id,
        order_id,
        offering_id,
        quantity,
        500 * quantity,
    )
    return order_id


async def _draft_order_lines(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    lines: list[tuple[Any, int]],
) -> Any:
    order_id = await conn.fetchval(
        """
        insert into orders (tenant_id, ref_code, kind, status, state)
        values ($1, $2, 'order', 'Draft', 'draft') returning id
        """,
        tenant_id,
        f"O-{uuid4().hex.upper()}",
    )
    for offering_id, quantity in lines:
        await conn.execute(
            """
            insert into order_lines
              (tenant_id, order_id, offering_id, name_snapshot, quantity,
               unit_price_cents, line_total_cents)
            values ($1, $2, $3, 'Dish', $4, 500, $5)
            """,
            tenant_id,
            order_id,
            offering_id,
            quantity,
            500 * quantity,
        )
    return order_id


async def _reserve_outcome(
    tenant_id: Any, order_id: Any, barrier: asyncio.Barrier | None = None
) -> str:
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        if barrier is not None:
            await barrier.wait()
        try:
            await capacity.reserve(conn, tenant_id, order_id)
        except capacity.CapacityUnavailable as exc:
            return exc.code
    return "ok"


async def _available(
    tenant_id: Any, pool_id: Any, *, role: str = "tenant_admin", **window: datetime
) -> int:
    async with db.tenant_context(tenant_id, role) as conn:
        snapshot = await capacity.available(conn, tenant_id, pool_id, **window)
    return snapshot.available


async def test_two_concurrent_reservations_for_the_last_unit(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-stock-race")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    first = await _draft_order(superuser_conn, tenant_id, offering_id)
    second = await _draft_order(superuser_conn, tenant_id, offering_id)

    barrier = asyncio.Barrier(2)
    results = await asyncio.gather(
        _reserve_outcome(tenant_id, first, barrier),
        _reserve_outcome(tenant_id, second, barrier),
    )

    assert sorted(results) == ["ok", "sold_out"]
    assert await _available(tenant_id, pool_id) == 0
    held = await superuser_conn.fetchval(
        "select coalesce(sum(quantity), 0) from capacity_holds "
        "where tenant_id = $1 and pool_id = $2 and state = 'held'",
        tenant_id,
        pool_id,
    )
    assert held == 1


async def test_two_concurrent_reservations_for_the_last_interval(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-slot-race")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="none", time_mode="slot")
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    starts_at = datetime.now(UTC).replace(microsecond=0) + timedelta(days=1)
    ends_at = starts_at + timedelta(minutes=30)
    first = await _draft_order(
        superuser_conn, tenant_id, offering_id, starts_at=starts_at, ends_at=ends_at
    )
    second = await _draft_order(
        superuser_conn, tenant_id, offering_id, starts_at=starts_at, ends_at=ends_at
    )

    barrier = asyncio.Barrier(2)
    results = await asyncio.gather(
        _reserve_outcome(tenant_id, first, barrier),
        _reserve_outcome(tenant_id, second, barrier),
    )

    assert sorted(results) == ["ok", "slot_taken"]
    assert await _available(tenant_id, pool_id, starts_at=starts_at, ends_at=ends_at) == 0
    occupied = await superuser_conn.fetchval(
        "select count(*) from capacity_holds "
        "where tenant_id = $1 and pool_id = $2 and state in ('held', 'committed')",
        tenant_id,
        pool_id,
    )
    assert occupied == 1


async def test_interval_hold_covers_the_offering_buffers(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-slot-buffers")
    offering_id = await _offering(
        superuser_conn,
        tenant_id,
        time_mode="slot",
        buffer_before_minutes=10,
        buffer_after_minutes=20,
    )
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    starts_at = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
    ends_at = datetime(2026, 12, 7, 9, 30, tzinfo=UTC)
    order_id = await _draft_order(
        superuser_conn, tenant_id, offering_id, starts_at=starts_at, ends_at=ends_at
    )

    assert await _reserve_outcome(tenant_id, order_id) == "ok"

    hold = await superuser_conn.fetchrow(
        "select starts_at, ends_at from capacity_holds where tenant_id = $1 and order_id = $2",
        tenant_id,
        order_id,
    )
    assert hold is not None
    assert hold["starts_at"] == datetime(2026, 12, 7, 8, 50, tzinfo=UTC)
    assert hold["ends_at"] == datetime(2026, 12, 7, 9, 50, tzinfo=UTC)


async def test_per_order_interval_hold_keeps_the_raw_window(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-throughput-buffers")
    offering_id = await _offering(
        superuser_conn,
        tenant_id,
        time_mode="asap",
        buffer_before_minutes=10,
        buffer_after_minutes=20,
    )
    pool_id = await _pool(superuser_conn, tenant_id, "throughput", 2, offering_id=offering_id)
    await _requirement(
        superuser_conn, tenant_id, offering_id, pool_id, quantity_per_unit=0, per_order=1
    )
    starts_at = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
    ends_at = datetime(2026, 12, 7, 9, 30, tzinfo=UTC)
    order_id = await _draft_order(
        superuser_conn, tenant_id, offering_id, starts_at=starts_at, ends_at=ends_at
    )

    assert await _reserve_outcome(tenant_id, order_id) == "ok"

    hold = await superuser_conn.fetchrow(
        "select starts_at, ends_at from capacity_holds where tenant_id = $1 and order_id = $2",
        tenant_id,
        order_id,
    )
    assert hold is not None
    assert hold["starts_at"] == starts_at
    assert hold["ends_at"] == ends_at


async def test_expired_holds_stop_counting_without_a_write(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-ttl")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 3, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    order_id = await _draft_order(superuser_conn, tenant_id, offering_id)

    past = datetime.now(UTC) - timedelta(minutes=20)
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        await capacity.reserve(conn, tenant_id, order_id, now=past)

    # A customer read never writes; it filters the stale held row out of the sum
    # instead of aborting on the owner-only with-check.
    assert await _available(tenant_id, pool_id, role="customer") == 3
    assert (
        await superuser_conn.fetchval(
            "select state from capacity_holds where tenant_id = $1 and order_id = $2",
            tenant_id,
            order_id,
        )
        == "held"
    )

    # The owner's cleanup sweep is what turns the row into expired.
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        assert await capacity.expire_holds(conn, tenant_id) == 1
    assert (
        await superuser_conn.fetchval(
            "select state from capacity_holds where tenant_id = $1 and order_id = $2",
            tenant_id,
            order_id,
        )
        == "expired"
    )


async def test_commit_writes_one_sale_and_release_writes_one_return(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-ledger")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 5, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    order_id = await _draft_order(superuser_conn, tenant_id, offering_id, quantity=2)

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        await capacity.reserve(conn, tenant_id, order_id)
        assert await capacity.commit(conn, tenant_id, order_id) == 1

    assert await _available(tenant_id, pool_id) == 3
    sale = await superuser_conn.fetchrow(
        "select delta, reason from capacity_adjustments where tenant_id = $1 and pool_id = $2",
        tenant_id,
        pool_id,
    )
    assert sale is not None and sale["delta"] == -2 and sale["reason"] == "sale"

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        assert await capacity.release(conn, tenant_id, order_id, "cancelled") == 1
    assert await _available(tenant_id, pool_id) == 5

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        assert await capacity.release(conn, tenant_id, order_id, "cancelled") == 0
    returns = await superuser_conn.fetchval(
        "select count(*) from capacity_adjustments where tenant_id = $1 and reason = 'return'",
        tenant_id,
    )
    assert returns == 1


async def test_confirm_reserves_a_raw_draft_and_commits_it(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-confirm-raw")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 3, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    order_id = await _draft_order(superuser_conn, tenant_id, offering_id, quantity=2)

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        assert await capacity.confirm(conn, tenant_id, order_id) == 1

    assert await _available(tenant_id, pool_id) == 1
    states = await superuser_conn.fetch(
        "select state from capacity_holds where tenant_id = $1 and order_id = $2",
        tenant_id,
        order_id,
    )
    assert {row["state"] for row in states} == {"committed"}
    sale = await superuser_conn.fetchrow(
        "select delta, reason from capacity_adjustments where tenant_id = $1 and order_id = $2",
        tenant_id,
        order_id,
    )
    assert sale is not None and sale["delta"] == -2 and sale["reason"] == "sale"


async def test_confirm_revives_an_expired_hold(app_pool: None, superuser_conn: Any) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-confirm-revive")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 3, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    order_id = await _draft_order(superuser_conn, tenant_id, offering_id)
    past = datetime.now(UTC) - timedelta(minutes=20)
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        await capacity.reserve(conn, tenant_id, order_id, now=past)
        await capacity.expire_holds(conn, tenant_id)
        assert await capacity.confirm(conn, tenant_id, order_id) == 1

    hold = await superuser_conn.fetchrow(
        "select state, expires_at from capacity_holds where tenant_id = $1 and order_id = $2",
        tenant_id,
        order_id,
    )
    assert hold is not None
    assert hold["state"] == "committed"
    assert hold["expires_at"] > datetime.now(UTC)
    assert await _available(tenant_id, pool_id) == 2


async def test_confirm_rejects_when_the_capacity_was_taken(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-confirm-taken")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    order_id = await _draft_order(superuser_conn, tenant_id, offering_id)
    past = datetime.now(UTC) - timedelta(minutes=20)
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        await capacity.reserve(conn, tenant_id, order_id, now=past)
        await capacity.expire_holds(conn, tenant_id)
    # Another customer takes the only unit while the first draft sat idle.
    await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
    )

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        with pytest.raises(capacity.CapacityUnavailable) as raised:
            await capacity.confirm(conn, tenant_id, order_id)
    assert raised.value.code == "sold_out"

    assert (
        await superuser_conn.fetchval("select state from orders where id = $1", order_id) == "draft"
    )
    state = await superuser_conn.fetchval(
        "select state from capacity_holds where tenant_id = $1 and order_id = $2",
        tenant_id,
        order_id,
    )
    assert state == "expired"


async def test_owner_override_can_overbook(app_pool: None, superuser_conn: Any) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-override")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 0)
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        row = await capacity.adjust(
            conn, tenant_id, pool_id, -5, "owner_override", note="damaged in transit"
        )
    assert row["reason"] == "owner_override" and row["delta"] == -5
    assert await _available(tenant_id, pool_id) == -5


async def test_stock_modes_flag_counted_and_none(app_pool: None, superuser_conn: Any) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-stock-modes")

    flagged = await _offering(superuser_conn, tenant_id, stock_mode="flag", sold_out=True)
    flag_order = await _draft_order(superuser_conn, tenant_id, flagged)
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        with pytest.raises(capacity.CapacityUnavailable) as rejected:
            await capacity.reserve(conn, tenant_id, flag_order)
    assert rejected.value.code == "sold_out"

    counted = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    counted_order = await _draft_order(superuser_conn, tenant_id, counted)
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        with pytest.raises(capacity.CapacityUnavailable) as no_pool:
            await capacity.reserve(conn, tenant_id, counted_order)
    assert no_pool.value.code == "no_pool"

    plain = await _offering(superuser_conn, tenant_id, stock_mode="none")
    plain_order = await _draft_order(superuser_conn, tenant_id, plain)
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        assert await capacity.reserve(conn, tenant_id, plain_order) == []

    holds = await superuser_conn.fetchval(
        "select count(*) from capacity_holds where tenant_id = $1", tenant_id
    )
    assert holds == 0


async def test_an_interval_requirement_requires_the_order_window(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-time-required")
    offering_id = await _offering(superuser_conn, tenant_id, time_mode="slot")
    pool_id = await _pool(superuser_conn, tenant_id, "slot", 2, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)
    order_id = await _draft_order(superuser_conn, tenant_id, offering_id)

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        with pytest.raises(capacity.CapacityUnavailable) as rejected:
            await capacity.reserve(conn, tenant_id, order_id)
    assert rejected.value.code == "time_required"
    assert rejected.value.pool_id == pool_id


async def test_a_pool_or_order_from_another_tenant_is_invisible(
    app_pool: None, superuser_conn: Any
) -> None:
    first = await _tenant(superuser_conn, "cap-cross-first")
    second = await _tenant(superuser_conn, "cap-cross-second")
    offering = await _offering(superuser_conn, second, stock_mode="counted")
    foreign_pool = await _pool(superuser_conn, second, "stock", 5, offering_id=offering)
    await _requirement(superuser_conn, second, offering, foreign_pool)
    foreign_order = await _draft_order(superuser_conn, second, offering)

    async with db.tenant_context(first, "tenant_admin") as conn:
        with pytest.raises(capacity.CapacityUnavailable) as no_pool:
            await capacity.available(conn, first, foreign_pool)
        with pytest.raises(capacity.CapacityUnavailable) as no_order:
            await capacity.reserve(conn, first, foreign_order)
    assert no_pool.value.code == "no_pool"
    assert no_order.value.code == "order_not_found"


async def test_order_create_commits_capacity_and_cancel_returns_it(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-order-integration")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 2, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)

    order = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=2)],
    )
    assert order["state"] == "confirmed"
    assert await _available(tenant_id, pool_id) == 0
    held_state = await superuser_conn.fetchval(
        "select state from capacity_holds where tenant_id = $1 and order_id = $2",
        tenant_id,
        order["id"],
    )
    assert held_state == "committed"

    cancelled = await orders.apply_action(
        tenant_id=tenant_id, order_id=order["id"], action="cancel"
    )
    assert cancelled["state"] == "cancelled"
    assert await _available(tenant_id, pool_id) == 2
    assert (
        await superuser_conn.fetchval(
            "select count(*) from capacity_adjustments where tenant_id = $1 and reason = 'return'",
            tenant_id,
        )
        == 1
    )


async def test_no_show_keeps_a_committed_slot(app_pool: None, superuser_conn: Any) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-no-show")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)

    order = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
    )
    await orders.apply_action(tenant_id=tenant_id, order_id=order["id"], action="no_show")

    assert await _available(tenant_id, pool_id) == 0


async def test_failed_create_rolls_back_the_order_and_lines(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-create-rollback")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 1, offering_id=offering_id)
    await _requirement(superuser_conn, tenant_id, offering_id, pool_id)

    first = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
    )
    assert first["state"] == "confirmed"

    with pytest.raises(capacity.CapacityUnavailable) as rejected:
        await orders.create_order(
            tenant_id=tenant_id,
            lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        )
    assert rejected.value.code == "sold_out"

    counts = await superuser_conn.fetchrow(
        """
        select
          (select count(*) from orders where tenant_id = $1) as orders,
          (select count(*) from order_lines where tenant_id = $1) as lines,
          (select count(*) from capacity_holds where tenant_id = $1) as holds
        """,
        tenant_id,
    )
    assert counts is not None
    assert (counts["orders"], counts["lines"], counts["holds"]) == (1, 1, 1)


async def test_per_order_requirement_counts_once_per_offering(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-per-order-dupe")
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 10, offering_id=offering_id)
    await _requirement(
        superuser_conn, tenant_id, offering_id, pool_id, quantity_per_unit=0, per_order=2
    )
    order_id = await _draft_order_lines(
        superuser_conn, tenant_id, [(offering_id, 1), (offering_id, 1)]
    )

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        holds = await capacity.reserve(conn, tenant_id, order_id)

    assert len(holds) == 1
    assert holds[0].quantity == 2
    assert holds[0].order_line_id is None


async def test_two_offerings_sharing_a_per_order_pool_sum(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "cap-per-order-shared")
    first = await _offering(superuser_conn, tenant_id, name="First", stock_mode="counted")
    second = await _offering(superuser_conn, tenant_id, name="Second", stock_mode="counted")
    pool_id = await _pool(superuser_conn, tenant_id, "stock", 10)
    await _requirement(superuser_conn, tenant_id, first, pool_id, quantity_per_unit=0, per_order=2)
    await _requirement(superuser_conn, tenant_id, second, pool_id, quantity_per_unit=0, per_order=2)
    order_id = await _draft_order_lines(superuser_conn, tenant_id, [(first, 1), (second, 1)])

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        holds = await capacity.reserve(conn, tenant_id, order_id)

    assert len(holds) == 1
    assert holds[0].quantity == 4

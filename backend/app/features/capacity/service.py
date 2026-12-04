"""32 slice C: the capacity kernel behind one hold lifecycle.

Every sellable thing is a pool: stock on a shelf, kitchen throughput, a fixed
slot, or a shared resource. Reserving writes ``held`` rows, committing marks
them ``committed``, and cancelling or declining releases them. The pool row is
locked in ascending id order during a reservation, so two concurrent orders for
the last unit or the last slot serialise and the loser gets ``sold_out`` or
``slot_taken`` instead of overbooking.

The module owns no HTTP surface. The orders service calls it inside the order
transaction; slice D's availability and slice F's tools read ``available``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import asyncpg

from app.shared import db

from .schemas import CapacityPool, CapacityRequirement, CapacitySnapshot, Hold, PendingHold

# The two idle windows, matching ``selling_modes.ORDERING_DEFAULTS``. Read from
# ``tenant_config.config.ordering.defaults`` at reservation time; these are only
# the fallback for a tenant that has not configured them.
_DEFAULT_HOLD_TTL_MINUTES = 15
_DEFAULT_OWNER_HOLD_TTL_MINUTES = 30

_ADJUSTMENT_REASONS = frozenset({"restock", "sale", "return", "correction", "owner_override"})
_ADJUSTMENT_ACTORS = frozenset({"owner", "system", "agent"})


class CapacityUnavailable(Exception):
    """A pool cannot satisfy the request. ``code`` is the stable reason.

    ``sold_out`` (stock or a sold-out flag), ``slot_taken`` (an interval pool),
    ``no_pool`` (a counted offering with no stock pool), ``time_required`` (an
    interval requirement with no order window), and ``order_not_found``.
    """

    def __init__(
        self,
        code: str,
        *,
        pool_id: UUID | str | None = None,
        alternatives: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.pool_id = pool_id
        self.alternatives = alternatives or []


def _hold_ttl(*, acceptance_mode: str, ordering_defaults: dict[str, Any]) -> timedelta:
    owner = acceptance_mode != "auto"
    key = "owner_hold_ttl_minutes" if owner else "hold_ttl_minutes"
    fallback = _DEFAULT_OWNER_HOLD_TTL_MINUTES if owner else _DEFAULT_HOLD_TTL_MINUTES
    value = ordering_defaults.get(key, fallback)
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        minutes = fallback
    return timedelta(minutes=max(minutes, 0))


async def ordering_defaults(conn: db.AppConnection, tenant_id: UUID | str) -> dict[str, Any]:
    raw = await conn.fetchval(
        "select config->'ordering' from tenant_config where tenant_id = $1", tenant_id
    )
    if raw is None:
        return {}
    ordering = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(ordering, dict):
        return {}
    defaults = ordering.get("defaults")
    return defaults if isinstance(defaults, dict) else {}


def _starts_token(starts_at: datetime | None) -> str:
    return starts_at.isoformat() if starts_at is not None else ""


def _key(
    order_id: UUID | str,
    order_line_id: UUID | str | None,
    pool_id: UUID | str,
    starts_at: datetime | None,
) -> str:
    line = "" if order_line_id is None else str(order_line_id)
    return f"{order_id}:{line}:{pool_id}:{_starts_token(starts_at)}"


def _add_pending(
    pending: dict[str, PendingHold],
    *,
    order_id: UUID | str,
    order_line_id: UUID | None,
    pool_id: UUID,
    quantity: int,
    starts_at: datetime | None,
    ends_at: datetime | None,
) -> None:
    key = _key(order_id, order_line_id, pool_id, starts_at)
    existing = pending.get(key)
    if existing is None:
        pending[key] = PendingHold(
            pool_id=pool_id,
            order_line_id=order_line_id,
            quantity=quantity,
            starts_at=starts_at,
            ends_at=ends_at,
            idempotency_key=key,
        )
    else:
        # Two different offerings can share one per-order pool; their
        # requirements sum under the shared key. Duplicate lines of the same
        # offering are deduped upstream by (offering_id, pool_id).
        pending[key] = PendingHold(
            pool_id=pool_id,
            order_line_id=order_line_id,
            quantity=existing.quantity + quantity,
            starts_at=starts_at,
            ends_at=ends_at,
            idempotency_key=key,
        )


async def requirements(
    conn: db.AppConnection, tenant_id: UUID | str, offering_id: UUID
) -> list[CapacityRequirement]:
    rows = await conn.fetch(
        """
        select r.pool_id, r.quantity_per_unit, r.per_order, p.kind
          from offering_capacity_requirements r
          join capacity_pools p
            on p.tenant_id = r.tenant_id and p.id = r.pool_id
         where r.tenant_id = $1 and r.offering_id = $2
        """,
        tenant_id,
        offering_id,
    )
    return [
        CapacityRequirement(
            pool_id=row["pool_id"],
            kind=str(row["kind"]),
            offering_id=offering_id,
            quantity_per_unit=int(row["quantity_per_unit"]),
            per_order=int(row["per_order"]),
        )
        for row in rows
    ]


async def _stock_available(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    pool_id: UUID,
    *,
    exclude_keys: list[str] | None = None,
) -> int:
    capacity = await conn.fetchval(
        "select capacity from capacity_pools where tenant_id = $1 and id = $2",
        tenant_id,
        pool_id,
    )
    adjustments = await conn.fetchval(
        """
        select coalesce(sum(delta), 0)::bigint from capacity_adjustments
         where tenant_id = $1 and pool_id = $2
        """,
        tenant_id,
        pool_id,
    )
    if exclude_keys:
        held = await conn.fetchval(
            """
            select coalesce(sum(quantity), 0)::bigint from capacity_holds
             where tenant_id = $1 and pool_id = $2 and state = 'held'
               and (expires_at is null or expires_at > now())
               and not (idempotency_key = any($3::text[]))
            """,
            tenant_id,
            pool_id,
            exclude_keys,
        )
    else:
        held = await conn.fetchval(
            """
            select coalesce(sum(quantity), 0)::bigint from capacity_holds
             where tenant_id = $1 and pool_id = $2 and state = 'held'
               and (expires_at is null or expires_at > now())
            """,
            tenant_id,
            pool_id,
        )
    return int(capacity) + int(adjustments) - int(held)


async def _interval_occupied(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    pool_id: UUID,
    starts_at: datetime,
    ends_at: datetime,
    *,
    exclude_keys: list[str] | None = None,
) -> int:
    if exclude_keys:
        held = await conn.fetchval(
            """
            select coalesce(sum(quantity), 0)::bigint from capacity_holds
             where tenant_id = $1 and pool_id = $2
               and (state = 'committed'
                    or (state = 'held' and (expires_at is null or expires_at > now())))
               and starts_at < $4 and ends_at > $3
               and not (idempotency_key = any($5::text[]))
            """,
            tenant_id,
            pool_id,
            starts_at,
            ends_at,
            exclude_keys,
        )
    else:
        held = await conn.fetchval(
            """
            select coalesce(sum(quantity), 0)::bigint from capacity_holds
             where tenant_id = $1 and pool_id = $2
               and (state = 'committed'
                    or (state = 'held' and (expires_at is null or expires_at > now())))
               and starts_at < $4 and ends_at > $3
            """,
            tenant_id,
            pool_id,
            starts_at,
            ends_at,
        )
    return int(held)


async def expire_holds(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    now: datetime | None = None,
) -> int:
    """Mark held rows past their TTL as expired.

    Owner cleanup, not the read path: availability filters expired held rows on
    every sum and never writes. This sweep runs on reserve (the owner path).

    ponytail: runs on every reserve and is unthrottled, modelled on D45.
    Small-business hold volume is tiny; if a busy tenant makes the update hot,
    throttle it per tenant like ``maybe_auto_resolve``.
    """
    moment = now or datetime.now(UTC)
    rows = await conn.fetch(
        """
        update capacity_holds set state = 'expired'
         where tenant_id = $1 and state = 'held'
           and expires_at is not null and expires_at < $2
        returning id
        """,
        tenant_id,
        moment,
    )
    return len(rows)


async def reserve(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    order_id: UUID | str,
    now: datetime | None = None,
    *,
    only_interval: bool = False,
) -> list[Hold]:
    """Reserve capacity for every line of an order. Idempotent on the hold key.

    The caller supplies the transaction: a rejection leaves the order to roll
    back with it, so no capacity and no order can survive alone.

    ``only_interval`` reserves just the slot/resource/throughput requirements.
    The reschedule path uses it so moving a booking never touches the stock
    holds that confirmation already committed.
    """
    moment = now or datetime.now(UTC)
    await expire_holds(conn, tenant_id, moment)

    order = await conn.fetchrow(
        "select acceptance_mode, starts_at, ends_at from orders where tenant_id = $1 and id = $2",
        tenant_id,
        order_id,
    )
    if order is None:
        raise CapacityUnavailable("order_not_found")
    starts_at: datetime | None = order["starts_at"]
    ends_at: datetime | None = order["ends_at"]
    defaults = await ordering_defaults(conn, tenant_id)
    ttl = _hold_ttl(acceptance_mode=str(order["acceptance_mode"]), ordering_defaults=defaults)
    expires_at = moment + ttl

    lines = await conn.fetch(
        """
        select ol.id, ol.quantity, ol.offering_id, o.stock_mode, o.sold_out,
               o.buffer_before_minutes, o.buffer_after_minutes
          from order_lines ol
          left join offerings o
            on o.tenant_id = ol.tenant_id and o.id = ol.offering_id
         where ol.tenant_id = $1 and ol.order_id = $2
         order by ol.created_at, ol.id
        """,
        tenant_id,
        order_id,
    )

    pending: dict[str, PendingHold] = {}
    per_order_seen: set[tuple[UUID, UUID]] = set()
    for line in lines:
        offering_id = line["offering_id"]
        if offering_id is None:
            continue
        stock_mode = str(line["stock_mode"] or "none")
        offering_requirements = await requirements(conn, tenant_id, offering_id)
        if only_interval:
            offering_requirements = [r for r in offering_requirements if r.kind != "stock"]
        stock_requirements = [r for r in offering_requirements if r.kind == "stock"]
        interval_requirements = [r for r in offering_requirements if r.kind != "stock"]

        if not only_interval and stock_mode == "flag" and bool(line["sold_out"]):
            raise CapacityUnavailable("sold_out")
        if not only_interval and stock_mode == "counted":
            if not stock_requirements:
                raise CapacityUnavailable("no_pool")
            for requirement in stock_requirements:
                _add_requirement_holds(
                    pending,
                    order_id=order_id,
                    line_id=line["id"],
                    line_quantity=int(line["quantity"]),
                    requirement=requirement,
                    starts_at=starts_at,
                    ends_at=ends_at,
                    per_order_seen=per_order_seen,
                )

        if interval_requirements:
            if starts_at is None or ends_at is None:
                raise CapacityUnavailable("time_required", pool_id=interval_requirements[0].pool_id)
            # A per-unit interval hold protects the offering's buffers as well as
            # its service window, so it matches the buffered window availability
            # checks. A per-order requirement is throughput, not a service
            # interval, and keeps the order's raw window.
            buffer_before = int(line["buffer_before_minutes"] or 0)
            buffer_after = int(line["buffer_after_minutes"] or 0)
            buffered_starts_at = starts_at - timedelta(minutes=buffer_before)
            buffered_ends_at = ends_at + timedelta(minutes=buffer_after)
            for requirement in interval_requirements:
                _add_requirement_holds(
                    pending,
                    order_id=order_id,
                    line_id=line["id"],
                    line_quantity=int(line["quantity"]),
                    requirement=requirement,
                    starts_at=buffered_starts_at,
                    ends_at=buffered_ends_at,
                    per_order_starts_at=starts_at,
                    per_order_ends_at=ends_at,
                    per_order_seen=per_order_seen,
                )

    if not pending:
        return []

    pool_ids = sorted({hold.pool_id for hold in pending.values()})
    pool_rows = await conn.fetch(
        """
        select id, kind, capacity from capacity_pools
         where tenant_id = $1 and id = any($2::uuid[])
         order by id
         for update
        """,
        tenant_id,
        pool_ids,
    )
    pools = {
        row["id"]: CapacityPool(id=row["id"], kind=str(row["kind"]), capacity=int(row["capacity"]))
        for row in pool_rows
    }

    keys = list(pending)
    for pool_id in pool_ids:
        pool = pools.get(pool_id)
        if pool is None:
            raise CapacityUnavailable("no_pool", pool_id=pool_id)
        requested = sum(h.quantity for h in pending.values() if h.pool_id == pool_id)
        if pool.kind == "stock":
            free = await _stock_available(conn, tenant_id, pool_id, exclude_keys=keys)
            if free < requested:
                raise CapacityUnavailable("sold_out", pool_id=pool_id)
        else:
            # Every interval hold for this order shares the order's window.
            candidate = next(h for h in pending.values() if h.pool_id == pool_id)
            if candidate.starts_at is None or candidate.ends_at is None:
                raise CapacityUnavailable("time_required", pool_id=pool_id)
            occupied = await _interval_occupied(
                conn,
                tenant_id,
                pool_id,
                candidate.starts_at,
                candidate.ends_at,
                exclude_keys=keys,
            )
            if occupied + requested > pool.capacity:
                raise CapacityUnavailable("slot_taken", pool_id=pool_id)

    for hold in pending.values():
        await conn.execute(
            """
            insert into capacity_holds (
              tenant_id, order_id, order_line_id, pool_id, quantity,
              starts_at, ends_at, state, expires_at, idempotency_key
            ) values ($1, $2, $3, $4, $5, $6, $7, 'held', $8, $9)
            on conflict (tenant_id, idempotency_key) do nothing
            """,
            tenant_id,
            order_id,
            hold.order_line_id,
            hold.pool_id,
            hold.quantity,
            hold.starts_at,
            hold.ends_at,
            expires_at,
            hold.idempotency_key,
        )

    rows = await conn.fetch(
        """
        select id, pool_id, order_line_id, quantity, state, starts_at, ends_at,
               expires_at, idempotency_key
          from capacity_holds
         where tenant_id = $1 and order_id = $2
           and idempotency_key = any($3::text[])
        """,
        tenant_id,
        order_id,
        keys,
    )
    return [_hold(row) for row in rows]


def _add_requirement_holds(
    pending: dict[str, PendingHold],
    *,
    order_id: UUID | str,
    line_id: UUID,
    line_quantity: int,
    requirement: CapacityRequirement,
    starts_at: datetime | None,
    ends_at: datetime | None,
    per_order_seen: set[tuple[UUID, UUID]],
    per_order_starts_at: datetime | None = None,
    per_order_ends_at: datetime | None = None,
) -> None:
    if requirement.quantity_per_unit > 0:
        _add_pending(
            pending,
            order_id=order_id,
            order_line_id=line_id,
            pool_id=requirement.pool_id,
            quantity=line_quantity * requirement.quantity_per_unit,
            starts_at=starts_at,
            ends_at=ends_at,
        )
    if requirement.per_order > 0:
        marker = (requirement.offering_id, requirement.pool_id)
        if marker in per_order_seen:
            # A second line of the same offering does not charge the per-order
            # requirement twice; two different offerings still each add theirs.
            return
        per_order_seen.add(marker)
        _add_pending(
            pending,
            order_id=order_id,
            order_line_id=None,
            pool_id=requirement.pool_id,
            quantity=requirement.per_order,
            starts_at=per_order_starts_at if per_order_starts_at is not None else starts_at,
            ends_at=per_order_ends_at if per_order_ends_at is not None else ends_at,
        )


async def reschedule_intervals(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    order_id: UUID | str,
    starts_at: datetime,
    ends_at: datetime,
    now: datetime | None = None,
) -> list[Hold]:
    """Move an order's interval holds to a new window, leaving stock untouched.

    The caller owns the transaction: a failed reservation here rolls the
    release and the window update back with it, restoring the old slot. Only
    ``slot``, ``resource``, and ``throughput`` holds move - a confirmed order's
    stock holds stay exactly where confirmation put them.
    """
    state = await conn.fetchval(
        "select state from orders where tenant_id = $1 and id = $2 for update",
        tenant_id,
        order_id,
    )
    if state is None:
        raise CapacityUnavailable("order_not_found")

    await conn.execute(
        """
        with target as (
          select h.id
            from capacity_holds h
            join capacity_pools p
              on p.tenant_id = h.tenant_id and p.id = h.pool_id
           where h.tenant_id = $1 and h.order_id = $2
             and p.kind <> 'stock'
             and h.state in ('held', 'committed')
           for update of h
        )
        update capacity_holds h set state = 'released'
          from target where h.id = target.id
        """,
        tenant_id,
        order_id,
    )
    await conn.execute(
        "update orders set starts_at = $3, ends_at = $4, time_mode = 'slot' "
        "where tenant_id = $1 and id = $2",
        tenant_id,
        order_id,
        starts_at,
        ends_at,
    )

    holds = await reserve(conn, tenant_id, order_id, now=now, only_interval=True)
    if str(state) == "confirmed":
        # The order is already confirmed, so the new interval hold must not
        # expire like a draft's hold. commit() only touches held rows, and its
        # stock adjustment branch cannot fire here (the stock holds are already
        # committed).
        await commit(conn, tenant_id, order_id)
    return holds


def _hold(row: asyncpg.Record) -> Hold:
    return Hold(
        id=row["id"],
        pool_id=row["pool_id"],
        order_line_id=row["order_line_id"],
        quantity=int(row["quantity"]),
        state=str(row["state"]),
        starts_at=row["starts_at"],
        ends_at=row["ends_at"],
        expires_at=row["expires_at"],
        idempotency_key=str(row["idempotency_key"]),
    )


async def confirm(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    order_id: UUID | str,
    now: datetime | None = None,
) -> int:
    """Re-check capacity, revive expired holds, and commit the order.

    Confirmation is the second time capacity is checked: the draft may have sat
    in the chat past its hold TTL, and the pool may have been taken by someone
    else in the meantime. ``reserve`` re-validates every pool under the existing
    locks and inserts any hold the order is missing; its own expired rows are
    excluded from the check and the insert leaves them alone (they conflict on
    the hold key), so they are revived explicitly afterwards. Reviving and
    extending happen after the check, in the same transaction, so a pool that
    is genuinely full rejects the confirmation instead of reviving a stale hold.
    """
    moment = now or datetime.now(UTC)
    await reserve(conn, tenant_id, order_id, now=moment)

    acceptance = await conn.fetchval(
        "select acceptance_mode from orders where tenant_id = $1 and id = $2",
        tenant_id,
        order_id,
    )
    if acceptance is None:
        raise CapacityUnavailable("order_not_found")
    defaults = await ordering_defaults(conn, tenant_id)
    expires_at = moment + _hold_ttl(acceptance_mode=str(acceptance), ordering_defaults=defaults)

    await conn.execute(
        """
        update capacity_holds set state = 'held', expires_at = $3
         where tenant_id = $1 and order_id = $2 and state = 'expired'
        """,
        tenant_id,
        order_id,
        expires_at,
    )
    await conn.execute(
        """
        update capacity_holds set expires_at = $3
         where tenant_id = $1 and order_id = $2 and state = 'held'
        """,
        tenant_id,
        order_id,
        expires_at,
    )
    return await commit(conn, tenant_id, order_id)


async def commit(conn: db.AppConnection, tenant_id: UUID | str, order_id: UUID | str) -> int:
    """held -> committed; stock gets one ``sale`` adjustment per hold."""
    rows = await conn.fetch(
        """
        with held as (
          select h.id, h.pool_id, h.quantity, p.kind
            from capacity_holds h
            join capacity_pools p
              on p.tenant_id = h.tenant_id and p.id = h.pool_id
           where h.tenant_id = $1 and h.order_id = $2 and h.state = 'held'
           for update of h
        ), moved as (
          update capacity_holds h set state = 'committed'
            from held
           where h.id = held.id
          returning h.id, held.pool_id, held.quantity, held.kind
        )
        select * from moved
        """,
        tenant_id,
        order_id,
    )
    for row in rows:
        if str(row["kind"]) != "stock":
            continue
        await conn.execute(
            """
            insert into capacity_adjustments
              (tenant_id, pool_id, delta, reason, order_id, actor, note)
            values ($1, $2, $3, 'sale', $4, 'system', '')
            """,
            tenant_id,
            row["pool_id"],
            -int(row["quantity"]),
            order_id,
        )
    return len(rows)


async def release(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    order_id: UUID | str,
    reason: str = "cancelled",
) -> int:
    """held -> released with no adjustment; committed -> released + stock return."""
    held = await conn.fetch(
        """
        update capacity_holds set state = 'released'
         where tenant_id = $1 and order_id = $2 and state = 'held'
        returning id
        """,
        tenant_id,
        order_id,
    )
    committed = await conn.fetch(
        """
        with target as (
          select h.id, h.pool_id, h.quantity, p.kind
            from capacity_holds h
            join capacity_pools p
              on p.tenant_id = h.tenant_id and p.id = h.pool_id
           where h.tenant_id = $1 and h.order_id = $2 and h.state = 'committed'
           for update of h
        ), moved as (
          update capacity_holds h set state = 'released'
            from target
           where h.id = target.id
          returning h.id, target.pool_id, target.quantity, target.kind
        )
        select * from moved
        """,
        tenant_id,
        order_id,
    )
    for row in committed:
        if str(row["kind"]) != "stock":
            continue
        await conn.execute(
            """
            insert into capacity_adjustments
              (tenant_id, pool_id, delta, reason, order_id, actor, note)
            values ($1, $2, $3, 'return', $4, 'system', $5)
            """,
            tenant_id,
            row["pool_id"],
            int(row["quantity"]),
            order_id,
            reason,
        )
    return len(held) + len(committed)


async def available(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    pool_id: UUID | str,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
) -> CapacitySnapshot:
    """The one capacity read: free stock, or free quantity for a window.

    A read never writes: expired held rows are filtered out of the sums, so the
    same call is safe under a customer role. The owner's ``expire_holds`` sweep
    is cleanup, not correctness. Interval pools without a window report the
    baseline capacity; callers choosing a slot always pass one (slice D).
    """
    row = await conn.fetchrow(
        "select id, kind, capacity from capacity_pools where tenant_id = $1 and id = $2",
        tenant_id,
        pool_id,
    )
    if row is None:
        raise CapacityUnavailable("no_pool", pool_id=pool_id)
    pool = CapacityPool(id=row["id"], kind=str(row["kind"]), capacity=int(row["capacity"]))
    if pool.kind == "stock":
        free = await _stock_available(conn, tenant_id, pool.id)
    elif starts_at is not None and ends_at is not None:
        occupied = await _interval_occupied(conn, tenant_id, pool.id, starts_at, ends_at)
        free = pool.capacity - occupied
    else:
        free = pool.capacity
    return CapacitySnapshot(pool_id=pool.id, kind=pool.kind, capacity=pool.capacity, available=free)


async def adjust(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    pool_id: UUID | str,
    delta: int,
    reason: str,
    actor: str = "owner",
    note: str = "",
    order_id: UUID | str | None = None,
) -> dict[str, Any]:
    """Write one stock adjustment. No availability check: an owner override can
    deliberately overbook, and the ledger records why."""
    if reason not in _ADJUSTMENT_REASONS:
        raise ValueError(f"unknown adjustment reason {reason!r}")
    if actor not in _ADJUSTMENT_ACTORS:
        raise ValueError(f"unknown adjustment actor {actor!r}")
    row = await conn.fetchrow(
        """
        insert into capacity_adjustments
          (tenant_id, pool_id, delta, reason, order_id, actor, note)
        values ($1, $2, $3, $4, $5, $6, $7)
        returning id, pool_id, delta, reason, order_id, actor, note, created_at
        """,
        tenant_id,
        pool_id,
        delta,
        reason,
        order_id,
        actor,
        note,
    )
    return dict(row) if row is not None else {}

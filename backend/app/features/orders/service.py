"""Orders persistence and the one place the Order state machine is written.

Money enters only through :func:`app.pricing.engine.compute_quote`; callers pass
offering ids and quantities. The order row is inserted as ``draft``, its lines
are copied from the engine's ``line_items``, and acceptance then moves it to
``confirmed`` (auto) or ``pending_owner`` in the same transaction.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

import asyncpg

from app.features.capacity import service as capacity_service
from app.features.payments import service as payments_service
from app.pricing.engine import EngineQuote, Selection, SelectionError, compute_quote
from app.shared import db

from . import ref


class OrderError(Exception):
    """Base class for domain failures the controller maps to HTTP."""


class OrderValidationError(OrderError):
    """The request cannot be turned into an order (unknown/inactive offering)."""


class OrderNotFound(OrderError):
    """No order with this id for this tenant."""


class InvalidOrderTransition(OrderError):
    """The requested action is not legal from the order's current state."""


@dataclass(frozen=True)
class OrderLineInput:
    offering_id: UUID | str
    quantity: int


_ORDER_COLUMNS = """
    id, ref_code, kind, status, state, customer_ref, conversation_id, lead_id,
    quote_id, fulfillment_mode, time_mode, promise_at, starts_at, ends_at,
    timezone, acceptance_mode, total_cents, payment_state, details, created_at,
    updated_at, accepted_at, confirmed_at, completed_at, cancelled_at
"""

_LINE_COLUMNS = """
    id, offering_id, name_snapshot, quantity, unit_price_cents,
    line_total_cents, line_state, modifiers, notes
"""

# The canonical machine from the ticket. Cancellation/expiry are the two edges
# allowed from every non-terminal state (handled by the table below).
_ORDER_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"confirmed", "pending_owner", "quoted", "cancelled", "expired"},
    "quoted": {"confirmed", "pending_owner", "declined", "cancelled", "expired"},
    "pending_owner": {"confirmed", "declined", "cancelled", "expired"},
    "confirmed": {"in_progress", "cancelled", "expired", "no_show"},
    "in_progress": {"ready", "cancelled", "expired"},
    "ready": {"fulfilled", "cancelled", "expired"},
    "fulfilled": {"completed", "cancelled", "expired"},
    "completed": set(),
    "cancelled": set(),
    "declined": set(),
    "expired": set(),
    "no_show": set(),
}

_ACTIONS = {
    "accept": "confirmed",
    "decline": "declined",
    "ready": "ready",
    "fulfill": "fulfilled",
    "complete": "completed",
    "cancel": "cancelled",
    "no_show": "no_show",
}

_FULFILLMENT_MODES = {
    "in_house",
    "pickup",
    "delivery",
    "onsite",
    "remote",
    "digital",
    "shipping",
}
_TIME_MODES = {"none", "asap", "slot", "window", "scheduled"}

_STATUS_LABELS = {
    "draft": "Draft",
    "quoted": "Quoted",
    "pending_owner": "Pending approval",
    "confirmed": "Confirmed",
    "in_progress": "In progress",
    "ready": "Ready",
    "fulfilled": "Fulfilled",
    "completed": "Completed",
    "cancelled": "Cancelled",
    "declined": "Declined",
    "expired": "Expired",
    "no_show": "No show",
}


def _status_for(state: str) -> str:
    return _STATUS_LABELS.get(state, state.replace("_", " ").title())


def _json(value: Any, default: Any) -> Any:
    if isinstance(value, str):
        return json.loads(value)
    return value if value is not None else default


def _order_row(row: asyncpg.Record) -> dict[str, Any]:
    data = dict(row)
    data["details"] = _json(data.get("details"), {})
    return data


def _line_row(row: asyncpg.Record) -> dict[str, Any]:
    data = dict(row)
    data["modifiers"] = _json(data.get("modifiers"), {})
    return data


async def list_orders(
    *,
    tenant_id: UUID | str,
    state: str | None = None,
    from_: datetime | None = None,
    to: datetime | None = None,
    limit: int = 50,
    role: str = "tenant_admin",
) -> list[dict[str, Any]]:
    clauses = ["tenant_id = $1"]
    params: list[Any] = [tenant_id]
    if state is not None:
        params.append(state)
        clauses.append(f"state = ${len(params)}")
    if from_ is not None:
        params.append(from_)
        clauses.append(f"created_at >= ${len(params)}")
    if to is not None:
        params.append(to)
        clauses.append(f"created_at <= ${len(params)}")
    params.append(limit)

    async with db.tenant_context(tenant_id, role) as conn:
        rows = await conn.fetch(
            f"select {_ORDER_COLUMNS} from orders where {' and '.join(clauses)} "
            f"order by created_at desc limit ${len(params)}",
            *params,
        )
    return [_order_row(row) for row in rows]


async def get_order(
    *, tenant_id: UUID | str, order_id: UUID | str, role: str = "tenant_admin"
) -> dict[str, Any] | None:
    async with db.tenant_context(tenant_id, role) as conn:
        return await _fetch_order(conn, tenant_id, order_id)


async def list_schedule(
    *,
    tenant_id: UUID | str,
    from_: datetime,
    to: datetime,
    role: str = "tenant_admin",
    limit: int = 200,
) -> list[dict[str, Any]]:
    """Time-based commitments for the calendar projection.

    An order appears when ``coalesce(starts_at, promise_at)`` falls in the
    window, or when its booked window overlaps it (a window order that started
    before ``from_`` but runs into the range). Terminal failures (cancelled,
    declined, expired) are absent; a no-show stays because the slot was still
    consumed. The list is capped at 200 rows, which is more than seven days of a
    small business's diary.
    """
    bounded = min(max(limit, 1), 200)
    async with db.tenant_context(tenant_id, role) as conn:
        rows = await conn.fetch(
            f"""
            select {_ORDER_COLUMNS}
              from orders
             where tenant_id = $1
               and (
                 (coalesce(starts_at, promise_at) >= $2
                  and coalesce(starts_at, promise_at) < $3)
                 or (starts_at < $3 and ends_at > $2)
               )
               and state not in ('cancelled', 'declined', 'expired')
             order by coalesce(starts_at, promise_at) asc
             limit $4
            """,
            tenant_id,
            from_,
            to,
            bounded,
        )
    return [_order_row(row) for row in rows]


async def create_order(
    *,
    tenant_id: UUID | str,
    lines: list[OrderLineInput],
    conversation_id: UUID | str | None = None,
    customer_ref: str | None = None,
    fulfillment_mode: str | None = None,
    time_mode: str | None = None,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
    timezone: str | None = None,
    acceptance: str = "auto",
    role: str = "tenant_admin",
) -> dict[str, Any]:
    if not lines:
        raise OrderValidationError("an order needs at least one line")
    if acceptance not in {"auto", "owner", "deposit"}:
        raise OrderValidationError(f"unknown acceptance mode {acceptance!r}")
    if fulfillment_mode is not None and fulfillment_mode not in _FULFILLMENT_MODES:
        raise OrderValidationError(f"unknown fulfillment mode {fulfillment_mode!r}")
    if time_mode is not None and time_mode not in _TIME_MODES:
        raise OrderValidationError(f"unknown time mode {time_mode!r}")

    selections = [
        Selection(kind="item", code_or_id=str(line.offering_id), quantity=line.quantity)
        for line in lines
    ]

    async with db.tenant_context(tenant_id, role) as conn:
        try:
            quote = await compute_quote(conn, UUID(str(tenant_id)), selections)
        except SelectionError as exc:
            raise OrderValidationError(str(exc)) from exc

        final_state = "confirmed" if acceptance == "auto" else "pending_owner"
        for attempt in range(ref.MAX_ATTEMPTS):
            ref_code = ref.order_ref()
            try:
                # A savepoint per attempt: a reference collision rolls back just
                # this candidate without aborting the tenant transaction.
                async with conn.transaction():
                    order_id = await conn.fetchval(
                        """
                        insert into orders (
                          tenant_id, ref_code, kind, customer_ref, status, state,
                          conversation_id, fulfillment_mode, time_mode, starts_at,
                          ends_at, timezone, acceptance_mode, total_cents,
                          payment_state
                        ) values (
                          $1, $2, 'order', $3, $4, 'draft', $5, $6, $7, $8, $9,
                          $10, $11, $12, 'unpaid'
                        )
                        returning id
                        """,
                        tenant_id,
                        ref_code,
                        customer_ref,
                        _status_for("draft"),
                        conversation_id,
                        fulfillment_mode,
                        time_mode,
                        starts_at,
                        ends_at,
                        timezone,
                        acceptance,
                        quote.total_cents,
                    )
                    await _insert_lines(conn, tenant_id, order_id, lines, quote)
                    # Reserve before acceptance moves the order forward: a
                    # capacity rejection rolls the order back with the
                    # savepoint (never retried as a reference collision).
                    await capacity_service.reserve(conn, tenant_id, order_id)
                    await _move(conn, tenant_id, order_id, final_state)
                created = await _fetch_order(conn, tenant_id, order_id)
                if created is None:
                    raise OrderNotFound("order not found after creation")
                return created
            except asyncpg.UniqueViolationError as exc:
                if exc.constraint_name != "orders_tenant_id_ref_code_key":
                    raise
                if attempt == ref.MAX_ATTEMPTS - 1:
                    raise OrderValidationError(
                        "could not allocate a unique order reference"
                    ) from exc

    raise AssertionError("unreachable")


def _line_rows(
    lines: list[OrderLineInput], quote: EngineQuote
) -> list[tuple[UUID, str, int, int, int]]:
    """The insert payload for a quote and the lines that produced it."""
    return [
        (
            UUID(str(line.offering_id)),
            item.label,
            item.quantity,
            item.unit_amount_cents,
            item.line_total_cents,
        )
        for line, item in zip(lines, quote.line_items, strict=True)
    ]


async def _insert_lines(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    order_id: UUID | str,
    lines: list[OrderLineInput],
    quote: EngineQuote,
) -> None:
    for offering_id, label, quantity, unit_price_cents, line_total_cents in _line_rows(
        lines, quote
    ):
        await conn.execute(
            """
            insert into order_lines (
              tenant_id, order_id, offering_id, name_snapshot,
              quantity, unit_price_cents, line_total_cents
            ) values ($1, $2, $3, $4, $5, $6, $7)
            """,
            tenant_id,
            order_id,
            offering_id,
            label,
            quantity,
            unit_price_cents,
            line_total_cents,
        )


async def update_draft(
    *,
    tenant_id: UUID | str,
    order_id: UUID | str,
    conversation_id: UUID | str,
    lines: list[OrderLineInput],
) -> dict[str, Any]:
    """Replace a draft's lines, keep its reference, and reprice it server-side.

    One transaction: the old holds are released, the lines and total are
    replaced, and the new holds are reserved. A rejection on the new lines
    rolls every step back, so the draft keeps the basket it had.
    """
    if not lines:
        raise OrderValidationError("an order needs at least one line")

    selections = [
        Selection(kind="item", code_or_id=str(line.offering_id), quantity=line.quantity)
        for line in lines
    ]

    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                "select state, conversation_id from orders "
                "where tenant_id = $1 and id = $2 for update",
                tenant_id,
                order_id,
            )
            if row is None or str(row["conversation_id"]) != str(conversation_id):
                raise OrderNotFound("order not found")
            if str(row["state"]) != "draft":
                raise InvalidOrderTransition(f"cannot update an order in state {row['state']}")

            try:
                quote = await compute_quote(conn, UUID(str(tenant_id)), selections)
            except SelectionError as exc:
                raise OrderValidationError(str(exc)) from exc

            await capacity_service.release(conn, tenant_id, order_id, "revision")
            await conn.execute(
                "delete from order_lines where tenant_id = $1 and order_id = $2",
                tenant_id,
                order_id,
            )
            await _insert_lines(conn, tenant_id, order_id, lines, quote)
            await conn.execute(
                "update orders set total_cents = $3 where tenant_id = $1 and id = $2",
                tenant_id,
                order_id,
                quote.total_cents,
            )
            await capacity_service.reserve(conn, tenant_id, order_id)
            result = await _fetch_order(conn, tenant_id, order_id)

    if result is None:
        raise OrderNotFound("order not found")
    return result


async def confirm(
    *,
    tenant_id: UUID | str,
    order_id: UUID | str,
    conversation_id: UUID | str,
) -> dict[str, Any]:
    """Move a draft or quoted order to confirmed and commit its holds.

    The caller has already checked that the customer said yes; this function
    owns only the state machine. Any other state is rejected rather than
    silently accepted, so a second confirmation cannot rewrite history.
    """
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                "select state, conversation_id from orders "
                "where tenant_id = $1 and id = $2 for update",
                tenant_id,
                order_id,
            )
            if row is None or str(row["conversation_id"]) != str(conversation_id):
                raise OrderNotFound("order not found")
            if str(row["state"]) not in {"draft", "quoted"}:
                raise InvalidOrderTransition(f"cannot confirm an order in state {row['state']}")
            await _move(conn, tenant_id, order_id, "confirmed")
            result = await _fetch_order(conn, tenant_id, order_id)

    if result is None:
        raise OrderNotFound("order not found")
    return result


async def reschedule(
    *,
    tenant_id: UUID | str,
    order_id: UUID | str,
    conversation_id: UUID | str,
    starts_at: datetime,
    ends_at: datetime,
) -> dict[str, Any]:
    """Move a draft or confirmed order's interval holds to a new slot.

    The capacity call releases only interval holds and re-reserves them inside
    this transaction, so a failed new slot restores the old one and a
    confirmed order's stock holds are never re-reserved.
    """
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                "select state, conversation_id from orders "
                "where tenant_id = $1 and id = $2 for update",
                tenant_id,
                order_id,
            )
            if row is None or str(row["conversation_id"]) != str(conversation_id):
                raise OrderNotFound("order not found")
            if str(row["state"]) not in {"draft", "confirmed"}:
                raise InvalidOrderTransition(f"cannot reschedule an order in state {row['state']}")
            await capacity_service.reschedule_intervals(
                conn, tenant_id, order_id, starts_at, ends_at
            )
            result = await _fetch_order(conn, tenant_id, order_id)

    if result is None:
        raise OrderNotFound("order not found")
    return result


async def apply_action(
    *,
    tenant_id: UUID | str,
    order_id: UUID | str,
    action: str,
    role: str = "tenant_admin",
) -> dict[str, Any]:
    target = _ACTIONS.get(action)
    if target is None:
        raise ValueError(f"unknown order action {action!r}")

    async with db.tenant_context(tenant_id, role) as conn:
        row = await conn.fetchrow(
            "select state from orders where tenant_id = $1 and id = $2 for update",
            tenant_id,
            order_id,
        )
        if row is None:
            raise OrderNotFound("order not found")
        state = str(row["state"])

        # The state write and the capacity transition commit together.
        async with conn.transaction():
            if action == "accept":
                if state not in {"pending_owner", "quoted"}:
                    raise InvalidOrderTransition(f"cannot accept an order in state {state}")
                await _move(conn, tenant_id, order_id, "confirmed", accepted=True)
            elif action == "ready" and state == "confirmed":
                # The board has no separate "start" tap; preparing then ready is
                # one action made of two legal edges from the machine, committed
                # together.
                await _move(conn, tenant_id, order_id, "in_progress")
                await _move(conn, tenant_id, order_id, "ready")
            else:
                await _move(conn, tenant_id, order_id, target)

        result = await _fetch_order(conn, tenant_id, order_id)
    if result is None:
        raise OrderNotFound("order not found")
    return result


async def _move(
    conn: db.AppConnection,
    tenant_id: UUID | str,
    order_id: UUID | str,
    target: str,
    *,
    accepted: bool = False,
) -> None:
    current = await conn.fetchval(
        "select state from orders where tenant_id = $1 and id = $2", tenant_id, order_id
    )
    if current is None:
        raise OrderNotFound("order not found")
    current = str(current)
    if target not in _ORDER_TRANSITIONS.get(current, set()):
        raise InvalidOrderTransition(f"cannot move order from {current} to {target}")

    sets = ["state = $3", "status = $4"]
    if target == "confirmed":
        sets.append("confirmed_at = coalesce(confirmed_at, now())")
    if target == "completed":
        sets.append("completed_at = now()")
    if target in {"cancelled", "declined", "expired"}:
        sets.append("cancelled_at = coalesce(cancelled_at, now())")
    if accepted:
        sets.append("accepted_at = now()")

    updated = await conn.fetchval(
        f"update orders set {', '.join(sets)} "
        "where tenant_id = $1 and id = $2 and state = $5 returning id",
        tenant_id,
        order_id,
        target,
        _status_for(target),
        current,
    )
    if updated is None:
        raise InvalidOrderTransition(f"order changed while moving from {current} to {target}")

    if target == "confirmed":
        # Confirmation re-checks capacity: the draft's holds may have expired
        # and the pool may be gone. A rejection here rolls the state move back.
        await capacity_service.confirm(conn, tenant_id, order_id)
        # The ledger opens in the same transaction as confirmation: a failure
        # here rolls the state move, the capacity commit, and the payment rows
        # back together.
        await payments_service.create_for_order(conn, tenant_id, order_id)
    elif target in {"cancelled", "declined", "expired"}:
        # no_show deliberately keeps a committed slot; only these three edges
        # stop counting.
        await capacity_service.release(conn, tenant_id, order_id, target)


async def _fetch_order(
    conn: db.AppConnection, tenant_id: UUID | str, order_id: UUID | str
) -> dict[str, Any] | None:
    row = await conn.fetchrow(
        f"select {_ORDER_COLUMNS} from orders where tenant_id = $1 and id = $2",
        tenant_id,
        order_id,
    )
    if row is None:
        return None
    order = _order_row(row)
    lines = await conn.fetch(
        f"select {_LINE_COLUMNS} from order_lines "
        "where tenant_id = $1 and order_id = $2 order by created_at, id",
        tenant_id,
        order_id,
    )
    order["lines"] = [_line_row(line) for line in lines]
    order["payments"] = await payments_service.fetch_for_order(conn, tenant_id, order_id)
    return order

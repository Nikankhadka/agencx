"""Ticket 32 slice E: the payments ledger.

Cash, bank, and terminal payments are ledger rows. The order's
``payment_state`` is a cached projection: every write below recomputes it from
the rows themselves, so the ledger stays the source of truth. Every writer locks
the order row before any payment row, and `settle_order` locks an order's rows in
ascending id order, so per-order writes serialize with no deadlock path. No card
data is stored and no language model produces an amount.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

import asyncpg

from app.features.capacity import service as capacity_service
from app.shared import db

PAYMENT_KINDS = frozenset({"deposit", "balance", "full", "refund"})
PAYMENT_STATES = frozenset({"due", "processing", "paid", "failed", "refunded"})
OPEN_STATES = frozenset({"due", "processing"})

_PAYMENT_COLUMNS = """
    p.id, p.order_id, o.ref_code as order_ref, p.quote_id, p.kind,
    p.amount_cents, p.currency, p.state, p.provider, p.provider_ref, p.paid_at,
    p.created_at, p.updated_at
"""


class PaymentError(Exception):
    """Base class for domain failures the API maps to HTTP."""


class PaymentNotFound(PaymentError):
    """No payment with this id for this tenant."""


class PaymentOrderNotFound(PaymentError):
    """No order with this id for this tenant."""


class PaymentConflict(PaymentError):
    """The ledger cannot perform the requested action (409)."""


def _payment_row(row: asyncpg.Record) -> dict[str, Any]:
    return dict(row)


def _deposit_bps(defaults: dict[str, Any]) -> int:
    try:
        bps = int(defaults.get("deposit_bps", 0))
    except (TypeError, ValueError):
        return 0
    return min(max(bps, 0), 10000)


async def _fetch_payment(
    conn: db.AppConnection, tenant_id: UUID | str, payment_id: UUID | str
) -> dict[str, Any] | None:
    row = await conn.fetchrow(
        f"""
        select {_PAYMENT_COLUMNS}
          from payments p
          join orders o on o.tenant_id = p.tenant_id and o.id = p.order_id
         where p.tenant_id = $1 and p.id = $2
        """,
        tenant_id,
        payment_id,
    )
    return None if row is None else _payment_row(row)


async def fetch_for_order(
    conn: db.AppConnection, tenant_id: UUID | str, order_id: UUID | str
) -> list[dict[str, Any]]:
    """Ledger rows for one order, oldest first (the order detail's payments)."""
    rows = await conn.fetch(
        f"""
        select {_PAYMENT_COLUMNS}
          from payments p
          join orders o on o.tenant_id = p.tenant_id and o.id = p.order_id
         where p.tenant_id = $1 and p.order_id = $2
         order by p.created_at, p.id
        """,
        tenant_id,
        order_id,
    )
    return [_payment_row(row) for row in rows]


async def _insert_payment(
    conn: db.AppConnection,
    *,
    tenant_id: UUID | str,
    order_id: UUID | str,
    quote_id: UUID | str | None,
    kind: str,
    amount_cents: int,
    state: str,
    paid_at: bool = False,
    provider_ref: str | None = None,
) -> UUID:
    payment_id: UUID = await conn.fetchval(
        """
        insert into payments (
          tenant_id, order_id, quote_id, kind, amount_cents, state,
          provider, provider_ref, paid_at
        ) values (
          $1, $2, $3, $4, $5, $6, 'ledger', $7,
          case when $8 then now() else null end
        )
        returning id
        """,
        tenant_id,
        order_id,
        quote_id,
        kind,
        amount_cents,
        state,
        provider_ref,
        paid_at,
    )
    return payment_id


async def create_for_order(
    conn: db.AppConnection, tenant_id: UUID | str, order_id: UUID | str
) -> None:
    """Write the opening ledger rows when an order first reaches ``confirmed``.

    Idempotent: any existing payment row means the order already has a ledger
    and nothing is written. Called inside the order transaction, so a failed
    confirmation rolls the rows back with the order. Integer cents only; the
    balance carries the floor-division remainder, so deposit + balance always
    equals the order total exactly.
    """
    order = await conn.fetchrow(
        """
        select total_cents, quote_id
          from orders
         where tenant_id = $1 and id = $2
         for update
        """,
        tenant_id,
        order_id,
    )
    if order is None:
        raise PaymentOrderNotFound("order not found")

    exists = await conn.fetchval(
        "select exists(select 1 from payments where tenant_id = $1 and order_id = $2)",
        tenant_id,
        order_id,
    )
    if exists:
        return

    total = int(order["total_cents"] or 0)
    quote_id = order["quote_id"]
    bps = _deposit_bps(await capacity_service.ordering_defaults(conn, tenant_id))

    if bps <= 0:
        await _insert_payment(
            conn,
            tenant_id=tenant_id,
            order_id=order_id,
            quote_id=quote_id,
            kind="full",
            amount_cents=total,
            state="due",
        )
    elif bps < 10000:
        deposit = total * bps // 10000
        balance = total - deposit
        await _insert_payment(
            conn,
            tenant_id=tenant_id,
            order_id=order_id,
            quote_id=quote_id,
            kind="deposit",
            amount_cents=deposit,
            state="due",
        )
        if balance > 0:
            await _insert_payment(
                conn,
                tenant_id=tenant_id,
                order_id=order_id,
                quote_id=quote_id,
                kind="balance",
                amount_cents=balance,
                state="due",
            )
    else:
        await _insert_payment(
            conn,
            tenant_id=tenant_id,
            order_id=order_id,
            quote_id=quote_id,
            kind="deposit",
            amount_cents=total,
            state="due",
        )

    await _projection(conn, tenant_id, order_id)


async def list_payments(
    *,
    tenant_id: UUID | str,
    state: str | None = None,
    limit: int = 200,
    role: str = "tenant_admin",
) -> list[dict[str, Any]]:
    bounded = min(max(limit, 1), 200)
    clauses = ["p.tenant_id = $1"]
    params: list[Any] = [tenant_id]
    if state is not None:
        params.append(state)
        clauses.append(f"p.state = ${len(params)}")
    params.append(bounded)
    async with db.tenant_context(tenant_id, role) as conn:
        rows = await conn.fetch(
            f"""
            select {_PAYMENT_COLUMNS}
              from payments p
              join orders o on o.tenant_id = p.tenant_id and o.id = p.order_id
             where {" and ".join(clauses)}
             order by p.created_at desc, p.id desc
             limit ${len(params)}
            """,
            *params,
        )
    return [_payment_row(row) for row in rows]


async def mark_payment_paid(
    *, tenant_id: UUID | str, payment_id: UUID | str, role: str = "tenant_admin"
) -> dict[str, Any]:
    """Idempotently settle one row; a paid or refunded row is returned as-is.

    The order row is locked before the payment row, the same order every ledger
    writer uses (see the module docstring), so two payments on one order
    serialize on the order rather than racing the cached projection.
    """
    async with db.tenant_context(tenant_id, role) as conn:
        async with conn.transaction():
            target = await conn.fetchrow(
                "select order_id from payments where tenant_id = $1 and id = $2",
                tenant_id,
                payment_id,
            )
            if target is None:
                raise PaymentNotFound("payment not found")
            order_id = target["order_id"]

            locked_order = await conn.fetchval(
                "select id from orders where tenant_id = $1 and id = $2 for update",
                tenant_id,
                order_id,
            )
            if locked_order is None:
                raise PaymentOrderNotFound("order not found")

            row = await conn.fetchrow(
                "select state from payments where tenant_id = $1 and id = $2 for update",
                tenant_id,
                payment_id,
            )
            if row is None:
                raise PaymentNotFound("payment not found")

            if str(row["state"]) not in {"paid", "refunded"}:
                await conn.execute(
                    "update payments set state = 'paid', paid_at = now() "
                    "where tenant_id = $1 and id = $2",
                    tenant_id,
                    payment_id,
                )
                await _projection(conn, tenant_id, order_id)

            result = await _fetch_payment(conn, tenant_id, payment_id)
    if result is None:
        raise PaymentNotFound("payment not found")
    return result


async def settle_order(conn: db.AppConnection, tenant_id: UUID | str, order_id: UUID | str) -> None:
    """Settle every open row in one transaction, or invent a single paid row."""
    order = await conn.fetchrow(
        "select total_cents, quote_id from orders where tenant_id = $1 and id = $2 for update",
        tenant_id,
        order_id,
    )
    if order is None:
        raise PaymentOrderNotFound("order not found")

    rows = await conn.fetch(
        "select id from payments where tenant_id = $1 and order_id = $2 order by id for update",
        tenant_id,
        order_id,
    )
    if not rows:
        total = int(order["total_cents"] or 0)
        if total <= 0:
            # A legacy order with no money attached has nothing to settle and
            # nothing to invent a zero-dollar row for; leave it unchanged.
            return
        await _insert_payment(
            conn,
            tenant_id=tenant_id,
            order_id=order_id,
            quote_id=order["quote_id"],
            kind="full",
            amount_cents=total,
            state="paid",
            paid_at=True,
        )
    else:
        await conn.execute(
            "update payments set state = 'paid', paid_at = now() "
            "where tenant_id = $1 and order_id = $2 and state = any($3::text[])",
            tenant_id,
            order_id,
            sorted(OPEN_STATES),
        )

    await _projection(conn, tenant_id, order_id)


async def mark_order_paid(
    *, tenant_id: UUID | str, order_id: UUID | str, role: str = "tenant_admin"
) -> dict[str, Any]:
    """The owner's "I collected the money" action. Returns the order detail."""
    async with db.tenant_context(tenant_id, role) as conn:
        async with conn.transaction():
            await settle_order(conn, tenant_id, order_id)

    # Imported lazily: orders imports this module for the confirmation hook.
    from app.features.orders import service as orders_service

    result = await orders_service.get_order(tenant_id=tenant_id, order_id=order_id, role=role)
    if result is None:
        raise PaymentOrderNotFound("order not found")
    return result


async def refund(
    *,
    tenant_id: UUID | str,
    payment_id: UUID | str,
    amount_cents: int | None = None,
    role: str = "tenant_admin",
) -> dict[str, Any]:
    """Write one refund row against a paid, non-refund payment.

    The requested amount is capped at both what is left on this payment and what
    is left on the order, so a sequence of refunds can never exceed what was
    paid. ``provider_ref`` records ``refund:<payment id>:<nonce>`` as the
    attribution link - the schema has no parent-payment column, and this keeps
    partial refunds from the same payment countable without adding one.
    """
    async with db.tenant_context(tenant_id, role) as conn:
        async with conn.transaction():
            target = await conn.fetchrow(
                "select order_id from payments where tenant_id = $1 and id = $2",
                tenant_id,
                payment_id,
            )
            if target is None:
                raise PaymentNotFound("payment not found")
            order_id = target["order_id"]

            # Order first, then the payment: the same lock order as every other
            # ledger writer, so two refunds on one order cannot deadlock and the
            # remaining-amount sums below cannot race.
            order = await conn.fetchrow(
                "select total_cents from orders where tenant_id = $1 and id = $2 for update",
                tenant_id,
                order_id,
            )
            if order is None:
                raise PaymentOrderNotFound("order not found")

            row = await conn.fetchrow(
                """
                select id, order_id, amount_cents, kind, state, quote_id
                  from payments
                 where tenant_id = $1 and id = $2
                 for update
                """,
                tenant_id,
                payment_id,
            )
            if row is None:
                raise PaymentNotFound("payment not found")
            if str(row["kind"]) == "refund" or str(row["state"]) != "paid":
                raise PaymentConflict("only a paid payment can be refunded")

            prefix = f"refund:{payment_id}:"
            already_on_payment = int(
                await conn.fetchval(
                    "select coalesce(sum(amount_cents), 0) from payments "
                    "where tenant_id = $1 and order_id = $2 and kind = 'refund' "
                    "and provider_ref like $3",
                    tenant_id,
                    order_id,
                    f"{prefix}%",
                )
                or 0
            )

            already_on_order = int(
                await conn.fetchval(
                    "select coalesce(sum(amount_cents), 0) from payments "
                    "where tenant_id = $1 and order_id = $2 and kind = 'refund'",
                    tenant_id,
                    order_id,
                )
                or 0
            )
            remaining = min(
                int(row["amount_cents"]) - already_on_payment,
                int(order["total_cents"] or 0) - already_on_order,
            )
            if remaining <= 0:
                raise PaymentConflict("nothing left to refund")

            amount = remaining if amount_cents is None else min(amount_cents, remaining)
            if amount <= 0:
                raise PaymentConflict("nothing left to refund")

            refund_id = await _insert_payment(
                conn,
                tenant_id=tenant_id,
                order_id=order_id,
                quote_id=row["quote_id"],
                kind="refund",
                amount_cents=amount,
                state="refunded",
                paid_at=True,
                provider_ref=f"{prefix}{uuid4().hex}",
            )
            await _projection(conn, tenant_id, order_id)
            result = await _fetch_payment(conn, tenant_id, refund_id)
    if result is None:
        raise PaymentNotFound("payment not found")
    return result


async def _set_projection(
    conn: db.AppConnection, tenant_id: UUID | str, order_id: UUID | str, state: str
) -> None:
    await conn.execute(
        "update orders set payment_state = $3 where tenant_id = $1 and id = $2",
        tenant_id,
        order_id,
        state,
    )


async def _projection(conn: db.AppConnection, tenant_id: UUID | str, order_id: UUID | str) -> None:
    """Recompute the cached order payment state from the ledger rows.

    Locks the order row first, then reads the ledger. Every ledger writer takes
    the same order lock before touching payments, so a recompute cannot overwrite
    a newer state written by a concurrent settle on the same order.
    """
    order = await conn.fetchrow(
        "select total_cents from orders where tenant_id = $1 and id = $2 for update",
        tenant_id,
        order_id,
    )
    if order is None:
        raise PaymentOrderNotFound("order not found")

    rows = await conn.fetch(
        "select kind, state, amount_cents from payments where tenant_id = $1 and order_id = $2",
        tenant_id,
        order_id,
    )
    non_refund = [row for row in rows if str(row["kind"]) != "refund"]
    refunded = sum(int(row["amount_cents"]) for row in rows if str(row["kind"]) == "refund")
    total = int(order["total_cents"] or 0)

    if refunded > 0 and refunded >= total:
        state = "refunded"
    elif refunded > 0:
        state = "partially_refunded"
    elif non_refund and all(str(row["state"]) == "paid" for row in non_refund):
        state = "paid"
    elif any(
        str(row["kind"]) == "deposit" and str(row["state"]) == "paid" for row in non_refund
    ) and any(
        str(row["kind"]) == "balance" and str(row["state"]) in OPEN_STATES for row in non_refund
    ):
        state = "deposit_paid"
    elif any(
        str(row["kind"]) == "deposit" and str(row["state"]) == "due" for row in non_refund
    ) and not any(str(row["state"]) == "paid" for row in non_refund):
        state = "deposit_due"
    else:
        state = "unpaid"

    await _set_projection(conn, tenant_id, order_id, state)


async def public_payment(
    *, tenant_id: UUID | str, slug: str, payment_id: UUID | str
) -> dict[str, Any] | None:
    """The pay page read: exactly the fields the page renders, nothing else."""
    async with db.tenant_context(tenant_id, "customer") as conn:
        row = await conn.fetchrow(
            """
            select o.ref_code as order_ref, p.kind, p.amount_cents, p.currency,
                   p.state, p.paid_at
              from payments p
              join orders o on o.tenant_id = p.tenant_id and o.id = p.order_id
             where p.tenant_id = $1 and p.id = $2
            """,
            tenant_id,
            payment_id,
        )
    if row is None:
        return None
    data = dict(row)
    data["slug"] = slug
    return data

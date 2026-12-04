"""Ticket 32 slice E: the payments ledger, deposits, and refunds."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

import asyncpg
import httpx
import pytest
import pytest_asyncio

from app.features.orders import service as orders_service
from app.features.payments import service as payments_service
from app.main import app
from app.shared import auth, db
from tests.conftest import _app_dsn_for

pytestmark = pytest.mark.db


@pytest_asyncio.fixture
async def app_pool(migrated_db: str) -> AsyncIterator[None]:
    await db.create_pool(dsn=_app_dsn_for(migrated_db), min_size=1, max_size=4)
    try:
        yield
    finally:
        await db.close_pool()


@pytest_asyncio.fixture
async def client(app_pool: None) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def _tenant(
    conn: asyncpg.Connection[Any],
    prefix: str,
    *,
    deposit_bps: int | None = None,
) -> Any:
    tenant_id = await conn.fetchval(
        "insert into tenants (slug, name) values ($1, $2) returning id",
        f"{prefix}-{uuid4().hex[:8]}",
        prefix,
    )
    if deposit_bps is not None:
        await conn.execute(
            "insert into tenant_config (tenant_id, config) values ($1, $2::jsonb)",
            tenant_id,
            json.dumps({"ordering": {"defaults": {"deposit_bps": deposit_bps}}}),
        )
    return tenant_id


async def _offering(conn: asyncpg.Connection[Any], tenant_id: Any, price_cents: int = 500) -> Any:
    return await conn.fetchval(
        "insert into offerings (tenant_id, name, price_cents) values ($1, 'Dish', $2) returning id",
        tenant_id,
        price_cents,
    )


async def _create(
    tenant_id: Any, offering_id: Any, *, quantity: int = 1, acceptance: str = "auto"
) -> dict[str, Any]:
    return await orders_service.create_order(
        tenant_id=tenant_id,
        lines=[orders_service.OrderLineInput(offering_id=offering_id, quantity=quantity)],
        acceptance=acceptance,
    )


async def _raw_order(
    conn: asyncpg.Connection[Any],
    tenant_id: Any,
    *,
    total_cents: int,
    state: str = "confirmed",
) -> Any:
    return await conn.fetchval(
        """
        insert into orders (tenant_id, ref_code, kind, status, state, total_cents)
        values ($1, $2, 'order', 'Confirmed', $3, $4)
        returning id
        """,
        tenant_id,
        f"O-{uuid4().hex.upper()}",
        state,
        total_cents,
    )


async def _payments(conn: asyncpg.Connection[Any], order_id: Any) -> list[asyncpg.Record]:
    return await conn.fetch(
        "select kind, amount_cents, state, paid_at, provider_ref "
        "from payments where order_id = $1 order by created_at, kind",
        order_id,
    )


async def _payment_state(conn: asyncpg.Connection[Any], order_id: Any) -> str:
    return str(await conn.fetchval("select payment_state from orders where id = $1", order_id))


async def test_mark_paid_twice_writes_one_paid_row(app_pool: None, superuser_conn: Any) -> None:
    tenant_id = await _tenant(superuser_conn, "pay-idempotent", deposit_bps=0)
    offering_id = await _offering(superuser_conn, tenant_id)
    order = await _create(tenant_id, offering_id)

    payment = order["payments"][0]
    first = await payments_service.mark_payment_paid(tenant_id=tenant_id, payment_id=payment["id"])
    second = await payments_service.mark_payment_paid(tenant_id=tenant_id, payment_id=payment["id"])

    assert first["state"] == "paid"
    assert second["paid_at"] == first["paid_at"]
    rows = await _payments(superuser_conn, order["id"])
    assert len(rows) == 1
    assert rows[0]["state"] == "paid"
    assert rows[0]["paid_at"] is not None
    assert await _payment_state(superuser_conn, order["id"]) == "paid"


async def test_deposit_and_balance_sum_to_a_non_round_total(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "pay-deposit", deposit_bps=3333)
    offering_id = await _offering(superuser_conn, tenant_id, 1001)
    order = await _create(tenant_id, offering_id)

    rows = await _payments(superuser_conn, order["id"])
    assert [(row["kind"], row["amount_cents"]) for row in rows] == [
        ("balance", 668),
        ("deposit", 333),
    ]
    assert sum(row["amount_cents"] for row in rows) == 1001
    assert await _payment_state(superuser_conn, order["id"]) == "deposit_due"

    deposit = next(payment for payment in order["payments"] if payment["kind"] == "deposit")
    balance = next(payment for payment in order["payments"] if payment["kind"] == "balance")
    await payments_service.mark_payment_paid(tenant_id=tenant_id, payment_id=deposit["id"])
    assert await _payment_state(superuser_conn, order["id"]) == "deposit_paid"

    await payments_service.mark_payment_paid(tenant_id=tenant_id, payment_id=balance["id"])
    assert await _payment_state(superuser_conn, order["id"]) == "paid"


async def test_zero_bps_writes_one_full_due_row_and_stays_unpaid(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "pay-full", deposit_bps=0)
    offering_id = await _offering(superuser_conn, tenant_id, 2500)
    order = await _create(tenant_id, offering_id)

    rows = await _payments(superuser_conn, order["id"])
    assert len(rows) == 1
    assert rows[0]["kind"] == "full"
    assert rows[0]["amount_cents"] == 2500
    assert rows[0]["state"] == "due"
    assert await _payment_state(superuser_conn, order["id"]) == "unpaid"

    await payments_service.mark_payment_paid(
        tenant_id=tenant_id, payment_id=order["payments"][0]["id"]
    )
    assert await _payment_state(superuser_conn, order["id"]) == "paid"


async def test_order_mark_paid_invents_one_full_row_when_the_ledger_is_empty(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "pay-order-mark")
    order_id = await _raw_order(superuser_conn, tenant_id, total_cents=2500)
    assert (
        await superuser_conn.fetchval("select count(*) from payments where order_id = $1", order_id)
        == 0
    )

    first = await payments_service.mark_order_paid(tenant_id=tenant_id, order_id=order_id)
    second = await payments_service.mark_order_paid(tenant_id=tenant_id, order_id=order_id)

    assert first["payment_state"] == "paid"
    assert len(first["payments"]) == 1
    assert first["payments"][0]["kind"] == "full"
    assert first["payments"][0]["amount_cents"] == 2500
    assert first["payments"][0]["state"] == "paid"
    assert len(second["payments"]) == 1
    assert second["payments"][0]["paid_at"] == first["payments"][0]["paid_at"]
    rows = await _payments(superuser_conn, order_id)
    assert len(rows) == 1


async def test_refund_moves_the_projection_and_refuses_unpaid_rows(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "pay-refund", deposit_bps=0)
    offering_id = await _offering(superuser_conn, tenant_id, 1000)
    order = await _create(tenant_id, offering_id)
    payment_id = order["payments"][0]["id"]

    with pytest.raises(payments_service.PaymentConflict):
        await payments_service.refund(tenant_id=tenant_id, payment_id=payment_id)

    await payments_service.mark_payment_paid(tenant_id=tenant_id, payment_id=payment_id)
    partial = await payments_service.refund(
        tenant_id=tenant_id, payment_id=payment_id, amount_cents=400
    )
    assert partial["kind"] == "refund"
    assert partial["amount_cents"] == 400
    assert partial["state"] == "refunded"
    assert partial["paid_at"] is not None
    assert await _payment_state(superuser_conn, order["id"]) == "partially_refunded"

    remainder = await payments_service.refund(tenant_id=tenant_id, payment_id=payment_id)
    assert remainder["amount_cents"] == 600
    assert await _payment_state(superuser_conn, order["id"]) == "refunded"

    with pytest.raises(payments_service.PaymentConflict):
        await payments_service.refund(tenant_id=tenant_id, payment_id=payment_id)
    with pytest.raises(payments_service.PaymentConflict):
        await payments_service.refund(tenant_id=tenant_id, payment_id=remainder["id"])


async def test_refund_amount_is_capped_at_the_paid_amount(
    app_pool: None, superuser_conn: Any
) -> None:
    """A refund request larger than what was paid writes only what was paid."""
    tenant_id = await _tenant(superuser_conn, "pay-refund-cap", deposit_bps=0)
    offering_id = await _offering(superuser_conn, tenant_id, 600)
    order = await _create(tenant_id, offering_id)
    payment_id = order["payments"][0]["id"]

    await payments_service.mark_payment_paid(tenant_id=tenant_id, payment_id=payment_id)
    refund = await payments_service.refund(
        tenant_id=tenant_id, payment_id=payment_id, amount_cents=9999
    )

    assert refund["kind"] == "refund"
    assert refund["amount_cents"] == 600
    assert await _payment_state(superuser_conn, order["id"]) == "refunded"


async def test_two_payments_on_one_order_marked_concurrently_end_paid(
    app_pool: None, superuser_conn: Any
) -> None:
    """Two connections settle two rows on one order: both land paid, and the
    cached projection is paid, not whichever recompute wrote last."""
    tenant_id = await _tenant(superuser_conn, "pay-race", deposit_bps=5000)
    offering_id = await _offering(superuser_conn, tenant_id, 1000)
    order = await _create(tenant_id, offering_id)
    payment_ids = [payment["id"] for payment in order["payments"]]
    assert len(payment_ids) == 2
    assert await _payment_state(superuser_conn, order["id"]) == "deposit_due"

    barrier = asyncio.Barrier(2)

    async def mark(payment_id: Any) -> dict[str, Any]:
        await barrier.wait()
        return await payments_service.mark_payment_paid(tenant_id=tenant_id, payment_id=payment_id)

    results = await asyncio.gather(*(mark(payment_id) for payment_id in payment_ids))

    assert all(result["state"] == "paid" for result in results)
    rows = await _payments(superuser_conn, order["id"])
    assert len(rows) == 2
    assert all(row["state"] == "paid" for row in rows)
    assert await _payment_state(superuser_conn, order["id"]) == "paid"


async def test_order_mark_paid_leaves_a_zero_total_legacy_order_unchanged(
    app_pool: None, superuser_conn: Any
) -> None:
    """No ledger and nothing owed: no invented zero-dollar paid row."""
    tenant_id = await _tenant(superuser_conn, "pay-zero-legacy")
    order_id = await _raw_order(superuser_conn, tenant_id, total_cents=0)

    result = await payments_service.mark_order_paid(tenant_id=tenant_id, order_id=order_id)

    assert result["payments"] == []
    assert result["payment_state"] == "unpaid"
    assert (
        await superuser_conn.fetchval("select count(*) from payments where order_id = $1", order_id)
        == 0
    )


async def test_another_tenants_payment_or_order_is_not_found(
    app_pool: None, superuser_conn: Any
) -> None:
    first = await _tenant(superuser_conn, "pay-isolation-a", deposit_bps=0)
    second = await _tenant(superuser_conn, "pay-isolation-b")
    offering_id = await _offering(superuser_conn, first)
    order = await _create(first, offering_id)
    payment_id = order["payments"][0]["id"]

    with pytest.raises(payments_service.PaymentNotFound):
        await payments_service.mark_payment_paid(tenant_id=second, payment_id=payment_id)
    with pytest.raises(payments_service.PaymentOrderNotFound):
        await payments_service.mark_order_paid(tenant_id=second, order_id=order["id"])


async def test_confirmation_and_ledger_roll_back_together(
    app_pool: None,
    superuser_conn: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tenant_id = await _tenant(superuser_conn, "pay-rollback", deposit_bps=5000)
    offering_id = await _offering(superuser_conn, tenant_id, 900)
    original = payments_service.create_for_order
    calls = 0

    async def boom(conn: Any, tenant: Any, order: Any) -> None:
        nonlocal calls
        await original(conn, tenant, order)
        calls += 1
        raise RuntimeError("confirmation failed after the ledger write")

    monkeypatch.setattr(payments_service, "create_for_order", boom)

    with pytest.raises(RuntimeError, match="confirmation failed"):
        await _create(tenant_id, offering_id)

    assert calls == 1
    assert (
        await superuser_conn.fetchval("select count(*) from orders where tenant_id = $1", tenant_id)
        == 0
    )
    assert (
        await superuser_conn.fetchval(
            "select count(*) from payments where tenant_id = $1", tenant_id
        )
        == 0
    )


async def test_public_pay_read_returns_only_the_pay_page_fields_and_isolates(
    client: httpx.AsyncClient, superuser_conn: Any
) -> None:
    first_slug = f"pay-public-a-{uuid4().hex[:8]}"
    second_slug = f"pay-public-b-{uuid4().hex[:8]}"
    first = await superuser_conn.fetchval(
        "insert into tenants (slug, name) values ($1, 'Pay Public A') returning id",
        first_slug,
    )
    second = await superuser_conn.fetchval(
        "insert into tenants (slug, name) values ($1, 'Pay Public B') returning id",
        second_slug,
    )
    order_id = await _raw_order(superuser_conn, first, total_cents=1500)
    payment_id = await superuser_conn.fetchval(
        "insert into payments (tenant_id, order_id, kind, amount_cents, state, paid_at) "
        "values ($1, $2, 'deposit', 500, 'paid', now()) returning id",
        first,
        order_id,
    )

    response = await client.get(f"/api/public/tenant/{first_slug}/payment/{payment_id}")
    assert response.status_code == 200, response.text
    assert set(response.json()) == {
        "business_name",
        "slug",
        "order_ref",
        "kind",
        "amount_cents",
        "currency",
        "state",
        "paid_at",
    }
    assert response.json()["business_name"] == "Pay Public A"
    assert response.json()["amount_cents"] == 500

    unknown_slug = await client.get(f"/api/public/tenant/no-such-tenant/payment/{payment_id}")
    assert unknown_slug.status_code == 404
    unknown_payment = await client.get(f"/api/public/tenant/{first_slug}/payment/{uuid4()}")
    assert unknown_payment.status_code == 404
    cross_tenant = await client.get(f"/api/public/tenant/{second_slug}/payment/{payment_id}")
    assert cross_tenant.status_code == 404
    assert second is not None


async def test_owner_routes_reject_another_tenants_rows_and_unknown_states(
    client: httpx.AsyncClient, superuser_conn: Any
) -> None:
    first = await _tenant(superuser_conn, "pay-route-a", deposit_bps=0)
    second = await _tenant(superuser_conn, "pay-route-b")
    offering_id = await _offering(superuser_conn, first)
    order = await _create(first, offering_id)
    payment_id = order["payments"][0]["id"]

    app.dependency_overrides[auth.require_owner] = lambda: auth.AuthedTenantAdmin(
        user_id=uuid4(), tenant_id=second, role="tenant_admin"
    )
    try:
        payment_response = await client.post(f"/api/payments/{payment_id}/mark-paid")
        assert payment_response.status_code == 404
        order_response = await client.post(f"/api/orders/{order['id']}/mark-paid")
        assert order_response.status_code == 404
        refund_response = await client.post(f"/api/payments/{payment_id}/refund")
        assert refund_response.status_code == 404
        bad_state = await client.get("/api/payments?state=bogus")
        assert bad_state.status_code == 422
    finally:
        app.dependency_overrides.pop(auth.require_owner, None)

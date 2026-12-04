"""Ticket 32 slice B: order creation, the state machine, references, lines."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

import asyncpg
import pytest
import pytest_asyncio
from pydantic import ValidationError

from app.agents.tools import lookup_order_or_ticket
from app.features.orders import service
from app.features.orders.schemas import OrderCreateRequest
from app.shared import db
from app.shared.migrate import MIGRATIONS_DIR
from seeds._helpers import insert_orders
from tests.conftest import _app_dsn_for

pytestmark = pytest.mark.db


@pytest_asyncio.fixture
async def app_pool(migrated_db: str) -> AsyncIterator[None]:
    await db.create_pool(dsn=_app_dsn_for(migrated_db), min_size=1, max_size=4)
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
    conn: asyncpg.Connection[Any], tenant_id: Any, name: str = "Dish", price_cents: int = 500
) -> Any:
    return await conn.fetchval(
        "insert into offerings (tenant_id, name, price_cents) values ($1, $2, $3) returning id",
        tenant_id,
        name,
        price_cents,
    )


async def _create(
    tenant_id: Any, offering_id: Any, *, quantity: int = 1, acceptance: str = "auto"
) -> dict[str, Any]:
    return await service.create_order(
        tenant_id=tenant_id,
        lines=[service.OrderLineInput(offering_id=offering_id, quantity=quantity)],
        acceptance=acceptance,
    )


async def test_create_order_total_comes_from_the_engine(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "order-total")
    offering_id = await _offering(superuser_conn, tenant_id, price_cents=500)

    order = await _create(tenant_id, offering_id, quantity=2)

    assert order["total_cents"] == 1000
    assert order["state"] == "confirmed"
    assert order["payment_state"] == "unpaid"
    assert order["kind"] == "order"
    assert len(order["lines"]) == 1
    line = order["lines"][0]
    assert line["offering_id"] == offering_id
    assert line["quantity"] == 2
    assert line["unit_price_cents"] == 500
    assert line["line_total_cents"] == 1000
    assert line["name_snapshot"] == "Dish"

    with pytest.raises(service.OrderValidationError):
        await service.create_order(
            tenant_id=tenant_id,
            lines=[service.OrderLineInput(offering_id=offering_id, quantity=1)],
            fulfillment_mode="teleport",
        )
    with pytest.raises(service.OrderValidationError):
        await service.create_order(
            tenant_id=tenant_id,
            lines=[service.OrderLineInput(offering_id=offering_id, quantity=1)],
            time_mode="whenever",
        )


def test_create_request_carrying_money_or_state_is_rejected() -> None:
    base = {"lines": [{"offering_id": str(uuid4()), "quantity": 1}]}
    for forbidden in (
        "total_cents",
        "unit_price_cents",
        "line_total_cents",
        "state",
        "payment_state",
    ):
        with pytest.raises(ValidationError):
            OrderCreateRequest.model_validate(
                {**base, forbidden: 1 if "cents" in forbidden else "x"}
            )
    # A line-level amount is forbidden too.
    with pytest.raises(ValidationError):
        OrderCreateRequest.model_validate(
            {
                "lines": [
                    {
                        "offering_id": str(uuid4()),
                        "quantity": 1,
                        "unit_price_cents": 500,
                    }
                ]
            }
        )


async def test_order_state_machine_allows_the_documented_walk(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "order-machine")
    offering_id = await _offering(superuser_conn, tenant_id)
    order = await _create(tenant_id, offering_id)
    order_id = order["id"]

    assert order["state"] == "confirmed"
    ready = await service.apply_action(tenant_id=tenant_id, order_id=order_id, action="ready")
    assert ready["state"] == "ready"
    fulfilled = await service.apply_action(tenant_id=tenant_id, order_id=order_id, action="fulfill")
    assert fulfilled["state"] == "fulfilled"
    completed = await service.apply_action(
        tenant_id=tenant_id, order_id=order_id, action="complete"
    )
    assert completed["state"] == "completed"
    assert completed["completed_at"] is not None

    with pytest.raises(service.InvalidOrderTransition):
        await service.apply_action(tenant_id=tenant_id, order_id=order_id, action="cancel")


async def test_owner_acceptance_and_decline_paths(app_pool: None, superuser_conn: Any) -> None:
    tenant_id = await _tenant(superuser_conn, "order-acceptance")
    offering_id = await _offering(superuser_conn, tenant_id)

    pending = await _create(tenant_id, offering_id, acceptance="owner")
    assert pending["state"] == "pending_owner"
    accepted = await service.apply_action(
        tenant_id=tenant_id, order_id=pending["id"], action="accept"
    )
    assert accepted["state"] == "confirmed"
    assert accepted["accepted_at"] is not None

    declined = await _create(tenant_id, offering_id, acceptance="owner")
    lost = await service.apply_action(
        tenant_id=tenant_id, order_id=declined["id"], action="decline"
    )
    assert lost["state"] == "declined"
    with pytest.raises(service.InvalidOrderTransition):
        await service.apply_action(tenant_id=tenant_id, order_id=declined["id"], action="accept")

    # The shared transition map allows draft -> confirmed for the auto path;
    # the owner action must not accept a draft.
    draft_id = await superuser_conn.fetchval(
        "insert into orders (tenant_id, ref_code, kind, status, state) "
        "values ($1, $2, 'order', 'Draft', 'draft') returning id",
        tenant_id,
        f"O-{uuid4().hex.upper()}",
    )
    with pytest.raises(service.InvalidOrderTransition):
        await service.apply_action(tenant_id=tenant_id, order_id=draft_id, action="accept")


async def test_no_show_and_cancel_transitions(app_pool: None, superuser_conn: Any) -> None:
    tenant_id = await _tenant(superuser_conn, "order-terminal")
    offering_id = await _offering(superuser_conn, tenant_id)

    confirmed = await _create(tenant_id, offering_id)
    no_show = await service.apply_action(
        tenant_id=tenant_id, order_id=confirmed["id"], action="no_show"
    )
    assert no_show["state"] == "no_show"

    cancelled = await _create(tenant_id, offering_id, acceptance="owner")
    result = await service.apply_action(
        tenant_id=tenant_id, order_id=cancelled["id"], action="cancel"
    )
    assert result["state"] == "cancelled"
    assert result["cancelled_at"] is not None

    with pytest.raises(service.OrderNotFound):
        await service.apply_action(tenant_id=tenant_id, order_id=uuid4(), action="cancel")


async def test_a_line_cannot_join_another_tenants_order(
    app_pool: None, superuser_conn: Any
) -> None:
    first = await _tenant(superuser_conn, "order-fk-first")
    second = await _tenant(superuser_conn, "order-fk-second")
    offering_id = await _offering(superuser_conn, first)
    order = await _create(first, offering_id)

    with pytest.raises(asyncpg.ForeignKeyViolationError):
        await superuser_conn.execute(
            "insert into order_lines "
            "(tenant_id, order_id, name_snapshot, quantity, unit_price_cents, line_total_cents) "
            "values ($1, $2, 'Foreign', 1, 100, 100)",
            second,
            order["id"],
        )


async def test_references_are_unique_and_lookup_is_case_insensitive(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "order-refs")
    offering_id = await _offering(superuser_conn, tenant_id)

    first = await _create(tenant_id, offering_id)
    second = await _create(tenant_id, offering_id)
    assert first["ref_code"].startswith("O-")
    assert first["ref_code"] != second["ref_code"]

    found = await lookup_order_or_ticket(superuser_conn, tenant_id, first["ref_code"].lower(), None)
    assert found.found is True
    assert found.ref_code == first["ref_code"]
    assert found.state == "confirmed"
    assert found.payment_state == "unpaid"
    assert found.lines is not None and len(found.lines) == 1
    assert found.lines[0]["name_snapshot"] == "Dish"

    other = await _tenant(superuser_conn, "order-refs-other")
    missing = await lookup_order_or_ticket(superuser_conn, other, first["ref_code"], None)
    assert missing.found is False


async def test_deleting_an_offering_keeps_the_line_with_a_null_offering(
    app_pool: None, superuser_conn: Any
) -> None:
    tenant_id = await _tenant(superuser_conn, "order-offering-delete")
    offering_id = await _offering(superuser_conn, tenant_id, "Old name", 750)
    order = await _create(tenant_id, offering_id, quantity=3)

    await superuser_conn.execute("delete from offerings where id = $1", offering_id)

    line = await superuser_conn.fetchrow(
        "select offering_id, name_snapshot, quantity, line_total_cents "
        "from order_lines where order_id = $1",
        order["id"],
    )
    assert line is not None
    assert line["offering_id"] is None
    assert line["name_snapshot"] == "Old name"
    assert line["quantity"] == 3
    assert line["line_total_cents"] == 2250


async def test_seeded_legacy_rows_resolve(app_pool: None, superuser_conn: Any) -> None:
    tenant_id = await _tenant(superuser_conn, "order-seed-state")
    closed_ref = f"O-{uuid4().hex.upper()}"
    live_ref = f"O-{uuid4().hex.upper()}"
    await insert_orders(
        superuser_conn,
        tenant_id,
        [
            (closed_ref, "repair", "sam", "closed", {"note": "done"}),
            (live_ref, "repair", "sam", "processing", {"note": "open"}),
        ],
    )

    states = {
        row["ref_code"]: row["state"]
        for row in await superuser_conn.fetch(
            "select ref_code, state from orders where tenant_id = $1", tenant_id
        )
    }
    assert states[closed_ref] == "completed"
    assert states[live_ref] == "confirmed"

    found = await lookup_order_or_ticket(superuser_conn, tenant_id, live_ref, "sam")
    assert found.found is True
    assert found.state == "confirmed"
    assert found.details == {"note": "open"}


async def test_migration_0039_backfills_legacy_statuses(superuser_conn: Any) -> None:
    migration = (MIGRATIONS_DIR / "0039_selling_modes.sql").read_text()
    match = re.search(r"update orders\s+set state = case.*?end;", migration, re.S)
    assert match is not None, "0039 must carry the legacy state backfill"

    tenant_id = await _tenant(superuser_conn, "order-backfill")
    expected = {
        "closed": "completed",
        "completed": "completed",
        "fulfilled": "completed",
        "pending": "confirmed",
        "in_progress": "confirmed",
    }
    refs: dict[str, str] = {}
    for index, status in enumerate(expected):
        ref = f"O-BACKFILL-{index}"
        refs[ref] = status
        await superuser_conn.execute(
            "insert into orders (tenant_id, ref_code, kind, status, state) "
            "values ($1, $2, 'repair', $3, 'draft')",
            tenant_id,
            ref,
            status,
        )

    await superuser_conn.execute(match.group(0))

    rows = await superuser_conn.fetch(
        "select ref_code, status, state from orders where tenant_id = $1", tenant_id
    )
    states = {row["ref_code"]: row["state"] for row in rows}
    assert states == {ref: expected[status] for ref, status in refs.items()}


async def test_quote_trigger_allows_accept_decline_and_blocks_amount_changes(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    tenant_id = await _tenant(superuser_conn, "quote-trigger")
    conversation_id = await superuser_conn.fetchval(
        "insert into conversations (tenant_id) values ($1) returning id", tenant_id
    )
    quote_id = await superuser_conn.fetchval(
        "insert into quotes (tenant_id, conversation_id, line_items, subtotal_cents, "
        "tax_cents, total_cents) values ($1, $2, '[]', 1000, 100, 1100) returning id",
        tenant_id,
        conversation_id,
    )

    await superuser_conn.execute("update quotes set status = 'sent' where id = $1", quote_id)
    accepted = await superuser_conn.fetchrow(
        "update quotes set status = 'accepted', accepted_at = now() "
        "where id = $1 returning status, accepted_at",
        quote_id,
    )
    assert accepted is not None
    assert accepted["status"] == "accepted"
    assert accepted["accepted_at"] is not None

    with pytest.raises(asyncpg.RaiseError, match="immutable"):
        await superuser_conn.execute("update quotes set total_cents = 1 where id = $1", quote_id)
    with pytest.raises(asyncpg.RaiseError, match="status transition"):
        await superuser_conn.execute("update quotes set status = 'sent' where id = $1", quote_id)

    declined_id = await superuser_conn.fetchval(
        "insert into quotes (tenant_id, conversation_id, line_items, subtotal_cents, "
        "tax_cents, total_cents) values ($1, $2, '[]', 1000, 100, 1100) returning id",
        tenant_id,
        conversation_id,
    )
    await superuser_conn.execute("update quotes set status = 'sent' where id = $1", declined_id)
    declined = await superuser_conn.fetchrow(
        "update quotes set status = 'declined', declined_at = now() "
        "where id = $1 returning status, declined_at",
        declined_id,
    )
    assert declined is not None
    assert declined["status"] == "declined"
    assert declined["declined_at"] is not None

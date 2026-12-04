"""Ticket 32 slice F: the nine customer order tools.

The schema guard proves no amount, state, or timestamp is a model field. The
handlers are exercised against a real migrated database under the same RLS the
turn runs under, so a trusted write is tested as the customer surface sees it.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import pytest
import pytest_asyncio
from pydantic import ValidationError

from app.agents.agent_node import _system_prompt, _tools_for
from app.agents.graph import build_graph
from app.agents.spotlight import fixed_spotlight
from app.agents.state import AgentState, GraphContext
from app.features.capacity import service as capacity
from app.features.orders import service as orders
from app.features.orders import tools
from app.features.orders.ref import order_ref
from app.features.orders.slot_tokens import (
    SlotTokenError,
    sign_slot,
    verify_slot,
)
from app.llm.provider import ToolCall, ToolTurn
from app.retrieval.rerank import Reranker
from app.retrieval.types import RetrievedChunk
from app.services.context_package import ContextPackage
from app.shared import db
from tests.conftest import _app_dsn_for
from tests.fakes import ToolAwareFakeProvider, ZeroEmbedder

pytestmark = pytest.mark.db

_FORBIDDEN = ("total_cents", "unit_price_cents", "starts_at", "ends_at", "state", "payment_state")

_MINIMAL_ARGS: dict[str, dict[str, Any]] = {
    "check_availability": {"offering_id": str(uuid4())},
    "start_order": {"lines": [{"offering_id": str(uuid4()), "quantity": 1}]},
    "update_order": {"order_ref": "O-1", "lines": [{"offering_id": str(uuid4()), "quantity": 1}]},
    "create_lead": {},
    "confirm_order": {"order_ref": "O-1"},
    "get_order_status": {"ref_code": "O-1"},
    "create_payment_link": {"order_ref": "O-1"},
    "cancel_order": {"order_ref": "O-1"},
    "reschedule_order": {"order_ref": "O-1", "slot_token": "a.b"},
}


@pytest_asyncio.fixture
async def app_pool(migrated_db: str) -> AsyncIterator[None]:
    await db.create_pool(dsn=_app_dsn_for(migrated_db), min_size=1, max_size=6)
    try:
        yield
    finally:
        await db.close_pool()


def _ordering(
    *,
    mode: str = "orders",
    acceptance: str = "auto",
    quote_based: bool = False,
    timezone: str = "UTC",
    lead_time_minutes: int = 0,
) -> dict[str, Any]:
    sell = ["quotes"] if quote_based else [mode]
    return {
        "mode": "quotes" if quote_based else mode,
        "capabilities": {
            "sell": sell,
            "schedule": "slot" if mode == "bookings" else "asap",
            "stock": "flag",
            "fulfillment": ["in_house"],
            "acceptance": acceptance,
            "payment": "now",
        },
        "labels": {},
        "defaults": {
            "hold_ttl_minutes": 15,
            "owner_hold_ttl_minutes": 30,
            "slot_increment_minutes": 15,
            "lead_time_minutes": lead_time_minutes,
            "deposit_bps": 0,
            "timezone": timezone,
            "delivery_fee_cents": 0,
            "delivery_radius_km": 0,
        },
    }


async def _tenant(
    conn: asyncpg.Connection[Any],
    prefix: str,
    *,
    ordering: dict[str, Any] | None = None,
) -> UUID:
    tenant_id: UUID = await conn.fetchval(
        "insert into tenants (slug, name) values ($1, $2) returning id",
        f"{prefix}-{uuid4().hex[:8]}",
        prefix,
    )
    config = {"ordering": ordering} if ordering is not None else {}
    await conn.execute(
        "insert into tenant_config (tenant_id, config) values ($1, $2::jsonb)",
        tenant_id,
        json.dumps(config),
    )
    return tenant_id


async def _conversation(
    conn: asyncpg.Connection[Any],
    tenant_id: UUID,
    *,
    name: str | None = "Ada",
    email: str | None = "ada@example.com",
) -> UUID:
    conversation_id: UUID = await conn.fetchval(
        "insert into conversations (tenant_id, customer_ref, customer_email) "
        "values ($1, $2, $3) returning id",
        tenant_id,
        name,
        email,
    )
    return conversation_id


async def _offering(
    conn: asyncpg.Connection[Any],
    tenant_id: UUID,
    *,
    name: str = "Dish",
    price_cents: int = 500,
    stock_mode: str = "none",
    sold_out: bool = False,
    time_mode: str = "none",
    duration_minutes: int | None = None,
    buffer_before_minutes: int = 0,
    buffer_after_minutes: int = 0,
) -> UUID:
    offering_id: UUID = await conn.fetchval(
        """
        insert into offerings (
          tenant_id, name, price_cents, stock_mode, sold_out, time_mode,
          duration_minutes, buffer_before_minutes, buffer_after_minutes
        ) values ($1, $2, $3, $4, $5, $6, $7, $8, $9) returning id
        """,
        tenant_id,
        name,
        price_cents,
        stock_mode,
        sold_out,
        time_mode,
        duration_minutes,
        buffer_before_minutes,
        buffer_after_minutes,
    )
    return offering_id


async def _pool(
    conn: asyncpg.Connection[Any],
    tenant_id: UUID,
    kind: str,
    capacity_value: int,
    *,
    offering_id: UUID | None = None,
) -> UUID:
    pool_id: UUID = await conn.fetchval(
        "insert into capacity_pools (tenant_id, kind, name, capacity, offering_id) "
        "values ($1, $2, $3, $4, $5) returning id",
        tenant_id,
        kind,
        f"{kind}-pool",
        capacity_value,
        offering_id,
    )
    return pool_id


async def _requirement(
    conn: asyncpg.Connection[Any],
    tenant_id: UUID,
    offering_id: UUID,
    pool_id: UUID,
    *,
    quantity_per_unit: int = 1,
    per_order: int = 0,
) -> None:
    await conn.execute(
        "insert into offering_capacity_requirements "
        "(tenant_id, offering_id, pool_id, quantity_per_unit, per_order) "
        "values ($1, $2, $3, $4, $5)",
        tenant_id,
        offering_id,
        pool_id,
        quantity_per_unit,
        per_order,
    )


async def _category(conn: asyncpg.Connection[Any], tenant_id: UUID, name: str) -> UUID:
    category_id: UUID = await conn.fetchval(
        "insert into offering_categories (tenant_id, name, normalized_key) "
        "values ($1, $2, $3) returning id",
        tenant_id,
        name,
        name.lower(),
    )
    return category_id


async def _membership(
    conn: asyncpg.Connection[Any],
    tenant_id: UUID,
    offering_id: UUID,
    category_id: UUID,
    *,
    position: int = 0,
) -> None:
    await conn.execute(
        "insert into offering_category_memberships "
        "(tenant_id, offering_id, category_id, position, is_primary) "
        "values ($1, $2, $3, $4, true)",
        tenant_id,
        offering_id,
        category_id,
        position,
    )


async def _weekly_rules(
    conn: asyncpg.Connection[Any],
    tenant_id: UUID,
    pool_id: UUID,
    *,
    timezone: str = "UTC",
) -> None:
    for weekday in range(7):
        await conn.execute(
            "insert into availability_rules "
            "(tenant_id, pool_id, weekday, starts_at, ends_at, timezone) "
            "values ($1, $2, $3, '09:00', '17:00', $4)",
            tenant_id,
            pool_id,
            weekday,
            timezone,
        )


async def _draft_order(
    conn: asyncpg.Connection[Any],
    tenant_id: UUID,
    conversation_id: UUID,
    offering_id: UUID,
    *,
    quantity: int = 1,
    total_cents: int = 500,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
) -> UUID:
    order_id: UUID = await conn.fetchval(
        """
        insert into orders (
          tenant_id, ref_code, kind, status, state, conversation_id,
          customer_ref, total_cents, starts_at, ends_at
        ) values ($1, $2, 'order', 'Draft', 'draft', $3, 'Ada', $4, $5, $6)
        returning id
        """,
        tenant_id,
        order_ref(),
        conversation_id,
        total_cents,
        starts_at,
        ends_at,
    )
    await conn.execute(
        """
        insert into order_lines (
          tenant_id, order_id, offering_id, name_snapshot, quantity,
          unit_price_cents, line_total_cents
        ) values ($1, $2, $3, 'Dish', $4, 500, $5)
        """,
        tenant_id,
        order_id,
        offering_id,
        quantity,
        total_cents,
    )
    return order_id


def _ctx(
    tenant_id: UUID,
    conversation_id: UUID,
    *,
    ordering: dict[str, Any],
    name: str | None = "Ada",
    email: str | None = "ada@example.com",
    slug: str = "test-shop",
) -> tools.ToolContext:
    return tools.ToolContext(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        customer_name=name,
        customer_email=email,
        slug=slug,
        ordering=ordering,
    )


async def _slot_fixture(
    conn: asyncpg.Connection[Any],
    tenant_id: UUID,
    *,
    with_stock: bool = False,
    capacity_value: int = 1,
) -> tuple[UUID, UUID, UUID | None]:
    offering_id = await _offering(
        conn,
        tenant_id,
        name="Haircut",
        price_cents=500,
        stock_mode="counted" if with_stock else "none",
        time_mode="slot",
        duration_minutes=30,
    )
    slot_pool = await _pool(conn, tenant_id, "slot", capacity_value)
    await _requirement(conn, tenant_id, offering_id, slot_pool)
    await _weekly_rules(conn, tenant_id, slot_pool)
    stock_pool = None
    if with_stock:
        stock_pool = await _pool(conn, tenant_id, "stock", 5)
        await _requirement(conn, tenant_id, offering_id, stock_pool)
    return offering_id, slot_pool, stock_pool


async def _tomorrow() -> datetime:
    now = datetime.now(UTC)
    return (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)


# --- schema guard -----------------------------------------------------------


def test_no_arg_model_declares_money_time_or_state() -> None:
    assert set(tools.ORDER_TOOL_ARGS) == tools.ORDER_TOOL_NAMES
    for name, model in tools.ORDER_TOOL_ARGS.items():
        for field in _FORBIDDEN:
            assert field not in model.model_fields, f"{name} declares {field}"
            with pytest.raises(ValidationError):
                model.model_validate({**_MINIMAL_ARGS[name], field: 1})
        # A line selection cannot carry money either.
        assert "unit_price_cents" not in tools.OrderLineSelection.model_fields


def test_raw_timestamps_are_not_accepted_as_slot_input() -> None:
    line = {"offering_id": str(uuid4()), "quantity": 1}
    with pytest.raises(ValidationError):
        tools.StartOrderArgs.model_validate(
            {"lines": [line], "starts_at": "2030-01-01T00:00:00+00:00"}
        )
    with pytest.raises(ValidationError):
        tools.RescheduleOrderArgs.model_validate(
            {"order_ref": "O-1", "starts_at": "2030-01-01T00:00:00+00:00"}
        )
    assert "slot_token" in tools.StartOrderArgs.model_fields
    assert "slot_token" in tools.RescheduleOrderArgs.model_fields


# --- gating -----------------------------------------------------------------


def _package() -> ContextPackage:
    return ContextPackage(tenant_id=uuid4(), version=datetime.now(UTC))


def test_no_ordering_config_means_none_of_the_nine() -> None:
    names = {spec.name for spec in _tools_for(_package())}
    assert names.isdisjoint(tools.ORDER_TOOL_NAMES)


def test_gating_follows_the_conversation() -> None:
    ordering = _ordering()
    reads = {spec.name for spec in _tools_for(_package(), ordering=ordering)}
    assert {"check_availability", "get_order_status"} <= reads
    assert reads.isdisjoint(
        {
            "start_order",
            "create_lead",
            "update_order",
            "confirm_order",
            "create_payment_link",
            "cancel_order",
            "reschedule_order",
        }
    )

    known = {spec.name for spec in _tools_for(_package(), ordering=ordering, identity=True)}
    assert {"start_order", "create_lead"} <= known
    assert {
        "update_order",
        "confirm_order",
        "create_payment_link",
        "cancel_order",
        "reschedule_order",
    }.isdisjoint(known)

    open_order = {
        spec.name
        for spec in _tools_for(_package(), ordering=ordering, identity=True, open_order=True)
    }
    assert {
        "update_order",
        "confirm_order",
        "create_payment_link",
        "cancel_order",
        "reschedule_order",
    } <= open_order


def test_prompt_carries_ordering_guidance_only_when_ordering_is_on() -> None:
    package = _package()
    with_ordering = _system_prompt(package, fixed_spotlight(), ordering=_ordering())
    without = _system_prompt(package, fixed_spotlight())
    assert "slot_token" in with_ordering
    assert "slot_token" not in without


async def test_the_handler_refuses_without_an_ordering_config() -> None:
    ctx = tools.ToolContext(
        tenant_id=uuid4(),
        conversation_id=uuid4(),
        customer_name="Ada",
        customer_email="ada@example.com",
        slug="test-shop",
        ordering={},
    )

    result = await tools.run_order_tool(
        "get_order_status", ctx, tools.GetOrderStatusArgs(ref_code="O-1")
    )

    assert result == {"ok": False, "error": "ordering_disabled"}


# --- slots ------------------------------------------------------------------


def test_slot_token_round_trip_and_rejections() -> None:
    tenant_id = uuid4()
    conversation_id = uuid4()
    offering_id = uuid4()
    start = datetime(2030, 1, 2, 9, 0, tzinfo=UTC)
    end = start + timedelta(minutes=30)
    now = datetime(2030, 1, 1, 9, 0, tzinfo=UTC)

    token = sign_slot(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        offering_id=offering_id,
        starts_at=start,
        ends_at=end,
        ttl_minutes=15,
        now=now,
    )
    slot = verify_slot(token, tenant_id=tenant_id, conversation_id=conversation_id, now=now)
    assert slot.starts_at == start
    assert slot.ends_at == end
    assert slot.offering_id == offering_id
    assert slot.conversation_id == conversation_id

    with pytest.raises(SlotTokenError):
        verify_slot(token, tenant_id=uuid4(), conversation_id=conversation_id, now=now)
    with pytest.raises(SlotTokenError):
        verify_slot(token, tenant_id=tenant_id, conversation_id=uuid4(), now=now)
    with pytest.raises(SlotTokenError):
        verify_slot(
            token,
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            now=now + timedelta(minutes=16),
        )

    body, signature = token.split(".", 1)
    tampered = f"{body[:-1]}{'A' if body[-1] != 'A' else 'B'}.{signature}"
    with pytest.raises(SlotTokenError):
        verify_slot(tampered, tenant_id=tenant_id, conversation_id=conversation_id, now=now)


# --- confirmation consent ---------------------------------------------------


@pytest.mark.parametrize(
    "message",
    [
        "don't confirm",
        "not okay",
        "not sure",
        "no",
        "wait",
        "can you confirm?",
        "I cannot confirm",
        "I couldn't confirm",
        "unable to confirm",
        "can you confirm",
        "shouldn't confirm",
    ],
)
def test_affirmative_check_refuses_negation_and_questions(message: str) -> None:
    assert tools._is_affirmative(message) is False


@pytest.mark.parametrize(
    "message", ["Yes please", "Go ahead", "That's right", "sure", "Please confirm"]
)
def test_affirmative_check_accepts_a_plain_yes(message: str) -> None:
    assert tools._is_affirmative(message) is True


# --- availability and start_order ------------------------------------------


async def test_check_availability_writes_no_holds(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(mode="bookings")
    tenant_id = await _tenant(superuser_conn, "tool-avail", ordering=ordering)
    offering_id, _, _ = await _slot_fixture(superuser_conn, tenant_id)
    ctx = _ctx(tenant_id, uuid4(), ordering=ordering)

    before = await superuser_conn.fetchval(
        "select count(*) from capacity_holds where tenant_id = $1", tenant_id
    )
    result = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(offering_id), from_date=str((await _tomorrow()).date())
        ),
    )
    after = await superuser_conn.fetchval(
        "select count(*) from capacity_holds where tenant_id = $1", tenant_id
    )

    assert result["ok"] is True
    assert result["slots"]
    assert result["slots"][0]["slot_token"]
    assert before == after == 0


async def test_start_order_returns_the_engine_total(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-total", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id, price_cents=500)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    result = await tools.start_order(
        ctx,
        tools.StartOrderArgs(
            lines=[tools.OrderLineSelection(offering_id=str(offering_id), quantity=2)]
        ),
    )

    assert result["ok"] is True
    assert result["total_cents"] == 1000
    assert result["state"] == "confirmed"
    stored = await superuser_conn.fetchval(
        "select total_cents from orders where tenant_id = $1 and ref_code = $2",
        tenant_id,
        result["ref_code"],
    )
    assert stored == 1000


async def test_start_order_before_identity_is_refused(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-identity", ordering=ordering)
    offering_id = await _offering(superuser_conn, tenant_id)
    ctx = _ctx(tenant_id, uuid4(), ordering=ordering, name=None, email=None)

    result = await tools.start_order(
        ctx,
        tools.StartOrderArgs(
            lines=[tools.OrderLineSelection(offering_id=str(offering_id), quantity=1)]
        ),
    )

    assert result == {"ok": False, "error": "identity_required"}


async def test_sold_out_returns_alternatives_from_the_same_category(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-soldout", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    category_id = await _category(superuser_conn, tenant_id, "Plates")
    sold_out = await _offering(
        superuser_conn, tenant_id, name="Sold out dish", stock_mode="flag", sold_out=True
    )
    other = await _offering(superuser_conn, tenant_id, name="Other dish", stock_mode="none")
    for position, offering_id in enumerate((sold_out, other)):
        await _membership(superuser_conn, tenant_id, offering_id, category_id, position=position)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    result = await tools.start_order(
        ctx,
        tools.StartOrderArgs(
            lines=[tools.OrderLineSelection(offering_id=str(sold_out), quantity=1)]
        ),
    )

    assert result["ok"] is False
    assert result["error"] == "sold_out"
    assert [row["offering_id"] for row in result["alternatives"]] == [str(other)]


async def test_full_slot_returns_slot_taken_and_alternatives(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(mode="bookings")
    tenant_id = await _tenant(superuser_conn, "tool-slotfull", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id, _, _ = await _slot_fixture(superuser_conn, tenant_id, capacity_value=1)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    first = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(offering_id), from_date=str((await _tomorrow()).date())
        ),
    )
    chosen = first["slots"][0]
    # A competing booking wins the only seat at that time.
    await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        time_mode="slot",
        starts_at=datetime.fromisoformat(chosen["start"]),
        ends_at=datetime.fromisoformat(chosen["end"]),
        timezone="UTC",
    )

    result = await tools.start_order(
        ctx,
        tools.StartOrderArgs(
            lines=[tools.OrderLineSelection(offering_id=str(offering_id), quantity=1)],
            slot_token=chosen["slot_token"],
        ),
    )

    assert result["ok"] is False
    assert result["error"] == "slot_taken"
    assert result["slots"]
    assert all(row["start"] != chosen["start"] for row in result["slots"])


async def test_expired_slot_token_returns_fresh_alternatives(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(mode="bookings")
    tenant_id = await _tenant(superuser_conn, "tool-expired", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id, _, _ = await _slot_fixture(superuser_conn, tenant_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    start = datetime(2030, 1, 2, 9, 0, tzinfo=UTC)
    expired = sign_slot(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        offering_id=offering_id,
        starts_at=start,
        ends_at=start + timedelta(minutes=30),
        ttl_minutes=15,
        now=datetime.now(UTC) - timedelta(hours=1),
    )
    result = await tools.start_order(
        ctx,
        tools.StartOrderArgs(
            lines=[tools.OrderLineSelection(offering_id=str(offering_id), quantity=1)],
            slot_token=expired,
        ),
    )

    assert result["ok"] is False
    assert result["error"] == "slot_expired"
    assert result["slots"]


async def test_token_minted_for_one_offering_cannot_start_another(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(mode="bookings")
    tenant_id = await _tenant(superuser_conn, "tool-slot-binding", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id, _, _ = await _slot_fixture(superuser_conn, tenant_id)
    other = await _offering(superuser_conn, tenant_id, name="Other", time_mode="slot")
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)
    first = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(offering_id), from_date=str((await _tomorrow()).date())
        ),
    )

    result = await tools.start_order(
        ctx,
        tools.StartOrderArgs(
            lines=[tools.OrderLineSelection(offering_id=str(other), quantity=1)],
            slot_token=first["slots"][0]["slot_token"],
        ),
    )

    assert result == {"ok": False, "error": "slot_not_applicable"}


async def test_token_for_a_stock_only_offering_is_not_applicable(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-slot-stock", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    stock_pool = await _pool(superuser_conn, tenant_id, "stock", 3)
    await _requirement(superuser_conn, tenant_id, offering_id, stock_pool)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)
    start = datetime.now(UTC) + timedelta(days=1)
    token = sign_slot(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        offering_id=offering_id,
        starts_at=start,
        ends_at=start + timedelta(minutes=30),
    )

    result = await tools.start_order(
        ctx,
        tools.StartOrderArgs(
            lines=[tools.OrderLineSelection(offering_id=str(offering_id), quantity=1)],
            slot_token=token,
        ),
    )

    assert result == {"ok": False, "error": "slot_not_applicable"}


async def test_start_order_rejects_a_slot_inside_the_tenant_lead_time(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(mode="bookings", lead_time_minutes=60)
    tenant_id = await _tenant(superuser_conn, "tool-slot-lead", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id, _, _ = await _slot_fixture(superuser_conn, tenant_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)
    start = datetime.now(UTC) + timedelta(minutes=30)
    token = sign_slot(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        offering_id=offering_id,
        starts_at=start,
        ends_at=start + timedelta(minutes=30),
    )

    result = await tools.start_order(
        ctx,
        tools.StartOrderArgs(
            lines=[tools.OrderLineSelection(offering_id=str(offering_id), quantity=1)],
            slot_token=token,
        ),
    )

    assert result["ok"] is False
    assert result["error"] == "slot_expired"
    assert "slots" in result


# --- confirm ----------------------------------------------------------------


async def test_confirm_needs_the_customers_own_yes(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-confirm", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id)
    order_id = await _draft_order(
        superuser_conn, tenant_id, conversation_id, offering_id, total_cents=500
    )
    ref = await superuser_conn.fetchval("select ref_code from orders where id = $1", order_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)
    args = tools.ConfirmOrderArgs(order_ref=ref, customer_confirmed=True)

    no_flag = await tools.confirm_order(
        ctx, tools.ConfirmOrderArgs(order_ref=ref), last_customer_message="yes"
    )
    assert no_flag["error"] == "confirmation_required"

    no_message = await tools.confirm_order(ctx, args, last_customer_message="how much is it?")
    assert no_message["error"] == "confirmation_required"
    assert (
        await superuser_conn.fetchval("select state from orders where id = $1", order_id) == "draft"
    )

    confirmed = await tools.confirm_order(ctx, args, last_customer_message="Yes please")
    assert confirmed["ok"] is True, confirmed
    assert confirmed["state"] == "confirmed"
    assert confirmed["total_cents"] == 500


async def test_confirm_rejects_when_the_hold_expired_and_capacity_was_taken(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-confirm-taken", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    stock_pool = await _pool(superuser_conn, tenant_id, "stock", 1)
    await _requirement(superuser_conn, tenant_id, offering_id, stock_pool)
    order_id = await _draft_order(superuser_conn, tenant_id, conversation_id, offering_id)
    past = datetime.now(UTC) - timedelta(minutes=20)
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        await capacity.reserve(conn, tenant_id, order_id, now=past)
        await capacity.expire_holds(conn, tenant_id)
    # Another customer takes the only unit while this draft sat idle.
    await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
    )
    ref = await superuser_conn.fetchval("select ref_code from orders where id = $1", order_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    result = await tools.confirm_order(
        ctx,
        tools.ConfirmOrderArgs(order_ref=ref, customer_confirmed=True),
        last_customer_message="yes",
    )

    assert result["ok"] is False
    assert result["error"] == "sold_out"
    assert (
        await superuser_conn.fetchval("select state from orders where id = $1", order_id) == "draft"
    )


# --- status and payment -----------------------------------------------------


async def test_order_status_requires_matching_contact(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-status", ordering=ordering)
    owner_conversation = await _conversation(superuser_conn, tenant_id)
    other_conversation = await _conversation(
        superuser_conn, tenant_id, name="Sam", email="sam@example.com"
    )
    offering_id = await _offering(superuser_conn, tenant_id)
    order = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        conversation_id=owner_conversation,
        customer_ref="Ada",
    )

    wrong = await tools.get_order_status(
        _ctx(tenant_id, other_conversation, ordering=ordering, name="Sam", email="sam@example.com"),
        tools.GetOrderStatusArgs(ref_code=order["ref_code"]),
    )
    assert wrong == {"ok": False, "error": "not_found"}

    found = await tools.get_order_status(
        _ctx(tenant_id, owner_conversation, ordering=ordering),
        tools.GetOrderStatusArgs(ref_code=order["ref_code"]),
    )
    assert found["ok"] is True
    assert found["state"] == "confirmed"
    assert found["total_cents"] == 500


async def test_cross_tenant_start_order_and_status_are_refused(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_a = await _tenant(superuser_conn, "tool-xtenant-a", ordering=ordering)
    tenant_b = await _tenant(superuser_conn, "tool-xtenant-b", ordering=ordering)
    conversation_a = await _conversation(superuser_conn, tenant_a)
    conversation_b = await _conversation(superuser_conn, tenant_b)
    offering_b = await _offering(superuser_conn, tenant_b)
    order_b = await orders.create_order(
        tenant_id=tenant_b,
        lines=[orders.OrderLineInput(offering_id=offering_b, quantity=1)],
        conversation_id=conversation_b,
        customer_ref="Ada",
    )
    ctx_a = _ctx(tenant_a, conversation_a, ordering=ordering)

    started = await tools.start_order(
        ctx_a,
        tools.StartOrderArgs(
            lines=[tools.OrderLineSelection(offering_id=str(offering_b), quantity=1)]
        ),
    )
    assert started["ok"] is False
    assert (
        await superuser_conn.fetchval("select count(*) from orders where tenant_id = $1", tenant_a)
        == 0
    )

    status = await tools.get_order_status(
        ctx_a, tools.GetOrderStatusArgs(ref_code=order_b["ref_code"])
    )
    assert status == {"ok": False, "error": "not_found"}
    # The order is untouched and still belongs to its own tenant.
    assert (
        await superuser_conn.fetchval("select tenant_id from orders where id = $1", order_b["id"])
        == tenant_b
    )


async def test_payment_link_amount_comes_from_the_ledger(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-pay", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id, price_cents=750)
    order = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        conversation_id=conversation_id,
        customer_ref="Ada",
    )
    ledger = await superuser_conn.fetchrow(
        "select id, amount_cents, currency from payments where tenant_id = $1 and order_id = $2",
        tenant_id,
        order["id"],
    )
    assert ledger is not None
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering, slug="ada-shop")

    result = await tools.create_payment_link(
        ctx, tools.CreatePaymentLinkArgs(order_ref=order["ref_code"])
    )

    assert result["ok"] is True
    assert result["amount_cents"] == ledger["amount_cents"] == 750
    assert result["url"].startswith("http://localhost:3000/ada-shop/pay/")
    assert result["url"].endswith(str(ledger["id"]))
    assert result["url"].startswith("http")


# --- draft update, cancel, reschedule --------------------------------------


async def test_update_order_replaces_lines_and_reprices(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-update", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    first = await _offering(superuser_conn, tenant_id, name="First", price_cents=500)
    second = await _offering(superuser_conn, tenant_id, name="Second", price_cents=400)
    order_id = await _draft_order(
        superuser_conn, tenant_id, conversation_id, first, quantity=1, total_cents=500
    )
    ref = await superuser_conn.fetchval("select ref_code from orders where id = $1", order_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    result = await tools.update_order(
        ctx,
        tools.UpdateOrderArgs(
            order_ref=ref,
            lines=[tools.OrderLineSelection(offering_id=str(second), quantity=2)],
        ),
    )

    assert result["ok"] is True
    assert result["total_cents"] == 800
    lines = await superuser_conn.fetch(
        "select offering_id, quantity from order_lines where order_id = $1", order_id
    )
    assert [(row["offering_id"], row["quantity"]) for row in lines] == [(second, 2)]


async def test_update_order_rolls_back_when_the_new_lines_do_not_fit(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-update-rollback", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    stock_pool = await _pool(superuser_conn, tenant_id, "stock", 2)
    await _requirement(superuser_conn, tenant_id, offering_id, stock_pool)
    order_id = await _draft_order(
        superuser_conn, tenant_id, conversation_id, offering_id, quantity=1, total_cents=500
    )
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        await capacity.reserve(conn, tenant_id, order_id)
    # A competing confirmed order takes the other unit, leaving one free.
    await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        conversation_id=conversation_id,
        customer_ref="Ada",
    )
    ref = await superuser_conn.fetchval("select ref_code from orders where id = $1", order_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    result = await tools.update_order(
        ctx,
        tools.UpdateOrderArgs(
            order_ref=ref,
            lines=[tools.OrderLineSelection(offering_id=str(offering_id), quantity=2)],
        ),
    )

    assert result["ok"] is False
    assert result["error"] == "sold_out"
    lines = await superuser_conn.fetch(
        "select offering_id, quantity from order_lines where order_id = $1", order_id
    )
    assert [(row["offering_id"], row["quantity"]) for row in lines] == [(offering_id, 1)]
    holds = await superuser_conn.fetch(
        "select state, quantity from capacity_holds where order_id = $1", order_id
    )
    assert [(row["state"], row["quantity"]) for row in holds] == [("held", 1)]


async def test_cancel_order_releases_holds(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-cancel", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id, stock_mode="counted")
    stock_pool = await _pool(superuser_conn, tenant_id, "stock", 3)
    await _requirement(superuser_conn, tenant_id, offering_id, stock_pool)
    order_id = await _draft_order(
        superuser_conn, tenant_id, conversation_id, offering_id, quantity=2, total_cents=1000
    )
    async with db.tenant_context(tenant_id, "tenant_admin") as conn:
        await capacity.reserve(conn, tenant_id, order_id)
    ref = await superuser_conn.fetchval("select ref_code from orders where id = $1", order_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    result = await tools.cancel_order(ctx, tools.CancelOrderArgs(order_ref=ref))

    assert result["ok"] is True
    assert result["state"] == "cancelled"
    states = await superuser_conn.fetch(
        "select state from capacity_holds where tenant_id = $1 and order_id = $2",
        tenant_id,
        order_id,
    )
    assert {row["state"] for row in states} == {"released"}


async def test_cancel_inside_the_lead_window_is_too_late(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(lead_time_minutes=30)
    tenant_id = await _tenant(superuser_conn, "tool-cancel-late", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id)
    starts_at = datetime.now(UTC) + timedelta(minutes=5)
    order_id = await _draft_order(
        superuser_conn,
        tenant_id,
        conversation_id,
        offering_id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=30),
    )
    ref = await superuser_conn.fetchval("select ref_code from orders where id = $1", order_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    result = await tools.cancel_order(ctx, tools.CancelOrderArgs(order_ref=ref))

    assert result["ok"] is False
    assert result["error"] == "too_late"
    assert (
        await superuser_conn.fetchval("select state from orders where id = $1", order_id) == "draft"
    )


async def test_reschedule_moves_interval_holds_and_keeps_stock(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(mode="bookings")
    tenant_id = await _tenant(superuser_conn, "tool-resched", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id, slot_pool, stock_pool = await _slot_fixture(
        superuser_conn, tenant_id, with_stock=True
    )
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)
    first = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(offering_id), from_date=str((await _tomorrow()).date())
        ),
    )
    order = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        conversation_id=conversation_id,
        customer_ref="Ada",
        time_mode="slot",
        starts_at=datetime.fromisoformat(first["slots"][0]["start"]),
        ends_at=datetime.fromisoformat(first["slots"][0]["end"]),
        timezone="UTC",
    )
    stock_hold = await superuser_conn.fetchrow(
        "select id, starts_at from capacity_holds where tenant_id = $1 and order_id = $2 "
        "and pool_id = $3",
        tenant_id,
        order["id"],
        stock_pool,
    )
    assert stock_hold is not None
    second = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(offering_id), from_date=str((await _tomorrow()).date())
        ),
    )
    new_slot = second["slots"][0]

    result = await tools.reschedule_order(
        ctx,
        tools.RescheduleOrderArgs(order_ref=order["ref_code"], slot_token=new_slot["slot_token"]),
    )

    assert result["ok"] is True
    assert result["starts_at"] == new_slot["start"]
    stock_after = await superuser_conn.fetchrow(
        "select id, starts_at, state from capacity_holds where id = $1", stock_hold["id"]
    )
    assert stock_after is not None
    assert stock_after["id"] == stock_hold["id"]
    assert stock_after["state"] == "committed"
    moved = await superuser_conn.fetch(
        "select starts_at, state from capacity_holds where tenant_id = $1 and order_id = $2 "
        "and pool_id = $3",
        tenant_id,
        order["id"],
        slot_pool,
    )
    active = [row for row in moved if row["state"] != "released"]
    assert {(row["starts_at"].isoformat(), row["state"]) for row in active} == {
        (new_slot["start"], "committed")
    }
    assert any(row["state"] == "released" for row in moved)


async def test_failed_reschedule_leaves_the_old_slot(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(mode="bookings")
    tenant_id = await _tenant(superuser_conn, "tool-resched-fail", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id, slot_pool, _ = await _slot_fixture(superuser_conn, tenant_id, capacity_value=1)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)
    first = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(offering_id), from_date=str((await _tomorrow()).date())
        ),
    )
    old_slot = first["slots"][0]
    order = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        conversation_id=conversation_id,
        customer_ref="Ada",
        time_mode="slot",
        starts_at=datetime.fromisoformat(old_slot["start"]),
        ends_at=datetime.fromisoformat(old_slot["end"]),
        timezone="UTC",
    )
    second = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(offering_id), from_date=str((await _tomorrow()).date())
        ),
    )
    new_slot = second["slots"][0]
    # A competing booking takes the slot before the customer's reschedule lands.
    await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        time_mode="slot",
        starts_at=datetime.fromisoformat(new_slot["start"]),
        ends_at=datetime.fromisoformat(new_slot["end"]),
        timezone="UTC",
    )

    result = await tools.reschedule_order(
        ctx,
        tools.RescheduleOrderArgs(order_ref=order["ref_code"], slot_token=new_slot["slot_token"]),
    )

    assert result["ok"] is False
    assert result["error"] == "slot_taken"
    stored = await superuser_conn.fetchrow(
        "select starts_at from orders where tenant_id = $1 and id = $2",
        tenant_id,
        order["id"],
    )
    assert stored is not None
    assert stored["starts_at"].isoformat() == old_slot["start"]
    held = await superuser_conn.fetch(
        "select starts_at, state from capacity_holds where tenant_id = $1 and order_id = $2 "
        "and pool_id = $3",
        tenant_id,
        order["id"],
        slot_pool,
    )
    assert {(row["starts_at"].isoformat(), row["state"]) for row in held} == {
        (old_slot["start"], "committed")
    }


async def test_reschedule_rejects_an_expired_token(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(mode="bookings")
    tenant_id = await _tenant(superuser_conn, "tool-resched-expired", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id, _, _ = await _slot_fixture(superuser_conn, tenant_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)
    first = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(offering_id), from_date=str((await _tomorrow()).date())
        ),
    )
    order = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        conversation_id=conversation_id,
        customer_ref="Ada",
        time_mode="slot",
        starts_at=datetime.fromisoformat(first["slots"][0]["start"]),
        ends_at=datetime.fromisoformat(first["slots"][0]["end"]),
        timezone="UTC",
    )
    start = datetime(2030, 1, 2, 9, 0, tzinfo=UTC)
    expired = sign_slot(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        offering_id=offering_id,
        starts_at=start,
        ends_at=start + timedelta(minutes=30),
        now=datetime.now(UTC) - timedelta(hours=1),
    )

    result = await tools.reschedule_order(
        ctx, tools.RescheduleOrderArgs(order_ref=order["ref_code"], slot_token=expired)
    )

    assert result["ok"] is False
    assert result["error"] == "slot_expired"


async def test_reschedule_rejects_a_token_for_another_offering(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(mode="bookings")
    tenant_id = await _tenant(superuser_conn, "tool-resched-binding", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id, _, _ = await _slot_fixture(superuser_conn, tenant_id)
    other, _, _ = await _slot_fixture(superuser_conn, tenant_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)
    first = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(offering_id), from_date=str((await _tomorrow()).date())
        ),
    )
    order = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        conversation_id=conversation_id,
        customer_ref="Ada",
        time_mode="slot",
        starts_at=datetime.fromisoformat(first["slots"][0]["start"]),
        ends_at=datetime.fromisoformat(first["slots"][0]["end"]),
        timezone="UTC",
    )
    other_slot = await tools.check_availability(
        ctx,
        tools.CheckAvailabilityArgs(
            offering_id=str(other), from_date=str((await _tomorrow()).date())
        ),
    )

    result = await tools.reschedule_order(
        ctx,
        tools.RescheduleOrderArgs(
            order_ref=order["ref_code"], slot_token=other_slot["slots"][0]["slot_token"]
        ),
    )

    assert result == {"ok": False, "error": "slot_not_applicable"}


# --- leads ------------------------------------------------------------------


async def test_create_lead_writes_one_chat_row(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering(quote_based=True)
    tenant_id = await _tenant(superuser_conn, "tool-lead", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id, name="Deep clean")
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    result = await tools.create_lead(
        ctx,
        tools.CreateLeadArgs(
            offering_id=str(offering_id),
            preferred_window="next Tuesday morning",
            notes="two bedrooms",
        ),
    )

    assert result["ok"] is True
    assert result["status"] == "new"
    rows = await superuser_conn.fetch(
        "select source, intent, customer_name, customer_email, notes "
        "from leads where tenant_id = $1",
        tenant_id,
    )
    assert len(rows) == 1
    assert rows[0]["source"] == "chat"
    assert rows[0]["intent"] == "quote"
    assert rows[0]["customer_name"] == "Ada"
    assert "next Tuesday morning" in rows[0]["notes"]


async def test_create_lead_is_refused_for_an_instant_mode(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-lead-no", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    ctx = _ctx(tenant_id, conversation_id, ordering=ordering)

    result = await tools.create_lead(ctx, tools.CreateLeadArgs())

    assert result == {"ok": False, "error": "quotes_not_enabled"}


# --- agent wiring -----------------------------------------------------------


class _NoopReranker(Reranker):
    async def rerank(
        self, *, query: str, candidates: list[RetrievedChunk], top_k: int
    ) -> list[RetrievedChunk]:
        return candidates[:top_k]


async def test_agent_delivers_the_engine_total_from_a_tool_turn(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-graph", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id, price_cents=500)
    provider = ToolAwareFakeProvider(
        tool_call_sequence=[
            ToolTurn(
                tool_calls=[
                    ToolCall(
                        id="call_order",
                        name="start_order",
                        args={"lines": [{"offering_id": str(offering_id), "quantity": 2}]},
                    )
                ]
            ),
            ToolTurn(text="That comes to $10.00 total."),
        ],
        extract_route="conversation",
    )
    state: AgentState = {
        "conversation_id": str(conversation_id),
        "tenant_id": str(tenant_id),
        "messages": [{"role": "customer", "content": "two dishes please"}],
        "route": None,
        "route_confidence": None,
        "retrieved_chunks": [],
        "selections": [],
        "engine_quote": None,
        "draft_response": "",
        "inspection": None,
        "escalated": False,
    }

    final_state = await build_graph().ainvoke(
        state,
        context=GraphContext(
            tenant_id=tenant_id,
            provider=provider,
            embedder=ZeroEmbedder(),
            reranker=_NoopReranker(),
        ),
    )

    assert final_state["draft_response"] == "That comes to $10.00 total."
    stored = await superuser_conn.fetchval(
        "select total_cents from orders where tenant_id = $1", tenant_id
    )
    assert stored == 1000


async def test_payment_link_amount_in_prose_is_not_redrafted(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    ordering = _ordering()
    tenant_id = await _tenant(superuser_conn, "tool-graph-pay", ordering=ordering)
    conversation_id = await _conversation(superuser_conn, tenant_id)
    offering_id = await _offering(superuser_conn, tenant_id, price_cents=750)
    order = await orders.create_order(
        tenant_id=tenant_id,
        lines=[orders.OrderLineInput(offering_id=offering_id, quantity=1)],
        conversation_id=conversation_id,
        customer_ref="Ada",
    )
    provider = ToolAwareFakeProvider(
        tool_call_sequence=[
            ToolTurn(
                tool_calls=[
                    ToolCall(
                        id="call_pay",
                        name="create_payment_link",
                        args={"order_ref": order["ref_code"]},
                    )
                ]
            ),
            ToolTurn(text="You can pay the $7.50 here."),
        ],
        extract_route="conversation",
    )
    state: AgentState = {
        "conversation_id": str(conversation_id),
        "tenant_id": str(tenant_id),
        "messages": [{"role": "customer", "content": "how do I pay?"}],
        "route": None,
        "route_confidence": None,
        "retrieved_chunks": [],
        "selections": [],
        "engine_quote": None,
        "draft_response": "",
        "inspection": None,
        "escalated": False,
    }

    final_state = await build_graph().ainvoke(
        state,
        context=GraphContext(
            tenant_id=tenant_id,
            provider=provider,
            embedder=ZeroEmbedder(),
            reranker=_NoopReranker(),
        ),
    )

    assert final_state["draft_response"] == "You can pay the $7.50 here."
    assert final_state["price_gate_decision"] == "ok"
    assert 750 in final_state["order_amounts_cents"]

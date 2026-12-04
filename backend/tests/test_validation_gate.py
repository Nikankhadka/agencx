"""T-044: price-provenance validation gate tests.

RELEASE CRITERION (T-018): this test
file is never deleted or skipped. It proves a planted model-authored figure
is caught, redrafted away or escalated, and that clean engine-derived
responses pass with zero false positives.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from typing import Any, get_type_hints

import asyncpg
import pytest

from app.agents.graph import build_graph
from app.agents.price_gate import gate_escalation_message
from app.agents.state import AgentState, GraphContext
from app.features.chat.api import ChatRequest
from app.llm.provider import ChatMessage, ToolCall, ToolTurn
from app.pricing.validation_gate import extract_monetary_figures, validate
from app.retrieval.rerank import Reranker
from app.retrieval.types import RetrievedChunk
from app.services.context_package import ActiveOffering, format_offerings
from app.shared import db
from tests.conftest import _app_dsn_for
from tests.fakes import ToolAwareFakeProvider, ZeroEmbedder

# --- extraction unit tests (pure, no db) -------------------------------------


def _cents(text: str) -> list[int]:
    return [figure.cents for figure in extract_monetary_figures(text)]


def test_extracts_currency_symbol_amounts() -> None:
    assert _cents("that will be $1,299.00 total") == [129900]
    assert _cents("a $99 special") == [9900]
    assert _cents("$ 12.5 handling") == [1250]


def test_extracts_dollars_word_amounts() -> None:
    assert _cents("about 1299 dollars all in") == [129900]
    assert _cents("just 20 bucks") == [2000]
    assert _cents("129.60 USD") == [12960]


def test_extracts_spelled_out_amounts() -> None:
    assert _cents("roughly twelve hundred for the lot") == [120000]
    assert _cents("twenty dollars flat") == [2000]
    assert _cents("one thousand two hundred fifty dollars") == [125000]


def test_ignores_non_monetary_numbers() -> None:
    assert _cents("your order R-1042 ships in 3 days") == []
    assert _cents("two protectors and five cables") == []
    assert _cents("open nine to five") == []


def test_no_double_report_for_symbol_plus_word() -> None:
    assert _cents("$120 dollars") == [12000]


# --- validate() unit tests ----------------------------------------------------

_ENGINE_QUOTE = {
    "quote_id": "q",
    "line_items": [
        {
            "kind": "rule",
            "code": "screen-repair-a",
            "label": "Screen repair (tier A)",
            "quantity": 1,
            "unit_amount_cents": 12000,
            "line_total_cents": 12000,
        }
    ],
    "subtotal_cents": 12000,
    "tax_cents": 960,
    "total_cents": 12960,
    "status": "sent",
}


def test_clean_no_figure_draft_passes() -> None:
    assert validate("The quote card above shows the full breakdown.", _ENGINE_QUOTE) == []


def test_engine_derived_figures_pass() -> None:
    draft = "That's $120.00 for the repair, $9.60 tax, $129.60 total."
    assert validate(draft, _ENGINE_QUOTE) == []


def test_planted_model_authored_figure_is_caught() -> None:
    violations = validate("I can do it for $99!", _ENGINE_QUOTE)
    assert len(violations) == 1
    assert "$99" in violations[0]


def test_db_provenance_figures_pass_without_engine_quote() -> None:
    assert validate("The protector is $15.00.", None, provenance=[1500]) == []
    assert validate("The protector is $19.00.", None, provenance=[1500]) != []


def test_ledger_amounts_from_an_order_tool_pass() -> None:
    """32 slice F: a payment link or status reply quotes a ledger figure, not
    an engine quote. Without the extra server amounts the gate redrafts an
    honest answer."""
    assert validate("You can pay the $7.50 here.", None) != []
    assert validate("You can pay the $7.50 here.", None, extra_cents=[750]) == []
    assert validate("You can pay the $9.50 here.", None, extra_cents=[750]) != []


def test_customer_budget_restated_is_a_violation() -> None:
    assert validate("That's over your $125 budget.", _ENGINE_QUOTE) != []


# --- C-1: owner material as an allowed source --------------------------------

_MENU = "Shawarma plate $16. Catering box, feeds 15, from $285. Delivery 35 dollars."


def test_figure_verbatim_in_owner_material_passes() -> None:
    assert validate("The shawarma plate is $16.", None, material=[_MENU]) == []


def test_from_price_is_not_a_hedge() -> None:
    """The ticket's own example: a menu reading "from $285" must be quotable."""
    assert validate("Catering starts from $285 for 15 people.", None, material=[_MENU]) == []


def test_cents_normalized_equivalence_across_phrasings() -> None:
    assert validate("Delivery is $35.", None, material=[_MENU]) == []
    assert validate("Delivery is $35.00.", None, material=[_MENU]) == []
    assert validate("Delivery is 35 dollars.", None, material=[_MENU]) == []


def test_figure_absent_from_owner_material_is_a_violation() -> None:
    assert validate("The shawarma plate is $18.", None, material=[_MENU]) != []


def test_model_computed_total_is_a_violation() -> None:
    """$16 and $35 are both in the material; their sum is the model's own."""
    violations = validate("Plate plus delivery comes to $51.", None, material=[_MENU])
    assert len(violations) == 1
    assert "$51" in violations[0]


def test_figure_from_another_tenants_material_is_a_violation() -> None:
    assert validate("That's $16.", None, material=["Haircut $45. Beard trim $25."]) != []


def test_material_does_not_widen_the_engine_path() -> None:
    """C-1 adds a source; it does not relax the ones already there."""
    assert validate("I can do it for $99!", _ENGINE_QUOTE, material=[_MENU]) != []
    assert validate("That's $120.00, $9.60 tax, $129.60 total.", _ENGINE_QUOTE) == []


# --- C-1: hedged figures fail even when the number is allowed ----------------


@pytest.mark.parametrize(
    "draft",
    [
        "It's about $16.",
        "It's around $16.",
        "Roughly $16.",
        "Approximately $16.",
        "Somewhere around $16.",
        "It's ~$16.",
        "It's $16-ish.",
        "It's $16 or so.",
    ],
)
def test_hedged_figure_fails_even_when_the_amount_is_allowed(draft: str) -> None:
    violations = validate(draft, None, material=[_MENU])
    assert len(violations) == 1
    assert "hedged" in violations[0]


def test_hedged_engine_figure_also_fails() -> None:
    """The engine is exact - hedging its output is the model editorializing."""
    assert validate("That's about $129.60 all in.", _ENGINE_QUOTE) != []


def test_spelled_hedge_fails() -> None:
    assert validate("Roughly twelve hundred.", None, material=["The package is $1200."]) != []


def test_hedge_attaches_only_to_its_own_figure() -> None:
    draft = "The plate is $16 and delivery is about $35."
    violations = validate(draft, None, material=[_MENU])
    assert len(violations) == 1
    assert "$35" in violations[0]


def test_owner_profile_text_counts_as_material() -> None:
    profile = "Services offered: mobile screen repair, from $89 callout"
    assert validate("Callout starts from $89.", None, material=[profile]) == []


# --- 29 slice C: owner-authored pricing wording is material, not model money ---


def _owner_material_with_wording(wording: str) -> list[str]:
    return [
        format_offerings(
            [
                ActiveOffering(
                    id="item-1",
                    name="Catering box",
                    description="Feeds 15",
                    category=None,
                    price_cents=None,
                    pricing_wording=wording,
                )
            ]
        )
    ]


def test_a_reply_quoting_the_owners_wording_passes() -> None:
    material = _owner_material_with_wording("from $285 for 15 people")
    assert validate("The catering box is from $285 for 15 people.", None, material=material) == []


def test_an_invented_figure_against_the_owners_wording_fails() -> None:
    material = _owner_material_with_wording("from $285 for 15 people")
    violations = validate("The catering box is from $300 for 15 people.", None, material=material)
    assert len(violations) == 1
    assert "$300" in violations[0]


def test_wording_without_a_figure_is_not_treated_as_money() -> None:
    material = _owner_material_with_wording("market price")
    assert extract_monetary_figures("market price") == []
    assert validate("Pricing is market price.", None, material=material) == []


# --- API-layer half: no request schema accepts money -------------------------


def test_chat_request_schema_carries_no_money_fields() -> None:
    hints = get_type_hints(ChatRequest)
    forbidden = ("price", "cent", "amount", "total", "cost", "subtotal", "tax")
    for name in hints:
        assert not any(bad in name.lower() for bad in forbidden)


# --- graph-level: redraft loop and escalation ---------------------------------

pytestmark_db = pytest.mark.db


class GateTestFakeProvider(ToolAwareFakeProvider):
    def __init__(self, drafts: list[str]) -> None:
        super().__init__(
            tool_call_sequence=[
                ToolTurn(
                    tool_calls=[
                        ToolCall(
                            id="call_q",
                            name="get_quote_inputs",
                            args={"selections": [{"rule_code": "screen-repair-a", "quantity": 1}]},
                        ),
                    ]
                ),
                ToolTurn(text="ok", tool_calls=[]),
            ],
            extract_route="quoting",
        )
        self._drafts_iter = iter(drafts)
        self.stream_calls: list[str] = []

    async def chat_stream(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        self.stream_calls.append(messages[0]["content"])
        try:
            yield next(self._drafts_iter)
        except StopIteration:
            yield "Default response."


class NoopReranker(Reranker):
    async def rerank(
        self, *, query: str, candidates: list[RetrievedChunk], top_k: int
    ) -> list[RetrievedChunk]:
        return candidates[:top_k]


def _initial_state(message: str) -> AgentState:
    return {
        "conversation_id": "test",
        "tenant_id": "test",
        "messages": [{"role": "customer", "content": message}],
        "route": None,
        "route_confidence": None,
        "retrieved_chunks": [],
        "selections": [],
        "engine_quote": None,
        "draft_response": "",
        "inspection": None,
        "escalated": False,
    }


async def _seed_rule_tenant(conn: asyncpg.Connection[Any]) -> tuple[uuid.UUID, uuid.UUID]:
    tenant_id: uuid.UUID = await conn.fetchval(
        "insert into tenants (slug, name) values ($1, 'Gate Test Co') returning id",
        f"gate-{uuid.uuid4().hex[:8]}",
    )
    await conn.execute(
        "insert into tenant_config (tenant_id, config) values ($1, $2)",
        tenant_id,
        json.dumps({"tax": {"rate_bps": 800}}),
    )
    await conn.execute(
        "insert into pricing_rules (tenant_id, code, label, unit_amount_cents) "
        "values ($1, 'screen-repair-a', 'Screen repair (tier A)', 12000)",
        tenant_id,
    )
    conversation_id: uuid.UUID = await conn.fetchval(
        "insert into conversations (tenant_id) values ($1) returning id", tenant_id
    )
    return tenant_id, conversation_id


@pytest.fixture
async def _pool(migrated_db: str) -> AsyncIterator[None]:
    await db.create_pool(dsn=_app_dsn_for(migrated_db), min_size=1, max_size=4)
    yield
    await db.close_pool()


@pytest.mark.db
async def test_planted_violation_is_redrafted_away(
    _pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id, conversation_id = await _seed_rule_tenant(superuser_conn)
    provider = GateTestFakeProvider(
        drafts=["I can do it for $99!", "The quote card shows the full breakdown."]
    )
    graph = build_graph()
    context = GraphContext(
        tenant_id=tenant_id,
        provider=provider,
        embedder=ZeroEmbedder(),
        reranker=NoopReranker(),
    )
    initial_state = _initial_state("How much is a screen repair?")
    initial_state["conversation_id"] = str(conversation_id)
    initial_state["tenant_id"] = str(tenant_id)
    final_state = await graph.ainvoke(initial_state, context=context)

    assert final_state["draft_response"] == "The quote card shows the full breakdown."
    assert final_state["escalated"] is False
    assert "$99" in provider.stream_calls[1]
    count = await superuser_conn.fetchval(
        "select count(*) from quotes where tenant_id = $1", tenant_id
    )
    assert count == 1


@pytest.mark.db
async def test_second_violation_escalates_with_price_provenance_reason(
    _pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id, conversation_id = await _seed_rule_tenant(superuser_conn)
    provider = GateTestFakeProvider(drafts=["I can do it for $99!", "Fine, $89 then!"])
    graph = build_graph()
    context = GraphContext(
        tenant_id=tenant_id,
        provider=provider,
        embedder=ZeroEmbedder(),
        reranker=NoopReranker(),
    )
    initial_state = _initial_state("How much is a screen repair?")
    initial_state["conversation_id"] = str(conversation_id)
    initial_state["tenant_id"] = str(tenant_id)
    final_state = await graph.ainvoke(initial_state, context=context)

    assert final_state["escalated"] is True
    assert final_state["escalation_reason"] == "price_provenance"
    assert final_state["draft_response"] == gate_escalation_message(
        name_known=False, email_known=False
    )


@pytest.mark.db
async def test_clean_engine_derived_response_passes_untouched(
    _pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id, conversation_id = await _seed_rule_tenant(superuser_conn)
    provider = GateTestFakeProvider(drafts=["That's $120.00 plus $9.60 tax: $129.60 total."])
    graph = build_graph()
    context = GraphContext(
        tenant_id=tenant_id,
        provider=provider,
        embedder=ZeroEmbedder(),
        reranker=NoopReranker(),
    )
    initial_state = _initial_state("How much is a screen repair?")
    initial_state["conversation_id"] = str(conversation_id)
    initial_state["tenant_id"] = str(tenant_id)
    final_state = await graph.ainvoke(initial_state, context=context)

    assert final_state["escalated"] is False
    assert "129.60" in final_state["draft_response"]

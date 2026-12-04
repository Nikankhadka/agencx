"""T-044/P-3: tool-driven agent node - one call per turn in the common case.

One node that replaces the old supervisor + six-specialist topology. Runs a
tool-calling loop (max 8 iterations) - the LLM decides which tools to call,
each gets executed in Python, results feed back to the conversation. When the
model returns prose instead of tool calls, the loop ends and a route is
determined from the set of tools that were invoked.

P-3 puts the tenant's context package (system prompt + owner profile + confirmed catalog + corpus)
into that first call. When the corpus fits the budget (O-4's fast path) it is
already in the prompt, so ``search_knowledge`` is not offered at all - there is
nothing for it to fetch - and the model's prose answer *is* the draft: the turn
is one LLM call, and the draft node is skipped entirely. Everything after the
draft is unchanged: the price gate and inspection still run, in the same order,
with the same authority, and nothing reaches the customer until inspection
passes.

Above the budget the package carries no corpus, ``search_knowledge`` is offered,
and the turn keeps its previous shape (agent call -> tool -> draft call).

The draft is not streamed token by token here, and that costs the customer
nothing: the inspection buffer (T-021/US-060) holds every token until the whole
draft has been judged, so streaming out of this node would only stream into a
buffer. The prose is emitted as one ``token`` event when the call returns.
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any
from uuid import UUID

from langgraph.config import get_stream_writer
from langgraph.runtime import get_runtime
from pydantic import BaseModel, Field

from app.agents.contract import contract_prelude
from app.agents.draft_node import citation_source
from app.agents.drafting import MONEY_GUIDANCE
from app.agents.escalation import normalize_email, record_escalation
from app.agents.intent import ESCALATION_REASONS, as_intent, intent_for_route, intent_for_tools
from app.agents.spotlight import Spotlight, fixed_spotlight
from app.agents.state import AgentState, GraphContext
from app.agents.tools import lookup_order_or_ticket
from app.features.orders import tools as order_tools
from app.llm.provider import ChatMessage, ToolSpec
from app.retrieval.service import retrieve
from app.services.context_package import ContextPackage, get_package
from app.services.retrieval import get_business_context
from app.shared import db
from app.shared.limits import with_timeout
from app.shared.text import plain_dashes

logger = logging.getLogger("app.agents.agent_node")

_CITATION_RE = re.compile(r"\[(\d+)\]")

_MAX_ITERATIONS = 8
_REFUSAL_SCORE_THRESHOLD = 0.05

# How much of the conversation goes back into the prompt. Enough for a customer
# to say "and how much is that one?" and be understood, short enough that a long
# thread never crowds out the business material it has to share the budget with.
_HISTORY_MESSAGES = 10

# The per-tool bullet list this used to carry duplicated the ToolSpec
# descriptions the model already receives, and went stale the moment _tools_for
# stopped offering a tool. What is left is the part the specs cannot say: when
# to reach for a tool at all, and when to hand off.
#
# It no longer says "if you are unsure, escalate". That line turned every
# question the material answered indirectly into a handoff - including the most
# ordinary question a customer asks, "what do you offer?" - because guessing at
# a tool felt riskier to the model than escalating. Not knowing is a reason to
# say so and offer a handoff, not a reason to end the turn.
_TOOL_GUIDANCE = (
    "Answer from the business facts and material in this prompt first. Reach for "
    "a tool only when the answer genuinely is not here - a specific order to look "
    "up, a quote to compute.\n"
    "When the customer asks for the full menu, the complete list of what the "
    "business offers, or its prices in general, call show_catalog - it renders "
    "the list as a card, which reads far more clearly than writing it out. When "
    "they ask about one specific item or service instead, answer that from the "
    "material in this prompt rather than calling a tool. Either way, do not "
    "hand off just because the question was about offerings or prices.\n"
    "For a full-list request, call show_catalog and do not repeat the catalog in "
    "prose; when the card is bounded, point the customer to the business page to "
    "see everything.\n"
    "If the material does not cover what they asked, say so plainly and offer to "
    "have someone from the business follow up. Greetings, thanks, and questions "
    "about what you can do need no tool at all.\n"
    "If the customer asks to speak to a person, call create_escalation straight "
    "away - do not try to talk them out of it. Tell them someone from the "
    "business has been notified, and carry on helping with anything else they "
    "ask in the meantime.\n"
    "When the customer gives their name or email, store it with "
    "set_customer_contact rather than only repeating it back. If you have passed "
    "their request to the business and they give only a name while asking about an "
    "order, a quote, or a booking, ask once for their email so the business can "
    "follow up - a name alone is fine for anything else. Never ask for a phone "
    "number or any other personal detail."
)

# 32 slice F: the ordering rules a prompt can state but a schema cannot enforce.
# The total and the time always come from a service; the model's job is to
# quote them, and the slot token is the only way a chosen time reaches a write.
_ORDERING_GUIDANCE = (
    "This business takes orders and quote requests through you. When the "
    "customer asks what is available, when it is available, or what a slot "
    "looks like, call "
    "check_availability - it returns server-computed times and an opaque "
    "slot_token for each slot. Never invent, round, or estimate a time, and "
    "never pass a raw timestamp anywhere: pass only the slot_token that tool "
    "returned.\n"
    "Quote the total and the time a tool returned verbatim; never estimate, "
    "recalculate, or add one yourself.\n"
    "Before creating an order or a quote request, ask for the customer's name "
    "and one contact detail (email), then store them with set_customer_contact.\n"
    'Before confirming an order, ask "Shall I confirm?" and set '
    "customer_confirmed=true only when the customer's own last message says yes.\n"
    "Use get_order_status for an order the customer already placed, "
    "create_payment_link when a confirmed order still has money due, and "
    "cancel_order or reschedule_order only when the customer asks."
)

# The catalog is not in the prompt for a tenant with a large one. The model has
# to be told where it is, or it answers "I don't have that" about items the
# business sells. Whole-menu requests still go through show_catalog.
_LARGE_CATALOG_GUIDANCE = (
    "This business has a large menu and a library of notes that are NOT in this "
    "prompt - only the hours and contact facts above are. Unless the message is only "
    "a greeting or thanks, you must call a tool before you answer; you do not know "
    "the answer until you have. For a specific item, its price, ingredients, dietary "
    "labels or allergens, call recommend_items with the item name or what the "
    "customer wants. For anything else - ordering, delivery, policies, ratings, "
    "popularity, allergen and dietary lists - call search_knowledge. When a question "
    "needs both, call both in the same step. Answer only from what the tools return. "
    "For the whole menu, call show_catalog. Never say the business does or does not "
    "offer something, or that you lack information, until you have searched."
)

# RF-10/D39: the opening phase (before the first escalation or handoff) is where
# the assistant asks for a preferred first name. The ask is a display name for
# the conversation, not a contact detail, so it belongs here, before any
# handoff, and it stops after _OPENING_NAME_ASK_CAP turns whether or not the
# customer answered. The counter is persisted on the conversation, so a refresh
# cannot hand the customer a third ask.
_OPENING_NAME_ASK_CAP = 2

_OPENING_NAME_GUIDANCE = (
    "Early in the conversation, ask what you should call them - a first name or "
    "nickname to use for this chat. It is a display name, not a contact detail: "
    "accept whatever they give without checking it, and never ask for a surname, "
    "phone number, email address, address, or any other contact detail. Ask for "
    "it in your reply, then carry on helping them, and store the name with "
    "set_customer_contact when they give it."
)

_OPENING_NAME_SUPPRESS = (
    "You have already asked for a preferred name and they have not given one. Do "
    "not ask again; just help with what they need."
)

# The customer bubble renders plain text with citation chips - it does not parse
# markdown, so asterisks and hyphens arrive on screen as asterisks and hyphens.
# frontend.md section 9 makes that a rule rather than a rendering accident: chat
# output is prose, and anything structured belongs in a UI component.
_STYLE_GUIDANCE = (
    "Write the way a person types in a chat: plain sentences, no markdown, no "
    "bullet points, no headings, no bold or italic markers, no tables, no code "
    "blocks. When you have several things to say, say them in sentences. Keep "
    "answers short - a few sentences unless the customer asked for detail.\n"
    "Never mention where an answer came from. Do not say 'the materials "
    "provided', 'the documents', 'our records', 'the data I have', or anything "
    "like it - answer as the business itself, not as a system citing its "
    "sources."
)

_FAST_PATH_GUIDANCE = (
    "The business's own material is included below in full - it is everything "
    "the business has published to you except the confirmed offering catalog, "
    "which is provided separately above. Do not look for a search tool. Answer "
    "from that material and from the business facts above it, citing each factual "
    "claim with its bracket number, e.g. [1]. If the answer is not there, say so "
    "plainly and offer to have someone from the business follow up - never "
    "invent an answer, a policy, or a price.\n"
    "You are this business's assistant, not a general assistant: answer only "
    "questions about the business, its products, services, policies, and orders. "
    "For anything else - general knowledge, trivia, other companies, advice "
    "unrelated to this business - do not answer it even if you know it. Say that "
    "you can only help with this business and offer to help with something you "
    "can. Greetings, thanks, and questions about what you can do are fine to "
    "answer directly."
)


def _tool_result(spotlight: Spotlight, payload: dict[str, Any]) -> str:
    """Serialize a tool result for the model, spotlight-wrapped (T-027).

    Everything a tool returns is ultimately tenant-authored - catalog names and
    descriptions, pricing-rule labels, order statuses, even an exception string
    that may quote a row. The agent loop feeds these straight back as ``tool``
    messages and then decides which tool to call next, so undelimited tool
    output is an instruction channel. Wrapping the whole payload rather than
    hand-picking fields means a later change to what a tool returns cannot
    silently open that channel again.
    """
    return spotlight.wrap(json.dumps(payload))


def _lookup_payload(result: Any) -> dict[str, Any]:
    """One JSON-safe shape for the model, the tool-call log, and inspection.

    The legacy ``kind``/``status``/``details`` keys stay; the canonical
    ``state``, time, payment state, and lines ride beside them.
    """
    return {
        "ref_code": result.ref_code,
        "found": result.found,
        "status": result.status,
        "kind": result.kind,
        "state": result.state,
        "customer_ref": result.customer_ref,
        "starts_at": result.starts_at.isoformat() if result.starts_at else None,
        "payment_state": result.payment_state,
        "lines": result.lines or [],
        "details": result.details,
        "updated_at": result.updated_at.isoformat() if result.updated_at else None,
    }


def _clean_contact(value: str | None, *, limit: int) -> str:
    """One line, no stray whitespace, capped. The value is replayed in prompts."""
    if not value:
        return ""
    return " ".join(value.split())[:limit]


_NAME_WORD = r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*"
_NAME_LEAD_RE = re.compile(
    r"^(?:my name is|my name's|i am|i'm|im|it's|its|this is|call me)\s+", re.IGNORECASE
)
_NAME_REPLY_RE = re.compile(rf"^{_NAME_WORD}(?: {_NAME_WORD}){{0,2}}$")
# Words a customer says that are answers or requests, not names.
_NOT_A_NAME = frozenset(
    "yes no nope nah yeah ok okay sure skip none nothing hi hello hey thanks thank please "
    "help menu hours price prices order orders what who how why when where".split()
)


def _name_from_reply(text: str) -> str:
    """The display name in a customer's reply to the opening name ask, or "".

    ponytail: a shape heuristic, not understanding. With a lead-in ("I'm Sam",
    "call me Sam") one to three letters-only words are taken; bare, only a single
    word is, so "opening hours" is never stored as a name. A single-word request
    outside the stoplist ("brownies") would still be taken - the ceiling. Upgrade
    path is a small extract() call. The model may still store a fuller name via
    set_customer_contact, which replaces this one.
    """
    reply = " ".join(text.split()).strip(" .!")
    lead = _NAME_LEAD_RE.match(reply)
    candidate = reply[lead.end() :] if lead else reply
    if not _NAME_REPLY_RE.match(candidate):
        return ""
    words = candidate.split()
    if not lead and len(words) != 1:
        return ""
    if words[0].lower() in _NOT_A_NAME:
        return ""
    return candidate[:80]


class _SearchKnowledgeArgs(BaseModel):
    query: str = Field(description="What to search the knowledge base for")


class _RecommendItemsArgs(BaseModel):
    preferences: str = Field(description="What the customer is looking for - needs, constraints")


# F-1: the selection schema moved here from the deleted quoting specialist.
# Public so the deterministic-pricing guard test can pin the no-money-fields
# invariant on the live schema instead of a copy.
class SelectionChoice(BaseModel):
    rule_code: str | None = None
    catalog_item_id: str | None = None
    quantity: int = Field(ge=1, le=999)


class GetQuoteInputsArgs(BaseModel):
    selections: list[SelectionChoice] = Field(description="Items/services to quote")


class CalculateQuoteArgs(BaseModel):
    selections: list[SelectionChoice] = Field(
        description="Fixed-price catalog item ids and quantities for the complete basket"
    )


class ShowCatalogArgs(BaseModel):
    pass


class _LookupOrderArgs(BaseModel):
    ref_code: str = Field(description="The order/repair/ticket reference code")
    customer_ref: str | None = Field(default=None, description="Customer reference if known")


class _CreateEscalationArgs(BaseModel):
    reason: str = Field(
        description=(
            "Why this needs human attention. Suggested values: "
            + ", ".join(ESCALATION_REASONS)
            + ". Free text is fine."
        )
    )
    # C-6: what the owner reads in their Chats list instead of a reason code.
    # Captured in the tool call the model is already making - no extra call,
    # no second prompt pass. Optional so an older/edge model that omits it
    # still escalates; the row falls back to ``reason``.
    summary: str = Field(
        default="",
        description=(
            "One plain line of what the customer wants, for the business owner "
            "to read - e.g. 'Catering for 20 on Friday, wants a price'"
        ),
    )
    intent: str | None = Field(
        default=None,
        description=(
            "The customer's goal behind this handoff: 'information', 'offer', or "
            "'support'. Omit if unsure - the handoff still happens either way."
        ),
    )


class _SetCustomerContactArgs(BaseModel):
    name: str | None = Field(
        default=None,
        description=(
            "The customer's preferred first name, exactly as they gave it. Only "
            "store what they actually told you - never guess a name."
        ),
    )
    email: str | None = Field(
        default=None,
        description=(
            "The customer's email address, exactly as they gave it. Only store "
            "what they actually told you."
        ),
    )


async def _search_knowledge_impl(
    conn: Any,
    tenant_id: UUID,
    query: str,
    embedder: Any,
    reranker: Any,
) -> list[dict[str, Any]]:
    """Turn-time retrieval, through O-4's seam.

    Only reached on the hybrid path (a fast-path package already carries the
    corpus, so this tool is not offered), but it calls the seam rather than
    ``retrieve`` directly so there is exactly one way grounding material is
    fetched. The relevance threshold applies to scored results only - nothing
    unscored ever comes back here.
    """
    context = await get_business_context(
        conn,
        tenant_id=tenant_id,
        query=query,
        embedder=embedder,
        reranker=reranker,
        top_k=5,
    )
    relevant = [
        chunk
        for chunk in context.chunks
        if context.fast_path or chunk.score > _REFUSAL_SCORE_THRESHOLD
    ]
    return [
        {"id": str(chunk.id), "content": chunk.content, "metadata": chunk.metadata}
        for chunk in relevant
    ]


async def _recommend_items_impl(
    conn: Any,
    tenant_id: UUID,
    preferences: str,
    embedder: Any,
    reranker: Any,
) -> list[dict[str, Any]]:
    results = await retrieve(
        conn,
        tenant_id=tenant_id,
        query=preferences,
        embedder=embedder,
        reranker=reranker,
        top_k=5,
        metadata_kind="catalog_item",
    )
    item_ids = [
        UUID(chunk.metadata["catalog_item_id"])
        for chunk in results
        if chunk.metadata.get("catalog_item_id")
    ]
    rows = (
        await conn.fetch(
            "select id, name, description, price_cents, pricing_wording from offerings "
            "where tenant_id = $1 and id = any($2::uuid[]) and active",
            tenant_id,
            item_ids,
        )
        if item_ids
        else []
    )
    return [
        {
            "catalog_item_id": str(row["id"]),
            "name": row["name"],
            "description": row["description"],
            "price_cents": row["price_cents"],
            "pricing_wording": row["pricing_wording"],
        }
        for row in rows
    ]


async def _get_quote_inputs_impl(
    conn: Any,
    tenant_id: UUID,
    selections: list[dict[str, Any]],
) -> dict[str, Any]:
    from app.pricing.engine import Selection, SelectionError, compute_quote

    engine_selections = []
    for sel in selections:
        if sel.get("rule_code"):
            engine_selections.append(Selection("rule", sel["rule_code"], sel["quantity"]))
        elif sel.get("catalog_item_id"):
            engine_selections.append(Selection("item", sel["catalog_item_id"], sel["quantity"]))
        else:
            raise SelectionError("a selection must name a rule_code or a catalog_item_id")
    quote = await compute_quote(conn, tenant_id, engine_selections)
    return {
        "line_items": [item.to_dict() for item in quote.line_items],
        "subtotal_cents": quote.subtotal_cents,
        "tax_cents": quote.tax_cents,
        "total_cents": quote.total_cents,
    }


async def _set_customer_contact_impl(
    conn: Any,
    tenant_id: UUID,
    conversation_id: UUID,
    name: str | None,
    email: str | None,
) -> dict[str, Any]:
    # One call can set either or both. coalesce keeps whichever half is absent,
    # so a later correction replaces the old value instead of erasing the other.
    # An out-of-vocab value can never block anything here: an unusable email
    # raises a tool error the model can re-ask about, and a name-only call is
    # always valid.
    clean_name = _clean_contact(name, limit=80) if name else ""
    clean_email = normalize_email(email) if email else None
    if email and clean_email is None:
        raise ValueError("that email does not look valid - ask the customer to repeat it")
    if not clean_name and not clean_email:
        raise ValueError("provide the customer's name or email")
    await conn.execute(
        "update conversations set customer_ref = coalesce($3, customer_ref), "
        "customer_email = coalesce($4, customer_email) "
        "where id = $1 and tenant_id = $2",
        conversation_id,
        tenant_id,
        clean_name or None,
        clean_email,
    )
    return {"name": clean_name or None, "email": clean_email}


def _determine_route(called_tools: set[str], *, has_corpus: bool = False) -> str:
    if not called_tools:
        # With the corpus already in the prompt (fast path), an answer with no
        # tool call is a grounded answer, not small talk - inspection must judge
        # it against that material, which the "knowledge" route is what selects.
        return "knowledge" if has_corpus else "conversation"
    if "create_escalation" in called_tools:
        return "escalation"
    if "get_quote_inputs" in called_tools:
        return "quoting"
    if "recommend_items" in called_tools:
        return "recommendation"
    if "lookup_order_or_ticket" in called_tools:
        return "order_status"
    if "search_knowledge" in called_tools:
        return "knowledge"
    return "conversation"


# messages rows carry the transcript's own roles; the wire takes user/assistant.
# A human agent replying for the business is the assistant side of the
# conversation as far as the model is concerned.
_WIRE_ROLES = {"customer": "user", "assistant": "assistant", "human_agent": "assistant"}


def _system_prompt(
    package: ContextPackage,
    spotlight: Spotlight,
    *,
    ordering: dict[str, Any] | None = None,
) -> str:
    """The turn's system prompt. The spotlight token is fixed (slice 5), so the
    same package renders the same bytes - the stable prefix a provider prompt
    cache can hit.

    W-9: it opens with the code-owned contract and the tenant's voice, and
    everything after that is business data - which is exactly what the
    contract's own BUSINESS KNOWLEDGE section tells the model to expect.
    """
    parts = [contract_prelude(package.business_name, package.voice)]
    profile = package.profile_text()
    if profile:
        parts.append(f"Business facts the owner gave you:\n{profile}")
    offerings = package.offerings_text()
    if offerings:
        parts.append(
            "The active offering catalog below is authoritative for what the business "
            "currently offers, including names, availability, and prices. Use reviewed "
            "knowledge for additional descriptions and supporting details. When both "
            "are relevant, answer from the catalog and the business material together "
            "in one reply, naming the offerings relevant to a question about a "
            "specific item rather than enumerating the complete catalog. The "
            "`[catalog_id=...]` prefix on each line is for internal tool calls only - "
            "never show an id to the customer or mention that ids exist.\n"
            + spotlight.wrap(offerings)
        )
    elif package.offerings:
        # Too large to paste (catalog_inline_max_tokens): say so, or the model
        # reads the missing list as "the business offers nothing".
        parts.append(_LARGE_CATALOG_GUIDANCE)
    parts.append(_TOOL_GUIDANCE)
    if ordering is not None:
        parts.append(_ORDERING_GUIDANCE)
    parts.append(_STYLE_GUIDANCE)
    # Unconditional: a figure can appear in any answer, on any path, whether or
    # not the corpus made it into this turn's prompt.
    parts.append(MONEY_GUIDANCE)
    if package.fast_path and package.chunks:
        parts.append(_FAST_PATH_GUIDANCE)
        parts.append(
            "Business material:\n"
            + "\n\n".join(
                f"[{i + 1}] {spotlight.wrap(chunk.content)}"
                for i, chunk in enumerate(package.chunks)
            )
        )
    elif package.fast_path:
        # Fast path with nothing in it: the tenant has published no material at
        # all. Say so rather than letting the model fill the gap.
        parts.append(
            "The business has not published any material to you yet. Answer only "
            "from the business facts above; for anything else, say you do not "
            "have that information and offer to have someone from the business "
            "follow up."
        )
    parts.append(spotlight.instruction())
    return "\n\n".join(parts)


def _structured_followup_context(messages: list[dict[str, Any]]) -> str:
    """Expose the latest server-produced basket to the next selection call."""
    for message in reversed(messages):
        response = message.get("response")
        if not isinstance(response, dict) or response.get("type") != "price_summary":
            continue
        summary = response.get("summary")
        if not isinstance(summary, dict):
            continue
        basket = [
            {"catalog_item_id": item.get("item_id"), "quantity": item.get("quantity")}
            for item in summary.get("line_items", [])
            if isinstance(item, dict) and item.get("item_id")
        ]
        if basket:
            return (
                "Latest server-produced basket for follow-up changes. It is internal "
                "selection context; do not show ids to the customer:\n" + json.dumps(basket)
            )
    return ""


def _tools_for(
    package: ContextPackage,
    *,
    ordering: dict[str, Any] | None = None,
    identity: bool = False,
    open_order: bool = False,
) -> list[ToolSpec]:
    """The tool set for this turn.

    The two retrieval tools are offered only when the package did not already
    bring the corpus: on the fast path there is nothing left for them to find,
    and offering them would buy a round trip for material already in the prompt.

    ``recommend_items`` joins ``search_knowledge`` under that rule. It searches
    only catalog projections; on the fast path the authoritative active offering
    rows are already in the prompt for enumeration and pricing, so offering it
    there would add an embedding round trip for a question the package can
    already answer. A catalog too large to paste forces the hybrid path, where
    this tool is how its items are reached.

    The nine order tools are gated by the conversation, not by the model: with
    no selling mode there are none, reads arrive before identity, draft writes
    after name plus one contact, and the order actions only while this
    conversation has an open order. The handlers re-check their own state, so
    this is the prompt surface, not the security boundary.
    """
    tools = [
        ToolSpec(
            name="get_quote_inputs",
            description=(
                "Build an explicit formal quote requested by the customer. Use only "
                "for a quote, not for a basket total or quantity calculation."
            ),
            args_schema=GetQuoteInputsArgs,
        ),
        ToolSpec(
            name="calculate_quote",
            description=(
                "Calculate a complete basket or quantity total from fixed-price "
                "catalog item ids. Select every item and its quantity; do not use "
                "for formal quotes, rules, discounts, or custom work."
            ),
            args_schema=CalculateQuoteArgs,
        ),
        ToolSpec(
            name="show_catalog",
            description=(
                "Show the complete current active catalog when the customer asks "
                "for the full menu or list"
            ),
            args_schema=ShowCatalogArgs,
        ),
        ToolSpec(
            name="lookup_order_or_ticket",
            description="Look up the status of an existing order, repair, or ticket by code",
            args_schema=_LookupOrderArgs,
        ),
        ToolSpec(
            name="create_escalation",
            description="Hand off to someone at the business when you cannot help confidently",
            args_schema=_CreateEscalationArgs,
        ),
        ToolSpec(
            name="set_customer_contact",
            description=(
                "Remember the customer's preferred first name and email when they "
                "give them, so the business can follow up. Call only with what the "
                "customer actually said; never ask for a phone number or any other "
                "personal detail."
            ),
            args_schema=_SetCustomerContactArgs,
        ),
    ]
    if ordering is not None:
        tools.extend(
            [
                ToolSpec(
                    name="check_availability",
                    description=(
                        "Check whether an offering is available and when. Returns "
                        "server-computed times and an opaque slot_token for each slot. "
                        "Never pass a time back; pass only the token."
                    ),
                    args_schema=order_tools.CheckAvailabilityArgs,
                ),
                ToolSpec(
                    name="get_order_status",
                    description=(
                        "Look up an order by its reference for this customer. Requires "
                        "the reference plus the matching contact."
                    ),
                    args_schema=order_tools.GetOrderStatusArgs,
                ),
            ]
        )
        if identity:
            tools.extend(
                [
                    ToolSpec(
                        name="start_order",
                        description=(
                            "Create an order for the chosen offerings and quantities for "
                            "this customer. Pass a slot_token only when booking a slot "
                            "returned by check_availability. Never pass a price or a time."
                        ),
                        args_schema=order_tools.StartOrderArgs,
                    ),
                    ToolSpec(
                        name="create_lead",
                        description=(
                            "Record a quote request as a lead for the owner. Use only "
                            "when the business quotes work rather than selling instantly."
                        ),
                        args_schema=order_tools.CreateLeadArgs,
                    ),
                ]
            )
        if open_order:
            tools.extend(
                [
                    ToolSpec(
                        name="update_order",
                        description=(
                            "Change the lines on this conversation's draft order. Returns "
                            "the repriced total from the server."
                        ),
                        args_schema=order_tools.UpdateOrderArgs,
                    ),
                    ToolSpec(
                        name="confirm_order",
                        description=(
                            "Confirm this conversation's order after the customer "
                            "explicitly said yes. Set customer_confirmed=true only on "
                            "their own yes."
                        ),
                        args_schema=order_tools.ConfirmOrderArgs,
                    ),
                    ToolSpec(
                        name="create_payment_link",
                        description=(
                            "Return the hosted pay link and the amount due from the "
                            "ledger for a confirmed order."
                        ),
                        args_schema=order_tools.CreatePaymentLinkArgs,
                    ),
                    ToolSpec(
                        name="cancel_order",
                        description=(
                            "Cancel this customer's order when they ask and the policy "
                            "window allows it."
                        ),
                        args_schema=order_tools.CancelOrderArgs,
                    ),
                    ToolSpec(
                        name="reschedule_order",
                        description=(
                            "Move a draft or confirmed order to a new slot using the "
                            "slot_token returned by check_availability."
                        ),
                        args_schema=order_tools.RescheduleOrderArgs,
                    ),
                ]
            )
    if package.fast_path:
        return tools
    return [
        ToolSpec(
            name="search_knowledge",
            description="Search the business knowledge base for policies or FAQs",
            args_schema=_SearchKnowledgeArgs,
        ),
        ToolSpec(
            name="recommend_items",
            description="Recommend products/services based on customer preferences",
            args_schema=_RecommendItemsArgs,
        ),
        *tools,
    ]


def _chunk_field(chunk: Any, field: str) -> Any:
    """One field from a retrieved chunk, whether it is a ``RetrievedChunk`` (the
    fast-path package) or the dict a tool result carries."""
    return chunk[field] if isinstance(chunk, dict) else getattr(chunk, field)


def _cited_chunks(answer: str, chunks: list[Any]) -> list[dict[str, Any]]:
    """The chunks the answer actually cited, in citation order.

    A fast-path package can hold the whole corpus; the customer's citation chips
    should name what the answer used, not everything the model could have read.
    Accepts both the package's ``RetrievedChunk`` objects and the dicts a tool
    result carries (slice 3 cites the tool's chunks).
    """
    seen: list[int] = []
    for match in _CITATION_RE.finditer(answer):
        index = int(match.group(1))
        if 1 <= index <= len(chunks) and index not in seen:
            seen.append(index)
    return [
        {
            "id": str(_chunk_field(chunks[index - 1], "id")),
            "content": _chunk_field(chunks[index - 1], "content"),
            "metadata": _chunk_field(chunks[index - 1], "metadata"),
        }
        for index in seen
    ]


# Tools whose output the quoting rules own: after any of these the draft node is
# the only writer, so a figure can never reach the customer from model prose (C-2).
_MONEY_TOOLS = frozenset({"get_quote_inputs", "calculate_quote"})


def _order_amounts(order_result: dict[str, Any]) -> set[int]:
    """Server amounts in an order tool result that the model may quote verbatim.

    A payment link and an order status return ledger figures the model is told
    to relay; without them the price gate would redraft an honest answer.
    """
    amounts: set[int] = set()
    for key in ("total_cents", "amount_cents"):
        value = order_result.get(key)
        if isinstance(value, int):
            amounts.add(value)
    ledger = order_result.get("ledger") or {}
    for key in ("paid_cents", "due_cents"):
        value = ledger.get(key)
        if isinstance(value, int):
            amounts.add(value)
    for line in order_result.get("lines") or []:
        for key in ("unit_price_cents", "line_total_cents"):
            value = line.get(key)
            if isinstance(value, int):
                amounts.add(value)
    return amounts


def _grounded_terminal_prose(
    *,
    route: str,
    called_tools: set[str],
    retrieved_chunks: list[dict[str, Any]],
    selections: list[dict[str, Any]],
    order_grounded: bool = False,
) -> bool:
    """Whether the agent's own terminal prose can BE the draft (slice 3).

    True when the loop's last round produced prose, a routing tool put material
    into that prompt - ``search_knowledge`` now returns the chunks, and
    ``recommend_items`` its items - and no money tool was called. Prose after a
    money tool would bypass the quoting rules, and every other route (conversation,
    order_status, a refusal) is left to the draft node as before.

    32 slice F: an order tool's result IS the material the terminal prose
    quotes, so that turn takes this branch too. The price gate still judges the
    figures against the order's engine-computed totals (``order_quote``), so a
    model-authored amount still cannot pass.
    """
    if called_tools & _MONEY_TOOLS:
        return False
    if order_grounded:
        return True
    if route == "knowledge":
        return bool(retrieved_chunks)
    if route == "recommendation":
        return bool(selections)
    return False


async def run(state: AgentState) -> dict[str, Any]:
    runtime = get_runtime(GraphContext)
    ctx = runtime.context
    writer = get_stream_writer()

    # One spotlight per turn: every tool result below is wrapped with it, and
    # the instruction that explains the delimiters ships in the same prompt.
    spotlight = fixed_spotlight()

    called_tools: set[str] = set()
    retrieved_chunks: list[dict[str, Any]] = []
    selections: list[dict[str, Any]] = []
    engine_quote: dict[str, Any] | None = None
    order_amounts: set[int] = set()
    order_grounded = False
    lookup_result: dict[str, Any] | None = None
    answer_text = ""
    structured_response: dict[str, Any] | None = None
    deterministic_text: str | None = None
    escalation_intent: str | None = None
    escalation_created = False

    async with db.tenant_context(ctx.tenant_id, "customer") as conn:
        # P-3: assembled at chat open and cached by (tenant, knowledge_version),
        # so this is normally a version check, not an assembly.
        package = await get_package(conn, ctx.tenant_id)
        contact = await conn.fetchrow(
            "select c.customer_ref, c.customer_email, c.opening_name_asks, "
            "exists(select 1 from escalations e where e.tenant_id = c.tenant_id "
            "and e.conversation_id = c.id) as handed_off "
            "from conversations c where c.id = $1 and c.tenant_id = $2",
            UUID(state["conversation_id"]),
            ctx.tenant_id,
        )
        customer_name = _clean_contact(contact["customer_ref"] if contact else None, limit=80)
        customer_email = _clean_contact(contact["customer_email"] if contact else None, limit=254)
        # D39: the opening phase is the window before the first escalation or
        # handoff. The chat API short-circuits human/escalated statuses before
        # the graph runs, so the existence of an escalation row is the whole
        # boundary here.
        opening_phase = contact is not None and not bool(contact["handed_off"])
        name_known = bool(customer_name)
        email_known = bool(customer_email)
        # 32 slice F: the ordering config and the open order decide which of the
        # nine order tools exist this turn. None of this is model input.
        ordering = await order_tools.load_ordering(conn, ctx.tenant_id)
        open_order = None
        tenant_slug = ""
        if ordering is not None:
            open_order = await order_tools.find_open_order(
                conn, ctx.tenant_id, UUID(state["conversation_id"])
            )
            tenant_slug = (
                await conn.fetchval("select slug from tenants where id = $1", ctx.tenant_id) or ""
            )
        customer_turns = sum(1 for m in state["messages"] if m["role"] == "customer")
        # The system injected the name ask, so the system owns capturing the reply:
        # relying on the model to call set_customer_contact left the name unstored
        # and the handoff asked for it a second time.
        asked_before = contact is not None and contact["opening_name_asks"] > 0
        if opening_phase and asked_before and not name_known:
            last = state["messages"][-1]
            replied = _name_from_reply(last["content"]) if last["role"] == "customer" else ""
            if replied:
                await _set_customer_contact_impl(
                    conn, ctx.tenant_id, UUID(state["conversation_id"]), replied, None
                )
                customer_name, name_known = replied, True
        if name_known:
            # RF-10: re-announce a stored name at turn start so the chip can
            # render on a turn where nothing else changed. Name only, never email.
            writer({"type": "contact", "name": customer_name})
        # W-5/W-9: state-borne for the same reason as offerings_text below - the
        # draft node re-enters on a redraft with no package of its own, and
        # re-reading the tenant there is the per-turn query this ticket removes.
        contract = contract_prelude(package.business_name, package.voice)
        tools = _tools_for(
            package,
            ordering=ordering,
            identity=name_known and email_known,
            open_order=open_order is not None,
        )
        order_context = (
            order_tools.ToolContext(
                tenant_id=ctx.tenant_id,
                conversation_id=UUID(state["conversation_id"]),
                customer_name=customer_name or None,
                customer_email=customer_email or None,
                slug=tenant_slug,
                ordering=ordering,
            )
            if ordering is not None
            else None
        )
        last_customer_message = next(
            (
                message["content"]
                for message in reversed(state["messages"])
                if message["role"] == "customer"
            ),
            "",
        )
        system_prompt = _system_prompt(package, spotlight, ordering=ordering)
        followup_context = _structured_followup_context(state["messages"])
        if followup_context:
            system_prompt += "\n\n" + followup_context
        if name_known or email_known:
            known: list[str] = []
            if name_known:
                known.append(f"The customer's name is {spotlight.wrap(customer_name)}.")
            if email_known:
                known.append(f"The customer's email is {spotlight.wrap(customer_email)}.")
            if name_known and email_known:
                never_ask = "their name and email"
            elif name_known:
                never_ask = "their name"
            else:
                never_ask = "their email"
            system_prompt += (
                "\n\n"
                + " ".join(known)
                + f" Use them naturally when they fit; never ask for {never_ask} again."
            )
        # RF-10/D39: one deterministic ask per turn, at most _OPENING_NAME_ASK_CAP
        # turns, persisted on the row. The decide-and-increment is a single
        # conditional UPDATE rather than a read-then-write: the row is the shared
        # resource, so two concurrent turns on the same conversation cannot both
        # pass the cap check and each inject an ask. The UPDATE's own WHERE also
        # re-checks "no stored name / no handoff", so a name or escalation that
        # lands between the earlier read and this write still wins the race. A
        # returned row means this turn owns the ask; no row means the cap (or a
        # name/handoff) got there first, so the prompt goes quiet.
        # A greeting is not the moment to ask: the first customer turn is answered,
        # and the ask starts on the second.
        if not name_known and opening_phase and customer_turns > 1:
            new_ask_count = await conn.fetchval(
                "update conversations c set opening_name_asks = opening_name_asks + 1 "
                "where c.id = $1 and c.tenant_id = $2 "
                "and c.opening_name_asks < $3 "
                "and coalesce(trim(c.customer_ref), '') = '' "
                "and not exists (select 1 from escalations e "
                "where e.tenant_id = c.tenant_id and e.conversation_id = c.id) "
                "returning c.opening_name_asks",
                UUID(state["conversation_id"]),
                ctx.tenant_id,
                _OPENING_NAME_ASK_CAP,
            )
            if new_ask_count is not None:
                system_prompt += "\n\n" + _OPENING_NAME_GUIDANCE
            else:
                # At the cap or beaten by a name/handoff: a one-line suppression
                # so the prompt goes quiet instead of leaving the model to guess.
                system_prompt += "\n\n" + _OPENING_NAME_SUPPRESS
        messages: list[ChatMessage] = [ChatMessage(role="system", content=system_prompt)]
        tail = state["messages"][-_HISTORY_MESSAGES:]
        for m in tail:
            messages.append(
                ChatMessage(role=_WIRE_ROLES.get(m["role"], "user"), content=m["content"])
            )

        for iteration in range(_MAX_ITERATIONS):
            with ctx.turn.span("agent_tool_call") as span:
                model_started = time.perf_counter()
                turn = await ctx.provider.chat_with_tools(
                    messages=messages,
                    tools=tools,
                    tool_choice="auto",
                )
                model_ms = round((time.perf_counter() - model_started) * 1000, 1)
                span.set(tool_calls=len(turn.tool_calls))
            logger.info(
                "agent model call",
                extra={
                    "iteration": iteration,
                    "duration_ms": model_ms,
                    "tool_calls": len(turn.tool_calls),
                },
            )

            if not turn.tool_calls:
                # conventions.md 1 bans the em dash, and a prompt rule alone does
                # not hold it (Appendix D item 3). Normalized here, where the
                # one-call answer is complete, and in drafting.stream_draft for
                # every other prose route.
                answer_text = plain_dashes((turn.text or "").strip())
                break

            if turn.history_message is None:
                logger.error("provider returned tool calls without history message")
                answer_text = (
                    "I can help with this business's published information, "
                    "or connect you with a person."
                )
                break

            called_tools.update(call.name for call in turn.tool_calls)
            tool_result_messages: list[ChatMessage] = []

            for call in turn.tool_calls:
                started = time.perf_counter()
                failed = False
                try:
                    if call.name == "search_knowledge":
                        sk_args = _SearchKnowledgeArgs.model_validate(call.args)
                        chunks = await _search_knowledge_impl(
                            conn,
                            ctx.tenant_id,
                            sk_args.query,
                            ctx.embedder,
                            ctx.reranker,
                        )
                        retrieved_chunks = chunks
                        result_text = _tool_result(
                            spotlight, {"found": len(chunks), "chunks": chunks}
                        )
                        writer(
                            {
                                "type": "tool_call",
                                "name": "search_knowledge",
                                "arguments": call.args,
                                "result": {"chunks": len(chunks)},
                                "success": True,
                                "latency_ms": int((time.perf_counter() - started) * 1000),
                            }
                        )
                    elif call.name == "recommend_items":
                        ri_args = _RecommendItemsArgs.model_validate(call.args)
                        items = await _recommend_items_impl(
                            conn,
                            ctx.tenant_id,
                            ri_args.preferences,
                            ctx.embedder,
                            ctx.reranker,
                        )
                        selections = items
                        result_text = _tool_result(spotlight, {"found": len(items), "items": items})
                        writer(
                            {
                                "type": "tool_call",
                                "name": "recommend_items",
                                "arguments": call.args,
                                "result": {"items": len(items)},
                                "success": True,
                                "latency_ms": int((time.perf_counter() - started) * 1000),
                            }
                        )
                    elif call.name == "get_quote_inputs":
                        qi_args = GetQuoteInputsArgs.model_validate(call.args)
                        raw_sel = [s.model_dump(exclude_none=True) for s in qi_args.selections]
                        quote = await _get_quote_inputs_impl(conn, ctx.tenant_id, raw_sel)
                        engine_quote = quote
                        result_text = _tool_result(
                            spotlight,
                            {
                                "total_cents": quote["total_cents"],
                                "line_items": quote["line_items"],
                            },
                        )
                        writer(
                            {
                                "type": "tool_call",
                                "name": "get_quote_inputs",
                                "arguments": call.args,
                                "result": {"total_cents": quote["total_cents"]},
                                "success": True,
                                "latency_ms": int((time.perf_counter() - started) * 1000),
                            }
                        )
                    elif call.name == "calculate_quote":
                        summary_args = CalculateQuoteArgs.model_validate(call.args)
                        raw_sel = [
                            selection.model_dump(exclude_none=True)
                            for selection in summary_args.selections
                        ]
                        if any(selection.get("rule_code") for selection in raw_sel):
                            raise ValueError(
                                "price summaries accept fixed-price catalog items only"
                            )
                        summary = await _get_quote_inputs_impl(conn, ctx.tenant_id, raw_sel)
                        summary["disclaimer"] = (
                            "Based on the business's current confirmed prices. "
                            "This is not a formal quote."
                        )
                        structured_response = {"type": "price_summary", "summary": summary}
                        writer(structured_response)
                        result_text = _tool_result(
                            spotlight,
                            {"calculated": True, "items": len(summary["line_items"])},
                        )
                        writer(
                            {
                                "type": "tool_call",
                                "name": "calculate_quote",
                                "arguments": call.args,
                                "result": {
                                    "items": len(summary["line_items"]),
                                    "total_cents": summary["total_cents"],
                                },
                                "success": True,
                                "latency_ms": int((time.perf_counter() - started) * 1000),
                            }
                        )
                    elif call.name == "show_catalog":
                        ShowCatalogArgs.model_validate(call.args)
                        catalog = {
                            "offerings": [
                                {
                                    "id": offering.id,
                                    "name": offering.name,
                                    "description": offering.description,
                                    "category": offering.category,
                                    "categories": [
                                        {
                                            "id": category.id,
                                            "name": category.name,
                                            "position": category.position,
                                            "is_primary": category.is_primary,
                                        }
                                        for category in offering.categories
                                    ],
                                    "price_cents": offering.price_cents,
                                    "pricing_wording": offering.pricing_wording,
                                }
                                for offering in package.offerings
                            ]
                        }
                        structured_response = {"type": "catalog", "catalog": catalog}
                        writer(structured_response)
                        result_text = _tool_result(spotlight, {"shown": len(catalog["offerings"])})
                        writer(
                            {
                                "type": "tool_call",
                                "name": "show_catalog",
                                "arguments": call.args,
                                "result": {"offerings": len(catalog["offerings"])},
                                "success": True,
                                "latency_ms": int((time.perf_counter() - started) * 1000),
                            }
                        )
                    elif call.name == "lookup_order_or_ticket":
                        lo_args = _LookupOrderArgs.model_validate(call.args)
                        result = await with_timeout(
                            lookup_order_or_ticket(
                                conn,
                                ctx.tenant_id,
                                lo_args.ref_code,
                                lo_args.customer_ref,
                            ),
                            ctx.tool_timeout_s,
                            what="order lookup",
                        )
                        lookup_result = _lookup_payload(result)
                        result_text = _tool_result(spotlight, lookup_result)
                        writer(
                            {
                                "type": "tool_call",
                                "name": "lookup_order_or_ticket",
                                "arguments": call.args,
                                "result": _lookup_payload(result),
                                "success": True,
                                "latency_ms": int((time.perf_counter() - started) * 1000),
                            }
                        )
                    elif call.name == "create_escalation":
                        ce_args = _CreateEscalationArgs.model_validate(call.args)
                        # C-5: records the handoff, does not end the conversation.
                        # The shared writer dedupes against any still-open
                        # escalation; False means the caller must not hand off a
                        # second time. The status flip that used to live here is
                        # gone from every agent-side path - see
                        # app/agents/escalation.py for why.
                        created = await record_escalation(
                            conn=conn,
                            tenant_id=ctx.tenant_id,
                            conversation_id=UUID(state["conversation_id"]),
                            reason=ce_args.reason,
                            summary=ce_args.summary,
                            intent=ce_args.intent,
                        )
                        if created:
                            escalation_created = True
                            escalation_intent = ce_args.intent
                            writer({"type": "handoff"})
                            ce_result = {"escalated": True}
                            result_text = _tool_result(
                                spotlight, {"escalated": True, "reason": ce_args.reason}
                            )
                        else:
                            # Already open on this conversation: the customer's
                            # reply to the contact ask ("Jordan") is not a new
                            # handoff. Drop the call from called_tools so the
                            # turn neither routes to escalation (which would
                            # stream the handoff text and ask again) nor stops
                            # the loop before the model can store the contact.
                            if not escalation_created:
                                called_tools.discard("create_escalation")
                            ce_result = {"escalated": False, "already_open": True}
                            result_text = _tool_result(
                                spotlight,
                                {
                                    **ce_result,
                                    "note": (
                                        "This conversation is already with the team, so do "
                                        "not hand off again - if the customer just gave "
                                        "their name or email, call set_customer_contact, "
                                        "then answer them briefly."
                                    ),
                                },
                            )
                        writer(
                            {
                                "type": "tool_call",
                                "name": "create_escalation",
                                "arguments": call.args,
                                "result": ce_result,
                                "success": True,
                                "latency_ms": int((time.perf_counter() - started) * 1000),
                            }
                        )
                    elif call.name == "set_customer_contact":
                        sc_args = _SetCustomerContactArgs.model_validate(call.args)
                        stored = await _set_customer_contact_impl(
                            conn,
                            ctx.tenant_id,
                            UUID(state["conversation_id"]),
                            sc_args.name,
                            sc_args.email,
                        )
                        if stored["name"]:
                            customer_name = stored["name"]
                            name_known = True
                            # RF-10: a stored or corrected name updates the chip.
                            # Name only - email is owner-only (ticket 19).
                            writer({"type": "contact", "name": stored["name"]})
                        if stored["email"]:
                            customer_email = stored["email"]
                            email_known = True
                        result_text = _tool_result(spotlight, stored)
                        writer(
                            {
                                "type": "tool_call",
                                "name": "set_customer_contact",
                                "arguments": call.args,
                                "result": {"stored": True},
                                "success": True,
                                "latency_ms": int((time.perf_counter() - started) * 1000),
                            }
                        )
                    elif call.name in order_tools.ORDER_TOOL_NAMES and order_context is not None:
                        arg_model = order_tools.ORDER_TOOL_ARGS[call.name]
                        parsed_args = arg_model.model_validate(call.args)
                        order_result = await order_tools.run_order_tool(
                            call.name,
                            order_context,
                            parsed_args,
                            last_customer_message=last_customer_message,
                        )
                        order_grounded = True
                        order_amounts |= _order_amounts(order_result)
                        if order_result.get("ok") and isinstance(
                            order_result.get("total_cents"), int
                        ):
                            total = int(order_result["total_cents"])
                            order_quote = {
                                "line_items": [
                                    {
                                        "label": line.get("name") or "",
                                        "quantity": line.get("quantity") or 0,
                                        "unit_amount_cents": line.get("unit_price_cents") or 0,
                                        "line_total_cents": line.get("line_total_cents") or 0,
                                    }
                                    for line in order_result.get("lines") or []
                                ],
                                "subtotal_cents": total,
                                "tax_cents": 0,
                                "total_cents": total,
                            }
                            if engine_quote is None:
                                engine_quote = order_quote
                        for alternative in order_result.get("alternatives") or []:
                            if isinstance(alternative.get("price_cents"), int):
                                selections.append(
                                    {
                                        "offering_id": alternative.get("offering_id"),
                                        "price_cents": alternative["price_cents"],
                                    }
                                )
                        result_text = _tool_result(spotlight, order_result)
                        writer(
                            {
                                "type": "tool_call",
                                "name": call.name,
                                "arguments": call.args,
                                "result": order_result,
                                "success": True,
                                "latency_ms": int((time.perf_counter() - started) * 1000),
                            }
                        )
                    else:
                        logger.warning("unknown tool requested: %s", call.name)
                        result_text = _tool_result(
                            spotlight, {"error": f"unknown tool: {call.name}"}
                        )
                except Exception as exc:
                    failed = True
                    logger.exception("tool %s failed", call.name)
                    if call.name == "calculate_quote":
                        deterministic_text = (
                            "I couldn't match every item to a confirmed offering. "
                            "Which items would you like me to include?"
                        )
                    result_text = _tool_result(spotlight, {"error": str(exc)})
                    writer(
                        {
                            "type": "tool_call",
                            "name": call.name,
                            "arguments": call.args,
                            "result": {"error": str(exc)},
                            "success": False,
                            "latency_ms": int((time.perf_counter() - started) * 1000),
                        }
                    )

                logger.info(
                    "agent tool",
                    extra={
                        # Not "name": that is a reserved LogRecord attribute, and
                        # logging raises KeyError rather than shadowing it. This
                        # line sits outside the try above, so that KeyError used
                        # to escape the node and kill every turn that called any
                        # tool - but only where logging is enabled for INFO,
                        # which is production (config.log_level) and not the
                        # default test level. pyproject pins the suite to INFO
                        # so the next one of these fails a test instead.
                        "tool": call.name,
                        "duration_ms": int((time.perf_counter() - started) * 1000),
                        "success": not failed,
                    },
                )

                tool_result_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": result_text,
                    }
                )

                if structured_response is not None or deterministic_text is not None:
                    break

            messages.append(turn.history_message)
            messages.extend(tool_result_messages)

            if (
                "create_escalation" in called_tools
                or structured_response is not None
                or deterministic_text is not None
            ):
                break

    # set_customer_contact is bookkeeping, not retrieval or money: it must not
    # cost the turn its one-call fast path or change how the answer is grounded.
    routing_tools = called_tools - {"set_customer_contact"}
    route = _determine_route(routing_tools, has_corpus=bool(package.chunks))
    contact_state = {"customer_name_known": name_known, "customer_email_known": email_known}

    if structured_response is not None or deterministic_text is not None:
        response_text = deterministic_text or (
            "Here is the current price summary."
            if structured_response and structured_response["type"] == "price_summary"
            else "Here's what we currently offer."
        )
        writer({"type": "token", "text": response_text})
        return {
            "route": "structured",
            "draft_response": response_text,
            "draft_deterministic": True,
            **({"response": structured_response} if structured_response else {}),
            "selections": selections,
            "engine_quote": engine_quote,
            "lookup": lookup_result,
            "owner_material": package.owner_material(),
            "offerings_text": package.offerings_text(),
            "contract": contract,
            "author_node": "agent",
            "intent": intent_for_route("structured"),
            "action": "respond",
            **contact_state,
        }

    if route == "escalation":
        return {
            "route": route,
            "escalated": True,
            "escalation_reason": "tool_requested",
            "intent": as_intent(escalation_intent) or intent_for_tools(routing_tools),
            "action": "escalate",
            **contact_state,
        }

    if answer_text and not routing_tools:
        # P-3: the model answered straight from the package, so its prose is the
        # draft and the draft node is skipped - one LLM call for the whole turn.
        #
        # Only a turn that called no tools qualifies *here*, because this branch
        # grounds from the package: on the hybrid path the package carries no
        # corpus, so prose after a search would be judged against nothing. A tool
        # turn whose prose IS grounded in the tool result (and called no money
        # tool) takes the branch below instead.
        #
        # Everything after the draft is untouched: this text still goes through
        # inspection before a customer sees any of it.
        grounding = [
            {"id": str(chunk.id), "content": chunk.content, "metadata": chunk.metadata}
            for chunk in package.chunks
        ]
        cited = _cited_chunks(answer_text, package.chunks) if package.chunks else []
        if cited:
            writer(
                {
                    "type": "citations",
                    "citations": [
                        {
                            "index": i + 1,
                            "source": citation_source(chunk),
                            "snippet": chunk["content"][:200],
                        }
                        for i, chunk in enumerate(cited)
                    ],
                }
            )
        writer({"type": "token", "text": answer_text})
        logger.info(
            "agent direct answer",
            extra={"route": route, "chars": len(answer_text), "cited": len(cited)},
        )
        return {
            "route": route,
            "draft_response": answer_text,
            "draft_deterministic": False,
            "retrieved_chunks": grounding,
            "selections": selections,
            "engine_quote": engine_quote,
            "lookup": lookup_result,
            "owner_material": package.owner_material(),
            "offerings_text": package.offerings_text(),
            "contract": contract,
            "author_node": "agent",
            "intent": intent_for_route(route),
            "action": "respond",
            **contact_state,
        }

    if answer_text and _grounded_terminal_prose(
        route=route,
        called_tools=called_tools,
        retrieved_chunks=retrieved_chunks,
        selections=selections,
        order_grounded=order_grounded,
    ):
        # Slice 3: the terminal round's prose is grounded in what the tool that
        # ran before it put in the prompt - ``search_knowledge`` now returns the
        # chunks, ``recommend_items`` its items - and no money tool was called,
        # so this prose IS the draft and the draft node is skipped: one fewer
        # model call on every such turn.
        #
        # Everything after the draft is untouched: this still goes through
        # price_gate and inspection, and a rejected draft still redrafts through
        # the draft node (graph.py routes the retry edge by node name). The
        # grounding used here is the tool's chunks, which is exactly what the
        # model read; inspection judges against the same material.
        grounding = retrieved_chunks
        cited = _cited_chunks(answer_text, grounding) if grounding else []
        if cited:
            writer(
                {
                    "type": "citations",
                    "citations": [
                        {
                            "index": i + 1,
                            "source": citation_source(chunk),
                            "snippet": chunk["content"][:200],
                        }
                        for i, chunk in enumerate(cited)
                    ],
                }
            )
        writer({"type": "token", "text": answer_text})
        logger.info(
            "agent grounded tool answer",
            extra={"route": route, "chars": len(answer_text), "cited": len(cited)},
        )
        return {
            "route": route,
            "draft_response": answer_text,
            "draft_deterministic": False,
            "retrieved_chunks": grounding,
            "selections": selections,
            "engine_quote": engine_quote,
            "order_amounts_cents": sorted(order_amounts),
            "lookup": lookup_result,
            "owner_material": package.owner_material(),
            "offerings_text": package.offerings_text(),
            "contract": contract,
            "author_node": "agent",
            "intent": intent_for_route(route),
            "action": "respond",
            **contact_state,
        }

    if route == "knowledge" and not retrieved_chunks:
        # The package brought the corpus but the model returned no prose to use
        # it (an empty completion, or it stopped after a non-search tool). The
        # draft node can still write a grounded answer from that material, so
        # hand it over rather than letting the turn refuse with nothing in hand.
        retrieved_chunks = [
            {"id": str(chunk.id), "content": chunk.content, "metadata": chunk.metadata}
            for chunk in package.chunks
        ]

    return {
        "route": route,
        "retrieved_chunks": retrieved_chunks,
        "selections": selections,
        "engine_quote": engine_quote,
        "order_amounts_cents": sorted(order_amounts),
        "lookup": lookup_result,
        "owner_material": package.owner_material(),
        "offerings_text": package.offerings_text(),
        "contract": contract,
        "intent": intent_for_route(route),
        "action": "respond",
        **contact_state,
    }

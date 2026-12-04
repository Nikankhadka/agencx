"""32 slice F: the nine customer order tools.

The model selects offering ids and quantities. It never supplies an amount,
a state, or a committed timestamp: every total comes from the pricing engine,
every slot from availability plus a signed token, and every state from the
order service. The handlers here are the server-side gate between the model's
selection and the trusted writer.

Tool availability is decided in ``agent_node._tools_for``: reads before
identity, draft writes after name plus one contact, and the order actions only
while this conversation has an open order. Each handler re-checks what it can,
because the gate is a prompt convenience and the handler is the boundary.

Writes run as ``tenant_admin``: order and capacity rows are owner-write under
RLS (Shape A), so a customer-role write would be refused. The model still never
writes SQL - it picks from this fixed tool list, the handler validates, and the
service owns the transaction.
"""

from __future__ import annotations

import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.features.capacity import service as capacity_service
from app.features.leads import service as leads_service
from app.features.orders import service as orders_service
from app.features.orders.slot_tokens import SlotTokenError, sign_slot, verify_slot
from app.features.scheduling.service import AvailabilityError
from app.features.scheduling.service import check_availability as availability_check
from app.shared import db
from app.shared.config import get_settings

# The order states a conversation still has work in. ``fulfilled`` stays open
# because the ledger may still be due; the closed states are the five the state
# machine never leaves.
OPEN_STATES = frozenset(
    {"draft", "quoted", "pending_owner", "confirmed", "in_progress", "ready", "fulfilled"}
)
_TERMINAL_STATES = ("completed", "cancelled", "declined", "expired", "no_show")
_CANCELLABLE_STATES = frozenset({"draft", "pending_owner", "quoted", "confirmed"})
_RESCHEDULABLE_STATES = frozenset({"draft", "confirmed"})
_LATER_STATES = frozenset({"confirmed", "in_progress", "ready", "fulfilled", "completed"})
_OPEN_PAYMENT_STATES = frozenset({"due", "processing"})
_DEFAULT_TTL_MINUTES = 15
_ALTERNATIVE_SLOTS_DAYS = 14
_MAX_ALTERNATIVES = 3

# Accepted only as the opening phrase of the message, never as a substring
# buried later: "I cannot confirm" and "I confirm" are both refusals.
_AFFIRMATIVE = (
    "yes",
    "yeah",
    "yep",
    "yup",
    "sure",
    "ok",
    "okay",
    "correct",
    "confirm",
    "confirmed",
    "absolutely",
    "definitely",
    "go ahead",
    "sounds good",
    "thats right",
    "that is right",
    "please do",
    "please confirm",
)

# Any of these as a whole token anywhere in the message makes it a non-yes:
# negations, contractions with n't, and the starters of a question. The list is
# what makes the check conservative, because an affirm word can still sit next
# to a doubt: "not okay" and "yes but let me think" are not consent.
_NEGATION = frozenset(
    {
        "no",
        "not",
        "never",
        "without",
        "nor",
        "none",
        "nothing",
        "cannot",
        "unable",
        "dont",
        "doesnt",
        "didnt",
        "isnt",
        "arent",
        "wasnt",
        "werent",
        "wont",
        "wouldnt",
        "cant",
        "couldnt",
        "shouldnt",
        "mustnt",
        "neednt",
        "havent",
        "hasnt",
        "stop",
        "wait",
        "hold",
        "cancel",
        "change",
        "instead",
        "actually",
        "but",
        "however",
        "maybe",
        "perhaps",
        "unsure",
        "can",
        "could",
        "would",
        "will",
        "should",
        "do",
        "does",
        "did",
        "is",
        "are",
        "am",
        "may",
        "might",
        "what",
        "when",
        "where",
        "who",
        "why",
        "how",
    }
)


class OrderLineSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offering_id: str = Field(description="The offering id from the catalog")
    quantity: int = Field(default=1, ge=1, description="How many of this offering")


class CheckAvailabilityArgs(BaseModel):
    """A read: when the business can serve this offering. No hold is written."""

    model_config = ConfigDict(extra="forbid")

    offering_id: str = Field(description="The offering id from the catalog")
    from_date: str | None = Field(
        default=None, description="Earliest local date, YYYY-MM-DD. Omit for today."
    )
    to_date: str | None = Field(
        default=None, description="Latest local date, YYYY-MM-DD. Omit for two weeks out."
    )
    quantity: int = Field(default=1, ge=1)


class StartOrderArgs(BaseModel):
    """A draft write. ``slot_token`` is the only time handle; no timestamp."""

    model_config = ConfigDict(extra="forbid")

    lines: list[OrderLineSelection] = Field(min_length=1)
    slot_token: str | None = Field(
        default=None,
        description=(
            "The opaque token check_availability returned for the chosen slot. Never a time."
        ),
    )
    fulfillment_mode: str | None = Field(
        default=None, description="pickup, delivery, in_house, onsite, shipping, or remote"
    )


class UpdateOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_ref: str = Field(description="The order reference the customer was given")
    lines: list[OrderLineSelection] = Field(min_length=1)


class CreateLeadArgs(BaseModel):
    """A quote request, stored as one lead row. The preferred window is customer
    input, not a commitment, so it is text the owner reads."""

    model_config = ConfigDict(extra="forbid")

    offering_id: str | None = Field(default=None, description="The offering or job id if known")
    preferred_window: str | None = Field(
        default=None, description="When the customer would like the work, in their words"
    )
    notes: str = Field(default="", description="Anything else the owner needs to quote")


class ConfirmOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_ref: str = Field(description="The order reference the customer was given")
    customer_confirmed: bool = Field(
        default=False,
        description="True only when the customer themselves said yes to placing the order",
    )


class GetOrderStatusArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref_code: str = Field(description="The order reference")
    email: str | None = Field(
        default=None, description="The email on the order, when it is not this conversation's"
    )


class CreatePaymentLinkArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_ref: str = Field(description="The confirmed order reference")


class CancelOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_ref: str = Field(description="The order reference to cancel")


class RescheduleOrderArgs(BaseModel):
    """The new slot is a token, never a timestamp."""

    model_config = ConfigDict(extra="forbid")

    order_ref: str = Field(description="The order reference to move")
    slot_token: str = Field(
        description="The opaque token check_availability returned for the new slot"
    )


ORDER_TOOL_ARGS: dict[str, type[BaseModel]] = {
    "check_availability": CheckAvailabilityArgs,
    "start_order": StartOrderArgs,
    "update_order": UpdateOrderArgs,
    "create_lead": CreateLeadArgs,
    "confirm_order": ConfirmOrderArgs,
    "get_order_status": GetOrderStatusArgs,
    "create_payment_link": CreatePaymentLinkArgs,
    "cancel_order": CancelOrderArgs,
    "reschedule_order": RescheduleOrderArgs,
}
ORDER_TOOL_NAMES = frozenset(ORDER_TOOL_ARGS)


@dataclass(frozen=True)
class ToolContext:
    """The conversation facts a tool turn may use. Never model-supplied."""

    tenant_id: UUID
    conversation_id: UUID
    customer_name: str | None
    customer_email: str | None
    slug: str
    ordering: dict[str, Any]

    @property
    def identity_known(self) -> bool:
        """Name plus one contact. Conversations store a name and an email."""
        return bool(self.customer_name and self.customer_email)

    @property
    def quote_based(self) -> bool:
        capabilities = self.ordering.get("capabilities") or {}
        sell = capabilities.get("sell") or []
        return self.ordering.get("mode") == "quotes" or "quotes" in sell

    @property
    def defaults(self) -> dict[str, Any]:
        defaults = self.ordering.get("defaults")
        return defaults if isinstance(defaults, dict) else {}


def _error(code: str, **extra: Any) -> dict[str, Any]:
    return {"ok": False, "error": code, **extra}


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


def _uuid_or_none(value: str | None) -> UUID | None:
    if not value:
        return None
    try:
        return UUID(value)
    except (TypeError, ValueError):
        return None


def _normalize_email(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip().lower()
    return cleaned or None


def _normalize_message(message: str) -> str:
    """Lowercase, drop apostrophes, turn punctuation into spaces, collapse."""
    text = message.casefold().replace("'", "").replace("\u2019", "")
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text).split())


def _is_affirmative(message: str) -> bool:
    """A conservative yes from the customer's own last message.

    A question is never a yes. The message is lowercased, its apostrophes
    dropped, and every non-alphanumeric turned into a space, giving a token
    list and one normalized string. It is refused when it carries a question
    mark, or when any token is a negation, a ``n't`` contraction, an
    interrogative starter, or a caution word: "I cannot confirm" and "not okay"
    contain an affirm word and neither is consent, and "can you confirm" is a
    question even without its mark. Otherwise it is accepted only when the
    normalized message *starts with* a whole affirmative phrase, so an
    affirmation buried mid-sentence never counts.

    Accepted: "Yes please", "Go ahead", "That's right", "Please confirm".
    Refused: "I cannot confirm", "I couldn't confirm", "unable to confirm",
    "can you confirm", "shouldn't confirm", "not okay", "no", "wait".
    """
    if "?" in message:
        return False
    normalized = _normalize_message(message)
    if not normalized:
        return False
    if any(token in _NEGATION for token in normalized.split()):
        return False
    return any(
        normalized == phrase or normalized.startswith(f"{phrase} ") for phrase in _AFFIRMATIVE
    )


async def load_ordering(conn: db.AppConnection, tenant_id: UUID | str) -> dict[str, Any] | None:
    """The tenant's ``config.ordering`` block, or None when no mode is set."""
    raw = await conn.fetchval(
        "select config->'ordering' from tenant_config where tenant_id = $1", tenant_id
    )
    if raw is None:
        return None
    parsed = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(parsed, dict):
        return None
    capabilities = parsed.get("capabilities")
    if not isinstance(capabilities, dict) or not capabilities.get("sell"):
        return None
    return parsed


async def find_open_order(
    conn: db.AppConnection, tenant_id: UUID | str, conversation_id: UUID | str
) -> dict[str, Any] | None:
    row = await conn.fetchrow(
        "select id, ref_code, state, starts_at from orders "
        "where tenant_id = $1 and conversation_id = $2 and state <> all($3::text[]) "
        "order by created_at desc limit 1",
        tenant_id,
        conversation_id,
        list(_TERMINAL_STATES),
    )
    return dict(row) if row is not None else None


async def _order_by_ref(
    conn: db.AppConnection, tenant_id: UUID | str, ref_code: str
) -> dict[str, Any] | None:
    row = await conn.fetchrow(
        "select id, ref_code, state, starts_at from orders "
        "where tenant_id = $1 and upper(ref_code) = upper($2)",
        tenant_id,
        ref_code,
    )
    return dict(row) if row is not None else None


async def _conversation_order(ctx: ToolContext, ref_code: str) -> dict[str, Any] | None:
    async with db.tenant_context(ctx.tenant_id, "tenant_admin") as conn:
        row = await conn.fetchrow(
            "select id, ref_code, state, starts_at from orders "
            "where tenant_id = $1 and conversation_id = $2 and upper(ref_code) = upper($3)",
            ctx.tenant_id,
            ctx.conversation_id,
            ref_code,
        )
    return dict(row) if row is not None else None


async def _authorized_order(
    ctx: ToolContext, ref_code: str, *, email: str | None = None
) -> dict[str, Any] | None:
    """An order this conversation may act on or read.

    The conversation that placed it always may. A different conversation may
    when the supplied (or this conversation's) email matches the email on the
    linked conversation, normalized on both sides.
    """
    async with db.tenant_context(ctx.tenant_id, "customer") as conn:
        row = await conn.fetchrow(
            "select id, ref_code, state, starts_at, conversation_id from orders "
            "where tenant_id = $1 and upper(ref_code) = upper($2)",
            ctx.tenant_id,
            ref_code,
        )
        if row is None:
            return None
        if row["conversation_id"] is not None and str(row["conversation_id"]) == str(
            ctx.conversation_id
        ):
            return dict(row)
        supplied = _normalize_email(email) or _normalize_email(ctx.customer_email)
        if supplied is None or row["conversation_id"] is None:
            return None
        linked = await conn.fetchval(
            "select customer_email from conversations where tenant_id = $1 and id = $2",
            ctx.tenant_id,
            row["conversation_id"],
        )
    if _normalize_email(linked) != supplied:
        return None
    return dict(row)


def _ttl_minutes(ctx: ToolContext) -> int:
    try:
        return max(int(ctx.defaults.get("hold_ttl_minutes", _DEFAULT_TTL_MINUTES)), 1)
    except (TypeError, ValueError):
        return _DEFAULT_TTL_MINUTES


def _timezone(ctx: ToolContext) -> str:
    return str(ctx.defaults.get("timezone") or "Australia/Sydney")


def _slot_payload(
    ctx: ToolContext, offering_id: UUID, start: datetime, end: datetime, timezone: str
) -> dict[str, Any]:
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "timezone": timezone,
        "slot_token": sign_slot(
            tenant_id=ctx.tenant_id,
            conversation_id=ctx.conversation_id,
            offering_id=offering_id,
            starts_at=start,
            ends_at=end,
            ttl_minutes=_ttl_minutes(ctx),
        ),
    }


async def _fresh_availability(
    ctx: ToolContext, offering_id: UUID, quantity: int
) -> dict[str, Any] | None:
    now = datetime.now(UTC)
    try:
        result = await availability_check(
            ctx.tenant_id,
            offering_id,
            now,
            now + timedelta(days=_ALTERNATIVE_SLOTS_DAYS),
            quantity=quantity,
            role="customer",
        )
    except AvailabilityError:
        return None
    return {
        "sold_out": result.sold_out,
        "promise_at": _iso(result.promise_at),
        "timezone": result.timezone,
        "slots": [
            _slot_payload(ctx, offering_id, slot.start, slot.end, result.timezone)
            for slot in result.slots
        ],
    }


async def _stock_alternatives(
    ctx: ToolContext, offering_id: UUID, quantity: int
) -> list[dict[str, Any]]:
    """Other active offerings in the sold-out item's own categories."""
    async with db.tenant_context(ctx.tenant_id, "customer") as conn:
        rows = await conn.fetch(
            """
            select o.id, o.name, o.price_cents
              from offerings o
             where o.tenant_id = $1 and o.active and not o.sold_out and o.id <> $2
               and exists (
                 select 1 from offering_category_memberships mine
                   join offering_category_memberships theirs
                     on theirs.tenant_id = mine.tenant_id
                    and theirs.category_id = mine.category_id
                  where mine.tenant_id = $1 and mine.offering_id = $2
                    and theirs.offering_id = o.id
               )
             order by o.name
             limit 6
            """,
            ctx.tenant_id,
            offering_id,
        )
        alternatives: list[dict[str, Any]] = []
        for row in rows:
            availability = await _fresh_availability(ctx, row["id"], quantity)
            if availability is None or availability["sold_out"]:
                continue
            alternatives.append(
                {
                    "offering_id": str(row["id"]),
                    "name": row["name"],
                    "price_cents": row["price_cents"],
                }
            )
            if len(alternatives) >= _MAX_ALTERNATIVES:
                break
    return alternatives


async def _capacity_failure(
    ctx: ToolContext, exc: capacity_service.CapacityUnavailable, *, offering_id: UUID, quantity: int
) -> dict[str, Any]:
    if exc.code == "sold_out":
        return _error(
            "sold_out",
            alternatives=await _stock_alternatives(ctx, offering_id, quantity),
        )
    if exc.code == "slot_taken":
        fresh = await _fresh_availability(ctx, offering_id, quantity)
        return _error("slot_taken", **(fresh or {}))
    return _error(exc.code)


def _line_inputs(
    selections: list[OrderLineSelection],
) -> list[orders_service.OrderLineInput] | None:
    lines: list[orders_service.OrderLineInput] = []
    for selection in selections:
        offering_id = _uuid_or_none(selection.offering_id)
        if offering_id is None:
            return None
        lines.append(
            orders_service.OrderLineInput(offering_id=offering_id, quantity=selection.quantity)
        )
    return lines


def _order_payload(order: dict[str, Any]) -> dict[str, Any]:
    return {
        "ref_code": order.get("ref_code"),
        "state": order.get("state"),
        "payment_state": order.get("payment_state"),
        "total_cents": order.get("total_cents"),
        "starts_at": _iso(order.get("starts_at")),
        "ends_at": _iso(order.get("ends_at")),
        "promise_at": _iso(order.get("promise_at")),
        "timezone": order.get("timezone"),
        "lines": [
            {
                "offering_id": str(line.get("offering_id"))
                if line.get("offering_id") is not None
                else None,
                "name": line.get("name_snapshot"),
                "quantity": line.get("quantity"),
                "unit_price_cents": line.get("unit_price_cents"),
                "line_total_cents": line.get("line_total_cents"),
            }
            for line in order.get("lines") or []
        ],
    }


def _ledger_summary(payments: list[dict[str, Any]]) -> dict[str, int]:
    paid = sum(
        int(row["amount_cents"])
        for row in payments
        if row["kind"] != "refund" and row["state"] == "paid"
    )
    refunded = sum(int(row["amount_cents"]) for row in payments if row["kind"] == "refund")
    due = sum(
        int(row["amount_cents"])
        for row in payments
        if row["kind"] != "refund" and row["state"] in _OPEN_PAYMENT_STATES
    )
    return {"paid_cents": paid, "due_cents": due, "refunded_cents": refunded}


async def _lead_minutes(ctx: ToolContext, order_id: UUID | str) -> int:
    """The longest lead time among the order's lines, else the tenant default."""
    default = 0
    try:
        default = max(int(ctx.defaults.get("lead_time_minutes", 0)), 0)
    except (TypeError, ValueError):
        default = 0
    async with db.tenant_context(ctx.tenant_id, "customer") as conn:
        rows = await conn.fetch(
            """
            select o.lead_time_minutes
              from order_lines ol
              join offerings o on o.tenant_id = ol.tenant_id and o.id = ol.offering_id
             where ol.tenant_id = $1 and ol.order_id = $2
            """,
            ctx.tenant_id,
            order_id,
        )
    lead = default
    for row in rows:
        try:
            value = int(row["lead_time_minutes"] or 0)
        except (TypeError, ValueError):
            continue
        lead = max(lead, value if value > 0 else default)
    return lead


def _inside_lead_window(starts_at: datetime | None, lead_minutes: int) -> bool:
    if starts_at is None:
        return False
    return starts_at - datetime.now(UTC) <= timedelta(minutes=lead_minutes)


def _tenant_lead_minutes(ctx: ToolContext) -> int:
    try:
        return max(int(ctx.defaults.get("lead_time_minutes", 0)), 0)
    except (TypeError, ValueError):
        return 0


def _slot_too_soon(starts_at: datetime, lead_minutes: int, now: datetime | None = None) -> bool:
    """A token is only honoured for a future time at least the lead time ahead.

    ``check_availability`` applies the same floor, so this catches a token that
    was minted before the clock moved (or before the owner raised the lead).
    """
    moment = now or datetime.now(UTC)
    return starts_at <= moment or starts_at < moment + timedelta(minutes=lead_minutes)


async def _has_interval_requirement(ctx: ToolContext, offering_id: UUID) -> bool:
    """Whether the offering has anything to hold besides stock.

    A stock-only offering has no slot to book, so a token naming one cannot be
    honoured even if its signature is valid.
    """
    async with db.tenant_context(ctx.tenant_id, "customer") as conn:
        found = await conn.fetchval(
            """
            select 1
              from offering_capacity_requirements r
              join capacity_pools p
                on p.tenant_id = r.tenant_id and p.id = r.pool_id
             where r.tenant_id = $1 and r.offering_id = $2 and p.kind <> 'stock'
             limit 1
            """,
            ctx.tenant_id,
            offering_id,
        )
    return found is not None


async def check_availability(ctx: ToolContext, args: CheckAvailabilityArgs) -> dict[str, Any]:
    offering_id = _uuid_or_none(args.offering_id)
    if offering_id is None:
        return _error("offering_not_found")
    now = datetime.now(UTC)
    try:
        from_ = (
            datetime.combine(date.fromisoformat(args.from_date), time.min)
            if args.from_date
            else now
        )
        to = (
            datetime.combine(date.fromisoformat(args.to_date), time.min)
            if args.to_date
            else from_ + timedelta(days=_ALTERNATIVE_SLOTS_DAYS)
        )
    except ValueError:
        return _error("invalid_date")
    try:
        result = await availability_check(
            ctx.tenant_id,
            offering_id,
            from_,
            to,
            quantity=args.quantity,
            role="customer",
        )
    except AvailabilityError as exc:
        return _error(exc.code)
    return {
        "ok": True,
        "sold_out": result.sold_out,
        "promise_at": _iso(result.promise_at),
        "timezone": result.timezone,
        "slots": [
            _slot_payload(ctx, offering_id, slot.start, slot.end, result.timezone)
            for slot in result.slots
        ],
    }


async def start_order(ctx: ToolContext, args: StartOrderArgs) -> dict[str, Any]:
    if not ctx.identity_known:
        return _error("identity_required")
    lines = _line_inputs(args.lines)
    if lines is None:
        return _error("offering_not_found")

    slot = None
    if args.slot_token:
        try:
            slot = verify_slot(
                args.slot_token,
                tenant_id=ctx.tenant_id,
                conversation_id=ctx.conversation_id,
            )
        except SlotTokenError:
            first = UUID(str(lines[0].offering_id))
            fresh = await _fresh_availability(ctx, first, sum(line.quantity for line in lines))
            return _error("slot_expired", **(fresh or {}))
        quantity = sum(line.quantity for line in lines)
        # The token names one offering. Every line must be that offering, and a
        # stock-only offering has no slot to honour.
        if any(line.offering_id != slot.offering_id for line in lines) or not (
            await _has_interval_requirement(ctx, slot.offering_id)
        ):
            return _error("slot_not_applicable")
        if _slot_too_soon(slot.starts_at, _tenant_lead_minutes(ctx)):
            fresh = await _fresh_availability(ctx, slot.offering_id, quantity)
            return _error("slot_expired", **(fresh or {}))

    acceptance = str((ctx.ordering.get("capabilities") or {}).get("acceptance") or "auto")
    quantity = sum(line.quantity for line in lines)
    try:
        order = await orders_service.create_order(
            tenant_id=ctx.tenant_id,
            lines=lines,
            conversation_id=ctx.conversation_id,
            customer_ref=ctx.customer_name,
            fulfillment_mode=args.fulfillment_mode,
            time_mode="slot" if slot else None,
            starts_at=slot.starts_at if slot else None,
            ends_at=slot.ends_at if slot else None,
            timezone=_timezone(ctx) if slot else None,
            acceptance=acceptance,
            role="tenant_admin",
        )
    except capacity_service.CapacityUnavailable as exc:
        return await _capacity_failure(
            ctx, exc, offering_id=UUID(str(lines[0].offering_id)), quantity=quantity
        )
    except orders_service.OrderValidationError as exc:
        return _error("invalid_lines", detail=str(exc))
    return {"ok": True, **_order_payload(order)}


async def update_order(ctx: ToolContext, args: UpdateOrderArgs) -> dict[str, Any]:
    order = await _conversation_order(ctx, args.order_ref)
    if order is None:
        return _error("not_found")
    if str(order["state"]) != "draft":
        return _error("not_draft", state=order["state"])
    lines = _line_inputs(args.lines)
    if lines is None:
        return _error("offering_not_found")
    try:
        updated = await orders_service.update_draft(
            tenant_id=ctx.tenant_id,
            order_id=order["id"],
            conversation_id=ctx.conversation_id,
            lines=lines,
        )
    except capacity_service.CapacityUnavailable as exc:
        total_quantity = sum(line.quantity for line in lines)
        return await _capacity_failure(
            ctx,
            exc,
            offering_id=UUID(str(lines[0].offering_id)),
            quantity=total_quantity,
        )
    except orders_service.OrderValidationError as exc:
        return _error("invalid_lines", detail=str(exc))
    return {"ok": True, **_order_payload(updated)}


async def create_lead(ctx: ToolContext, args: CreateLeadArgs) -> dict[str, Any]:
    if not ctx.identity_known:
        return _error("identity_required")
    if not ctx.quote_based:
        return _error("quotes_not_enabled")
    offering_id = _uuid_or_none(args.offering_id)
    if args.offering_id and offering_id is None:
        return _error("offering_not_found")
    notes = args.notes.strip()
    if args.preferred_window:
        window = args.preferred_window.strip()
        notes = (
            f"{notes}\nPreferred window: {window}".strip()
            if notes
            else f"Preferred window: {window}"
        )
    try:
        lead = await leads_service.create_lead(
            tenant_id=ctx.tenant_id,
            intent="quote",
            source="chat",
            conversation_id=ctx.conversation_id,
            customer_name=ctx.customer_name,
            customer_email=ctx.customer_email,
            offering_id=offering_id,
            notes=notes,
            role="tenant_admin",
        )
    except leads_service.LeadValidationError as exc:
        return _error("invalid_lead", detail=str(exc))
    return {"ok": True, "lead_id": str(lead["id"]), "status": lead["status"]}


async def confirm_order(
    ctx: ToolContext, args: ConfirmOrderArgs, *, last_customer_message: str = ""
) -> dict[str, Any]:
    order = await _conversation_order(ctx, args.order_ref)
    if order is None:
        return _error("not_found")
    if not args.customer_confirmed or not _is_affirmative(last_customer_message):
        return _error("confirmation_required", state=order["state"])
    try:
        confirmed = await orders_service.confirm(
            tenant_id=ctx.tenant_id,
            order_id=order["id"],
            conversation_id=ctx.conversation_id,
        )
    except capacity_service.CapacityUnavailable as exc:
        # Confirmation re-checks capacity (D54), so a hold that expired while
        # the customer was deciding can now fail here. The order stays draft.
        detail = await orders_service.get_order(
            tenant_id=ctx.tenant_id, order_id=order["id"], role="customer"
        )
        lines = (detail or {}).get("lines") or []
        offering_id = lines[0].get("offering_id") if lines else None
        if offering_id is None:
            return _error(exc.code, state=order["state"])
        quantity = sum(int(line.get("quantity") or 1) for line in lines)
        return await _capacity_failure(
            ctx, exc, offering_id=UUID(str(offering_id)), quantity=quantity
        )
    except orders_service.InvalidOrderTransition:
        return _error("cannot_confirm", state=order["state"])
    return {"ok": True, **_order_payload(confirmed)}


async def get_order_status(ctx: ToolContext, args: GetOrderStatusArgs) -> dict[str, Any]:
    order = await _authorized_order(ctx, args.ref_code, email=args.email)
    if order is None:
        return _error("not_found")
    detail = await orders_service.get_order(
        tenant_id=ctx.tenant_id, order_id=order["id"], role="customer"
    )
    if detail is None:
        return _error("not_found")
    payments = [
        {
            "kind": row["kind"],
            "amount_cents": row["amount_cents"],
            "currency": row["currency"],
            "state": row["state"],
        }
        for row in detail.get("payments") or []
    ]
    return {
        "ok": True,
        **_order_payload(detail),
        "payments": payments,
        "ledger": _ledger_summary(detail.get("payments") or []),
    }


async def create_payment_link(ctx: ToolContext, args: CreatePaymentLinkArgs) -> dict[str, Any]:
    order = await _authorized_order(ctx, args.order_ref)
    if order is None:
        return _error("not_found")
    if str(order["state"]) not in _LATER_STATES:
        return _error("not_confirmed", state=order["state"])
    detail = await orders_service.get_order(
        tenant_id=ctx.tenant_id, order_id=order["id"], role="customer"
    )
    if detail is None:
        return _error("not_found")
    due = [
        row
        for row in detail.get("payments") or []
        if row["kind"] != "refund" and row["state"] in _OPEN_PAYMENT_STATES
    ]
    if not due:
        return _error("nothing_due", payment_state=detail.get("payment_state"))
    row = due[0]
    base = get_settings().public_base_url.rstrip("/")
    return {
        "ok": True,
        "url": f"{base}/{ctx.slug}/pay/{row['id']}",
        "amount_cents": row["amount_cents"],
        "currency": row["currency"],
        "kind": row["kind"],
        "state": row["state"],
    }


async def cancel_order(ctx: ToolContext, args: CancelOrderArgs) -> dict[str, Any]:
    order = await _authorized_order(ctx, args.order_ref)
    if order is None:
        return _error("not_found")
    if str(order["state"]) not in _CANCELLABLE_STATES:
        return _error("cannot_cancel", state=order["state"])
    lead = await _lead_minutes(ctx, order["id"])
    if _inside_lead_window(order["starts_at"], lead):
        return _error("too_late", state=order["state"])
    try:
        cancelled = await orders_service.apply_action(
            tenant_id=ctx.tenant_id,
            order_id=order["id"],
            action="cancel",
            role="tenant_admin",
        )
    except orders_service.InvalidOrderTransition:
        return _error("cannot_cancel", state=order["state"])
    return {"ok": True, **_order_payload(cancelled)}


async def reschedule_order(ctx: ToolContext, args: RescheduleOrderArgs) -> dict[str, Any]:
    order = await _authorized_order(ctx, args.order_ref)
    if order is None:
        return _error("not_found")
    if str(order["state"]) not in _RESCHEDULABLE_STATES:
        return _error("cannot_reschedule", state=order["state"])
    detail = await orders_service.get_order(
        tenant_id=ctx.tenant_id, order_id=order["id"], role="customer"
    )
    offering_id = None
    quantity = 1
    line_offerings: list[UUID] = []
    if detail and detail.get("lines"):
        first = detail["lines"][0]
        offering_id = first.get("offering_id")
        quantity = sum(int(line.get("quantity") or 1) for line in detail["lines"])
        line_offerings = [
            UUID(str(line["offering_id"]))
            for line in detail["lines"]
            if line.get("offering_id") is not None
        ]
    try:
        slot = verify_slot(
            args.slot_token,
            tenant_id=ctx.tenant_id,
            conversation_id=ctx.conversation_id,
        )
    except SlotTokenError:
        fresh = await _fresh_availability(ctx, offering_id, quantity) if offering_id else None
        return _error("slot_expired", **(fresh or {}))
    # The token names one offering, so every line of the order must be it. A
    # multi-offering order cannot share one slot token and books separately this
    # slice.
    if (
        not line_offerings
        or any(line_offering != slot.offering_id for line_offering in line_offerings)
        or not (await _has_interval_requirement(ctx, slot.offering_id))
    ):
        return _error("slot_not_applicable")
    if _slot_too_soon(slot.starts_at, _tenant_lead_minutes(ctx)):
        fresh = await _fresh_availability(ctx, slot.offering_id, quantity)
        return _error("slot_expired", **(fresh or {}))

    lead = await _lead_minutes(ctx, order["id"])
    if _inside_lead_window(order["starts_at"], lead):
        return _error("too_late", state=order["state"])

    try:
        moved = await orders_service.reschedule(
            tenant_id=ctx.tenant_id,
            order_id=order["id"],
            conversation_id=ctx.conversation_id,
            starts_at=slot.starts_at,
            ends_at=slot.ends_at,
        )
    except capacity_service.CapacityUnavailable as exc:
        if exc.code == "slot_taken" and offering_id is not None:
            fresh = await _fresh_availability(ctx, offering_id, quantity)
            return _error("slot_taken", **(fresh or {}))
        return _error(exc.code)
    except orders_service.InvalidOrderTransition:
        return _error("cannot_reschedule", state=order["state"])
    return {"ok": True, **_order_payload(moved)}


_Handler = Callable[[ToolContext, Any], Awaitable[dict[str, Any]]]

_HANDLERS: dict[str, _Handler] = {
    "check_availability": check_availability,
    "start_order": start_order,
    "update_order": update_order,
    "create_lead": create_lead,
    "get_order_status": get_order_status,
    "create_payment_link": create_payment_link,
    "cancel_order": cancel_order,
    "reschedule_order": reschedule_order,
}


async def run_order_tool(
    name: str,
    ctx: ToolContext,
    args: BaseModel,
    *,
    last_customer_message: str = "",
) -> dict[str, Any]:
    """Dispatch one validated tool call. The one branch that is not a mapping:
    confirmation additionally reads the customer's own last message."""
    # The prompt layer only offers these tools when the tenant sells, but the
    # handler is the boundary: a direct call with no ordering config is refused
    # here, not just absent from the model's tool list.
    if not (ctx.ordering.get("capabilities") or {}).get("sell"):
        return _error("ordering_disabled")
    if name == "confirm_order":
        assert isinstance(args, ConfirmOrderArgs)
        return await confirm_order(ctx, args, last_customer_message=last_customer_message)
    handler = _HANDLERS.get(name)
    if handler is None:
        return _error("unknown_tool")
    return await handler(ctx, args)

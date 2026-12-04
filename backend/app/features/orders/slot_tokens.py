"""32 slice F: opaque, server-signed handles for a bookable slot.

``check_availability`` mints one token per candidate and the order tools accept
only a token, never a timestamp. A token carries the tenant, the conversation,
the offering, the slot's start and end, and an expiry; the signature is
HMAC-SHA256 over the base64url payload. A model can echo a token the server
produced, but it cannot invent or edit a committed time - tampering breaks the
signature, an expired token is refused by the clock, and a token minted for one
conversation or offering does not authorise another.

The secret is ``SLOT_TOKEN_SECRET``; the development default exists so local
runs and tests work, and production must set its own (see the ticket's
residuals).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from app.shared.config import get_settings

_DEFAULT_TTL_MINUTES = 15


class SlotTokenError(Exception):
    """The token is missing, malformed, tampered with, from another tenant, or
    past its expiry. ``code`` is the stable reason the tool returns."""

    def __init__(self, code: str = "slot_expired") -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Slot:
    """A verified token's contents: one tenant- and conversation-owned window
    for one offering."""

    tenant_id: UUID
    conversation_id: UUID
    offering_id: UUID
    starts_at: datetime
    ends_at: datetime
    expires_at: datetime


def _secret() -> bytes:
    return get_settings().slot_token_secret.encode("utf-8")


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _sign(body: str) -> str:
    digest = hmac.new(_secret(), body.encode("ascii"), hashlib.sha256).digest()
    return _b64encode(digest)


def _parse_instant(value: Any) -> datetime:
    if not isinstance(value, str):
        raise SlotTokenError()
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise SlotTokenError() from exc
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def sign_slot(
    *,
    tenant_id: UUID | str,
    conversation_id: UUID | str,
    offering_id: UUID | str,
    starts_at: datetime,
    ends_at: datetime,
    ttl_minutes: int = _DEFAULT_TTL_MINUTES,
    now: datetime | None = None,
) -> str:
    """Mint one token. TTL is the tenant's hold window, so a token dies with the
    hold it describes."""
    moment = now or datetime.now(UTC)
    minutes = max(int(ttl_minutes), 1)
    payload = {
        "tenant_id": str(tenant_id),
        "conversation_id": str(conversation_id),
        "offering_id": str(offering_id),
        "starts_at": starts_at.isoformat(),
        "ends_at": ends_at.isoformat(),
        "exp": int((moment + timedelta(minutes=minutes)).timestamp()),
    }
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return f"{body}.{_sign(body)}"


def verify_slot(
    token: str,
    *,
    tenant_id: UUID | str,
    conversation_id: UUID | str,
    now: datetime | None = None,
) -> Slot:
    """Verify one token and return its window, or raise ``SlotTokenError``.

    Both the tenant and the conversation are checked: a token is an offer to
    this conversation, not a bearer credential another customer can reuse.
    """
    if not isinstance(token, str) or token.count(".") != 1:
        raise SlotTokenError()
    body, signature = token.split(".", 1)
    if not hmac.compare_digest(_sign(body), signature):
        raise SlotTokenError()

    try:
        payload = json.loads(_b64decode(body))
    except (ValueError, TypeError) as exc:
        raise SlotTokenError() from exc
    if not isinstance(payload, dict):
        raise SlotTokenError()
    if str(payload.get("tenant_id")) != str(tenant_id):
        raise SlotTokenError()
    if str(payload.get("conversation_id")) != str(conversation_id):
        raise SlotTokenError()

    moment = now or datetime.now(UTC)
    try:
        expires_at = datetime.fromtimestamp(float(payload["exp"]), tz=UTC)
    except (KeyError, TypeError, ValueError) as exc:
        raise SlotTokenError() from exc
    if moment >= expires_at:
        raise SlotTokenError("slot_expired")

    starts_at = _parse_instant(payload.get("starts_at"))
    ends_at = _parse_instant(payload.get("ends_at"))
    if starts_at >= ends_at:
        raise SlotTokenError()
    offering_id = _parse_uuid(payload.get("offering_id"))
    return Slot(
        tenant_id=UUID(str(payload["tenant_id"])),
        conversation_id=UUID(str(payload["conversation_id"])),
        offering_id=offering_id,
        starts_at=starts_at,
        ends_at=ends_at,
        expires_at=expires_at,
    )


def _parse_uuid(value: Any) -> UUID:
    if not isinstance(value, str):
        raise SlotTokenError()
    try:
        return UUID(value)
    except ValueError as exc:
        raise SlotTokenError() from exc

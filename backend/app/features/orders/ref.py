"""Customer-facing reference codes for orders and quotes.

The code is a base36 rendering of a UUID's integer value, prefixed with the
record family - ``O-`` for an order, ``Q-`` for a quote. It is never the UUID
itself: the customer reads it back over the phone or types it into the chat,
and a UUID is both unreadable and longer than it needs to be. Uniqueness is per
tenant (``orders(tenant_id, ref_code)``); the caller retries on the rare
collision.
"""

from __future__ import annotations

from uuid import uuid4

_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
MAX_ATTEMPTS = 3


def to_base36(value: int) -> str:
    if value < 0:
        raise ValueError("base36 value must be non-negative")
    if value == 0:
        return "0"
    digits: list[str] = []
    while value:
        value, remainder = divmod(value, 36)
        digits.append(_ALPHABET[remainder])
    return "".join(reversed(digits))


def _code(prefix: str) -> str:
    return f"{prefix}-{to_base36(uuid4().int)}"


def order_ref() -> str:
    return _code("O")


def quote_ref() -> str:
    return _code("Q")

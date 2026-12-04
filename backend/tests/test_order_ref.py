"""Ticket 32 slice B: the customer-facing reference generator."""

from __future__ import annotations

from app.features.orders import ref


def test_to_base36_matches_known_values() -> None:
    assert [ref.to_base36(value) for value in (0, 35, 36, 1295, 1296)] == [
        "0",
        "Z",
        "10",
        "ZZ",
        "100",
    ]


def test_order_and_quote_prefixes_and_uniqueness() -> None:
    first_order = ref.order_ref()
    second_order = ref.order_ref()
    quote = ref.quote_ref()

    assert first_order.startswith("O-")
    assert second_order.startswith("O-")
    assert quote.startswith("Q-")
    assert first_order != second_order

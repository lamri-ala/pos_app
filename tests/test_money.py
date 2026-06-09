"""Tests for the money helpers (integer-cents handling)."""

from decimal import Decimal

import pytest

from utils.money import apply_percentage, format_money, from_cents, to_cents


def test_to_cents_rounding():
    assert to_cents("12.50") == 1250
    assert to_cents("0.1") == 10
    assert to_cents(19.99) == 1999
    assert to_cents("0.005") == 1  # ROUND_HALF_UP


def test_from_cents():
    assert from_cents(1250) == Decimal("12.50")
    assert from_cents(0) == Decimal("0.00")


def test_round_trip():
    for value in ("0.01", "1.00", "99.99", "1234.56"):
        assert from_cents(to_cents(value)) == Decimal(value)


def test_format_money():
    assert format_money(1250, "$") == "$12.50"
    assert format_money(100000, "€") == "€1,000.00"


def test_apply_percentage():
    assert apply_percentage(1000, 10) == 100
    assert apply_percentage(1999, 19) == 380  # 379.81 -> 380
    assert apply_percentage(0, 50) == 0


def test_invalid_money():
    with pytest.raises(ValueError):
        to_cents("abc")

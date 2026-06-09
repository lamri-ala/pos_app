"""Money helpers. Values are stored as INTEGER minor units (cents).

تتعامل هذه الدوال مع المبالغ المالية كأعداد صحيحة (سنتات) لتجنب أخطاء
التقريب الناتجة عن أرقام الفاصلة العائمة (float).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

_CENTS = Decimal("0.01")


def to_cents(value: str | float | int | Decimal) -> int:
    """Convert a human-entered amount (e.g. "12.50") to integer cents."""
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid money value: {value!r}")
    return int((dec * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def from_cents(cents: int) -> Decimal:
    """Convert integer cents back to a Decimal amount (e.g. 1250 -> 12.50)."""
    return (Decimal(int(cents)) / 100).quantize(_CENTS, rounding=ROUND_HALF_UP)


def format_money(cents: int, currency: str = "$") -> str:
    """Format integer cents as a currency string, e.g. "$12.50"."""
    amount = from_cents(cents)
    return f"{currency}{amount:,.2f}"


def apply_percentage(cents: int, percent: float | Decimal) -> int:
    """Return ``percent`` % of ``cents`` rounded to the nearest cent."""
    result = (Decimal(int(cents)) * Decimal(str(percent)) / Decimal("100"))
    return int(result.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

"""Fixed-point units.

Prices and sizes are stored as integers in micro units (1e-6), the same
six-decimal precision the CLOB uses for order amounts. Money that comes out of
fee formulas is handled as ``Decimal``.
"""

from __future__ import annotations

from decimal import Decimal

MICRO = 1_000_000
D_MICRO = Decimal(MICRO)


def to_u(value: str | int | float | Decimal) -> int:
    """Convert a decimal string such as ``"0.52"`` or ``"33343.4"`` to micro units."""
    if type(value) is str:  # the feed's plain "123.45": exact without Decimal (hot path)
        i, dot, f = value.partition(".")
        if i.isdigit() and i.isascii() and (not f or (f.isdigit() and f.isascii() and len(f) <= 6)):
            return int(i) * MICRO + (int(f.ljust(6, "0")) if f else 0)
    d = Decimal(str(value))
    return int((d * D_MICRO).to_integral_value())


def from_u(value_u: int) -> Decimal:
    return Decimal(value_u) / D_MICRO


def notional(price_u: int, size_u: int) -> Decimal:
    """price x size in pUSD."""
    return from_u(price_u) * from_u(size_u)

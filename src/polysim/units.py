"""Fixed-point units.

Prices and sizes are stored as integers in micro units (1e-6), the same
six-decimal precision the CLOB uses for order amounts. Money that comes out of
fee formulas is handled as ``Decimal``.
"""

from __future__ import annotations

from decimal import Decimal

MICRO = 1_000_000
D_MICRO = Decimal(MICRO)


_STR_U: dict[str, int] = {}  # the feed repeats the same price and size strings (a full book after every trade)
_STR_U_MAX = 200_000


def to_u(value: str | int | float | Decimal) -> int:
    """Convert a decimal string such as ``"0.52"`` or ``"33343.4"`` to micro units."""
    if type(value) is str:  # the feed's plain "123.45": exact without Decimal (hot path)
        u = _STR_U.get(value)
        if u is not None:
            return u
        i, dot, f = value.partition(".")
        if i.isdigit() and i.isascii() and (not f or (f.isdigit() and f.isascii() and len(f) <= 6)):
            u = int(i) * MICRO + (int(f.ljust(6, "0")) if f else 0)
        else:
            u = int((Decimal(value) * D_MICRO).to_integral_value())
        if len(_STR_U) >= _STR_U_MAX:
            _STR_U.clear()
        _STR_U[value] = u
        return u
    d = Decimal(str(value))
    return int((d * D_MICRO).to_integral_value())


def from_u(value_u: int) -> Decimal:
    return Decimal(value_u) / D_MICRO


def notional(price_u: int, size_u: int) -> Decimal:
    """price x size in pUSD."""
    return from_u(price_u) * from_u(size_u)

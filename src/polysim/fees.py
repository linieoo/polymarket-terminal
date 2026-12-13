"""Taker fees, maker fee-equivalents, weighted volume and rebate tiers."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from .config import FeeSchedule, Tier
from .units import from_u

FEE_QUANT = Decimal("0.00001")  # fees are rounded to 5 decimal places


def _price_term(price_u: int, exponent: int) -> Decimal:
    p = from_u(price_u)
    return (p * (Decimal(1) - p)) ** exponent


def taker_fee(size_u: int, price_u: int, schedule: FeeSchedule) -> Decimal:
    """Fee in pUSD for one fill: C x rate x (p(1-p))^exponent, rounded to 5 dp.

    The docs say "rounded to 5 decimal places" without a rounding mode; half-up
    is assumed. Anything below 0.00001 rounds to zero.
    """
    raw = from_u(size_u) * schedule.rate * _price_term(price_u, schedule.exponent)
    return raw.quantize(FEE_QUANT, rounding=ROUND_HALF_UP)


def fee_equivalent(size_u: int, price_u: int, schedule: FeeSchedule) -> Decimal:
    """The taker fee a maker fill generated (base for the maker rebate)."""
    return taker_fee(size_u, price_u, schedule)


def weighted_volume(size_u: int, price_u: int) -> Decimal:
    """wV = C x p x (1 - p). Same formula for the maker and taker programs."""
    return from_u(size_u) * _price_term(price_u, 1)


def tier_for(volume: Decimal, tiers: tuple[Tier, ...]) -> Tier:
    current = tiers[0]
    for tier in tiers:
        if volume >= tier.min_weighted_volume:
            current = tier
    return current

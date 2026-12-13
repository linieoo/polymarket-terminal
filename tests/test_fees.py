from decimal import Decimal

from polysim.config import BTC_UPDOWN, MAKER_TIERS, TAKER_TIERS
from polysim.fees import taker_fee, tier_for, weighted_volume
from polysim.units import to_u


def fee(size, price):
    return taker_fee(to_u(size), to_u(price), BTC_UPDOWN.fee)


def test_fee_matches_official_table():
    # docs.polymarket.com/trading/fees.md, 100 shares at rate 0.05
    assert fee("100", "0.50") == Decimal("1.25000")
    assert fee("100", "0.30") == fee("100", "0.70") == Decimal("1.05000")
    assert fee("100", "0.10") == Decimal("0.45000")
    assert fee("100", "0.05") == Decimal("0.23750")  # table shows $0.24 rounded to cents
    assert fee("100", "0.99") == Decimal("0.04950")


def test_tiny_fee_rounds_to_zero():
    # 0.01 shares at 0.99 -> 0.0000049 -> rounds to 0
    assert fee("0.01", "0.99") == Decimal("0")


def test_weighted_volume_and_tiers():
    assert weighted_volume(to_u("1000"), to_u("0.40")) == Decimal("240")
    assert tier_for(Decimal("199999"), MAKER_TIERS).rate == 0
    assert tier_for(Decimal("200000"), MAKER_TIERS).rate == Decimal("0.03")
    assert tier_for(Decimal("12000000"), MAKER_TIERS).rate == Decimal("0.15")
    assert tier_for(Decimal("80000000"), TAKER_TIERS).name == "onyx"

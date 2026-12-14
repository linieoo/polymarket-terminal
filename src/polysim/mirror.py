"""One liquidity pool per binary market.

On NEX the two outcome books of a market are one book seen from two sides:
a bid for Up at p is the same resting order as an ask for Down at 1 - p, and
both price changes carry the same ``seq`` (docs: nex/market-feed-sequencing).
So two paper bots, one buying Up and one selling Down, compete for the same
real shares. Everything that tracks who took or queued for liquidity keys it
by the canonical level: the first outcome token of the market, with the
other token's levels mirrored onto it.
"""

from __future__ import annotations

from .events import ASK, BID
from .units import MICRO

Key = tuple[str, str, int]  # (asset, book side, price_u)


def flip(side: str) -> str:
    return ASK if side == BID else BID


class Canon:
    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self._primary: dict[str, str] = {}  # asset -> primary asset of its market
        self._sibling: dict[str, str] = {}

    def register(self, assets: tuple[str, ...]) -> None:
        if len(assets) != 2:
            return  # only binary markets are mirrored
        a, b = assets
        self._primary[a] = a
        self._primary[b] = a
        self._sibling[a] = b
        self._sibling[b] = a

    def primary(self, asset: str) -> str:
        """The market's first token (the asset itself when not registered)."""
        return self._primary.get(asset, asset)

    def sibling(self, asset: str) -> str | None:
        return self._sibling.get(asset)

    def is_mirrored(self, asset: str) -> bool:
        return self.enabled and self._primary.get(asset, asset) != asset

    def key(self, asset: str, side: str, price_u: int) -> Key:
        if not self.is_mirrored(asset):
            return (asset, side, price_u)
        return (self._primary[asset], flip(side), MICRO - price_u)

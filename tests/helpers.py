"""Small builders for synthetic feed scenarios."""

from __future__ import annotations

import itertools

from polysim.config import SimSettings
from polysim.engine import SimExchange
from polysim.events import ASK, BID, BookSnapshot, LevelUpdate, MarketResolved, TradePrint
from polysim.latency import LatencyModel
from polysim.telemetry import MemorySink
from polysim.units import to_u

UP = "up-token"
DOWN = "down-token"

_ingest = itertools.count(1)


def exchange(leg_ms: int = 50, **settings) -> SimExchange:
    s = SimSettings(**settings)
    ex = SimExchange(settings=s, latency=LatencyModel(fixed_ms=leg_ms), sink=MemorySink())
    ex.register_market("cond-1", (UP, DOWN))
    return ex


def snapshot(ts: int, bids=(), asks=(), asset: str = UP) -> BookSnapshot:
    return BookSnapshot(asset=asset, ts=ts, ingest=next(_ingest),
                        bids=[(to_u(p), to_u(s)) for p, s in bids],
                        asks=[(to_u(p), to_u(s)) for p, s in asks])


def level(ts: int, side: str, price: str, size: str, asset: str = UP) -> LevelUpdate:
    return LevelUpdate(asset=asset, ts=ts, ingest=next(_ingest), side=side, price_u=to_u(price), size_u=to_u(size))


def trade(ts: int, price: str, size: str, side: str = "BUY", asset: str = UP) -> TradePrint:
    return TradePrint(asset=asset, ts=ts, ingest=next(_ingest), price_u=to_u(price), size_u=to_u(size), side=side)


def tick(ts: int, asset: str = UP) -> LevelUpdate:
    """A harmless update on a far-away level that only moves the clock."""
    return LevelUpdate(asset=asset, ts=ts, ingest=next(_ingest), side=BID, price_u=to_u("0.01"), size_u=to_u(str(1000 + ts % 997)))


def resolved(ts: int, winner: str = UP) -> MarketResolved:
    return MarketResolved(asset=winner, ts=ts, ingest=next(_ingest), winning_asset=winner)


class Says:
    """Stands for a ``GuardFile``: whether the exchange is open is what a test says."""

    def __init__(self, said: str = "") -> None:
        self.said = said

    def why(self) -> str:
        return self.said


__all__ = ["Says", "ASK", "BID", "UP", "DOWN", "exchange", "snapshot", "level", "trade", "tick", "resolved"]

"""Turn raw market-channel messages into simulator events, and read archives.

Message formats follow the Market Channel AsyncAPI reference
(docs.polymarket.com/api-reference/wss/market.md, read 13 Dec 2026) and the
NEX sequencing page (docs.polymarket.com/nex/market-feed-sequencing.md):

- ``book``: full aggregated book for one asset. Sent on subscribe and, on NEX,
  after every trade. ``epoch``/``seq`` from 14 Dec 2026; the subscribe
  snapshot is unsequenced.
- ``price_change``: ``price_changes[]`` entries, each the new total size of one
  level (0 removes it). Entries carry ``epoch``/``seq`` from 14 Dec 2026.
- ``last_trade_price``: one trade, ``side`` from the taker's perspective.
- ``tick_size_change``, and with ``custom_feature_enabled``: ``best_bid_ask``,
  ``new_market``, ``market_resolved``.

All prices and sizes are decimal strings; timestamps are ms strings.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from .fastjson import loads as _loads
from .events import (ASK, BID, BookSnapshot, FeedEvent, LevelUpdate, MarketResolved, TickSizeChange,
                     TradePrint)
from .units import to_u


def _levels(rows) -> list[tuple[int, int]]:
    return [(to_u(r["price"]), to_u(r["size"])) for r in rows or []]


def _side(s: str) -> str:
    return BID if s.upper() == "BUY" else ASK


def parse_message(msg: dict, recv_ns: int = 0, ingest: int = 0) -> list[FeedEvent]:
    et = msg.get("event_type")
    ts = int(msg.get("timestamp") or 0)
    if et == "book":
        return [BookSnapshot(asset=msg["asset_id"], ts=ts, recv_ns=recv_ns, ingest=ingest,
                             bids=_levels(msg.get("bids")), asks=_levels(msg.get("asks")),
                             epoch=msg.get("epoch") or None, seq=msg.get("seq"),
                             tick_u=to_u(msg["tick_size"]) if msg.get("tick_size") else 0)]
    if et == "price_change":
        out: list[FeedEvent] = []
        for e in msg.get("price_changes") or []:
            out.append(LevelUpdate(asset=e["asset_id"], ts=ts, recv_ns=recv_ns, ingest=ingest,
                                   side=_side(e["side"]), price_u=to_u(e["price"]), size_u=to_u(e["size"]),
                                   epoch=e.get("epoch") or None, seq=e.get("seq")))
        return out
    if et == "last_trade_price":
        return [TradePrint(asset=msg["asset_id"], ts=ts, recv_ns=recv_ns, ingest=ingest,
                           price_u=to_u(msg["price"]), size_u=to_u(msg["size"]), side=msg.get("side", ""))]
    if et == "tick_size_change":
        return [TickSizeChange(asset=msg["asset_id"], ts=ts, recv_ns=recv_ns, ingest=ingest,
                               new_tick_u=to_u(msg["new_tick_size"]))]
    if et == "market_resolved":
        w = msg["winning_asset_id"]
        return [MarketResolved(asset=w, ts=ts, recv_ns=recv_ns, ingest=ingest, winning_asset=w)]
    return []  # best_bid_ask, new_market and unknown types stay in the raw archive only


def parse_raw(text: str, recv_ns: int = 0, ingest: int = 0) -> list[FeedEvent]:
    """One websocket frame. Frames can hold one message or a JSON array."""
    if not text or text in ("PONG", "PING"):
        return []
    return parse_data(_loads(text), recv_ns, ingest)


def parse_data(data, recv_ns: int = 0, ingest: int = 0) -> list[FeedEvent]:
    """One frame's parsed JSON (a message or an array of them)."""
    msgs = data if isinstance(data, list) else [data]
    out: list[FeedEvent] = []
    for m in msgs:
        if isinstance(m, dict):
            out.extend(parse_message(m, recv_ns, ingest))
    return out


def read_records(paths: list[Path] | list[str]) -> Iterator[dict]:
    """Every line of recorder archives (JSONL, optionally .gz, or packed
    ``.pack.zst``), in file order: frames and control lines (``ctl``). Frames
    from JSONL carry the text (``raw``), packed ones the parsed frame
    (``data``): use ``frame_data``. A file cut off by a crash (truncated
    gzip, half-written last line) is read up to the damage."""
    import gzip
    import zlib

    for p in sorted(Path(x) for x in paths):
        if p.name.endswith(".pack.zst"):
            from .pack import read_pack

            yield from read_pack(p)
            continue
        opener = gzip.open if str(p).endswith(".gz") else open
        with opener(p, "rt", encoding="utf-8") as fh:
            try:
                for line in fh:
                    try:
                        yield _loads(line)
                    except ValueError:
                        continue  # half-written line
            except (EOFError, zlib.error, gzip.BadGzipFile):
                continue


def is_frame(rec: dict) -> bool:
    """A websocket frame of the market feed (not a control line or a price)."""
    return ("raw" in rec or "data" in rec) and "src" not in rec


def frame_data(rec: dict):
    """The parsed frame of an archive record: a message dict or a list of
    them. None for control lines, PING/PONG and text that is not JSON."""
    if "data" in rec:
        return rec["data"]
    raw = rec.get("raw")
    if not raw or raw in ("PING", "PONG"):
        return None
    try:
        return _loads(raw)
    except ValueError:
        return None


def read_archive(paths: list[Path] | list[str]) -> Iterator[FeedEvent]:
    """Feed events from recorder archives. ``ingest`` is renumbered in read
    order (the recorded counter restarts with every recorder run)."""
    n = 0
    for rec in read_records(paths):
        if not is_frame(rec):
            continue  # control line
        n += 1
        data = frame_data(rec)
        if data is not None:
            yield from parse_data(data, rec.get("recv_ns", 0), n)


class SeqCursor:
    """Per-asset (epoch, seq) cursor following the documented sync rules.
    ``on_message`` returns the assets that need a resync."""

    def __init__(self) -> None:
        self.cur: dict[str, tuple[str, int]] = {}
        self.resyncing: set[str] = set()

    def on_message(self, msg: dict) -> set[str]:
        need: set[str] = set()
        et = msg.get("event_type")
        if et == "book":
            a = msg["asset_id"]
            ep, sq = msg.get("epoch") or "", msg.get("seq") or 0
            old = self.cur.get(a)
            if ep and old and old[0] == ep and sq < old[1]:
                return need  # stale book
            self.cur[a] = (ep, sq)
            self.resyncing.discard(a)
        elif et == "price_change":
            for e in msg.get("price_changes") or []:
                a = e["asset_id"]
                if a not in self.cur or a in self.resyncing:
                    continue
                ep, sq = e.get("epoch") or "", e.get("seq")
                cep, csq = self.cur[a]
                if not ep:
                    if cep:
                        need.add(a)
                    continue
                if not cep:
                    self.cur[a] = (ep, sq)
                elif ep != cep or sq > csq + 1:
                    need.add(a)
                elif sq == csq + 1:
                    self.cur[a] = (ep, sq)
        for a in need:
            self.resyncing.add(a)
        return need

    def forget(self) -> None:
        """On reconnect: clear all cursors."""
        self.cur.clear()
        self.resyncing.clear()

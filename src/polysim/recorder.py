"""Record the raw Polymarket market feed for BTC Up/Down 5m and 15m.

Every websocket frame is written unchanged with two clocks, so replays can be
re-parsed later and the exchange-clock offset can be measured:

    {"recv_ns": <host UTC ns>, "mono_ns": <host monotonic ns>, "ingest": n, "conn": c, "raw": "<frame>"}

Control lines (subscribe, resync, reconnect, discovered markets) have a
"ctl" key instead of "raw". Files rotate every hour.

Run it on the machine that will run the bots (same network path):

    polysim-record --out data/raw --series 5m,15m

Docs used (13 Dec 2026): market channel at
wss://ws-subscriptions-clob.polymarket.com/ws/market, PING every 10 s,
dynamic subscribe/unsubscribe with {"operation": ...}, custom_feature_enabled
for market_resolved; NEX sequencing (resync = unsubscribe then subscribe).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .feed import SeqCursor

WS_URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"
GAMMA = "https://gamma-api.polymarket.com"
SERIES = {"5m": ("btc-updown-5m", 300), "15m": ("btc-updown-15m", 900)}
PING_S = 10
DISCOVER_S = 20
KEEP_AFTER_END_S = 600  # stay subscribed after the end to catch resolution

log = logging.getLogger("polysim.recorder")


@dataclass
class TrackedMarket:
    slug: str
    condition_id: str
    assets: tuple[str, ...]
    outcomes: tuple[str, ...]
    start_s: int
    end_s: int
    meta: dict


def market_from_gamma(m: dict, start_s: int, step_s: int) -> TrackedMarket:
    ids = m.get("clobTokenIds")
    ids = json.loads(ids) if isinstance(ids, str) else (ids or [])
    outs = m.get("outcomes")
    outs = json.loads(outs) if isinstance(outs, str) else (outs or [])
    return TrackedMarket(slug=m["slug"], condition_id=m.get("conditionId", ""), assets=tuple(ids),
                         outcomes=tuple(outs), start_s=start_s, end_s=start_s + step_s, meta=m)


def window_starts(now_s: float, step_s: int, ahead: int = 1) -> list[int]:
    cur = int(now_s) // step_s * step_s
    return [cur + i * step_s for i in range(ahead + 1)]


def fetch_market(slug: str, timeout: float = 10.0) -> dict | None:
    req = urllib.request.Request(f"{GAMMA}/markets?slug={slug}", headers={"User-Agent": "polysim-recorder"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode())
    return data[0] if data else None


class Archive:
    def __init__(self, out: Path) -> None:
        self.out = out
        self.out.mkdir(parents=True, exist_ok=True)
        self._hour = None
        self._fh = None
        self.ingest = 0

    def _file(self):
        hour = time.strftime("%Y%m%d-%H", time.gmtime())
        if hour != self._hour:
            if self._fh:
                self._fh.close()
            self._fh = open(self.out / f"market-{hour}.jsonl", "a", encoding="utf-8")
            self._hour = hour
        return self._fh

    def write(self, rec: dict) -> None:
        self.ingest += 1
        rec = {"recv_ns": time.time_ns(), "mono_ns": time.monotonic_ns(), "ingest": self.ingest, **rec}
        fh = self._file()
        fh.write(json.dumps(rec, separators=(",", ":")) + "\n")

    def flush(self) -> None:
        if self._fh:
            self._fh.flush()


class Recorder:
    def __init__(self, out: Path, series: list[str]) -> None:
        self.archive = Archive(out)
        self.series = series
        self.markets: dict[str, TrackedMarket] = {}  # slug -> market
        self.subscribed: set[str] = set()
        self.cursor = SeqCursor()
        self.conn = 0

    # ----------------------------------------------------------- discovery
    def discover(self) -> None:
        now = time.time()
        for name in self.series:
            prefix, step = SERIES[name]
            for start in window_starts(now, step, ahead=1):
                slug = f"{prefix}-{start}"
                if slug in self.markets:
                    continue
                try:
                    m = fetch_market(slug)
                except Exception as e:  # network errors are retried next round
                    log.warning("gamma %s: %s", slug, e)
                    continue
                if not m:
                    continue
                tm = market_from_gamma(m, start, step)
                self.markets[slug] = tm
                self.archive.write({"ctl": "market", "slug": slug, "market": m})
        for slug, tm in list(self.markets.items()):
            if now > tm.end_s + KEEP_AFTER_END_S:
                del self.markets[slug]

    def wanted_assets(self) -> set[str]:
        return {a for tm in self.markets.values() for a in tm.assets}

    # ----------------------------------------------------------- websocket
    async def _send(self, ws, payload: dict) -> None:
        await ws.send(json.dumps(payload))
        self.archive.write({"ctl": "sent", "conn": self.conn, "payload": payload})

    async def _sync_subscriptions(self, ws, first: bool = False) -> None:
        want = self.wanted_assets()
        add = sorted(want - self.subscribed)
        drop = sorted(self.subscribed - want)
        if first:
            await self._send(ws, {"assets_ids": add, "type": "market", "custom_feature_enabled": True})
        elif add:
            await self._send(ws, {"operation": "subscribe", "assets_ids": add, "custom_feature_enabled": True})
        if drop and not first:
            await self._send(ws, {"operation": "unsubscribe", "assets_ids": drop})
        self.subscribed = (self.subscribed | set(add)) - set(drop)

    async def _resync(self, ws, assets: set[str]) -> None:
        a = sorted(assets)
        self.archive.write({"ctl": "resync", "conn": self.conn, "assets": a})
        await self._send(ws, {"operation": "unsubscribe", "assets_ids": a})
        await self._send(ws, {"operation": "subscribe", "assets_ids": a, "custom_feature_enabled": True})

    async def _pinger(self, ws) -> None:
        while True:
            await asyncio.sleep(PING_S)
            await ws.send("PING")

    async def _discoverer(self, ws) -> None:
        while True:
            await asyncio.sleep(DISCOVER_S)
            await asyncio.to_thread(self.discover)
            await self._sync_subscriptions(ws)
            self.archive.flush()

    async def run_once(self) -> None:
        import websockets

        await asyncio.to_thread(self.discover)
        self.conn += 1
        self.cursor.forget()
        self.subscribed = set()
        async with websockets.connect(WS_URL, ping_interval=None, max_size=None) as ws:
            self.archive.write({"ctl": "connected", "conn": self.conn})
            await self._sync_subscriptions(ws, first=True)
            tasks = [asyncio.create_task(self._pinger(ws)), asyncio.create_task(self._discoverer(ws))]
            try:
                async for frame in ws:
                    text = frame if isinstance(frame, str) else frame.decode()
                    self.archive.write({"conn": self.conn, "raw": text})
                    if text in ("PONG", "PING"):
                        continue
                    try:
                        data = json.loads(text)
                    except ValueError:
                        continue
                    need: set[str] = set()
                    for m in data if isinstance(data, list) else [data]:
                        if isinstance(m, dict):
                            need |= self.cursor.on_message(m)
                    if need:
                        await self._resync(ws, need)
            finally:
                for t in tasks:
                    t.cancel()

    async def run(self) -> None:
        backoff = 1.0
        while True:
            started = time.monotonic()
            try:
                await self.run_once()
            except Exception as e:
                log.warning("connection %d ended: %s", self.conn, e)
            self.archive.write({"ctl": "disconnected", "conn": self.conn})
            self.archive.flush()
            backoff = 1.0 if time.monotonic() - started > 60 else min(backoff * 2, 30.0)
            await asyncio.sleep(backoff)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--series", default="5m,15m")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    rec = Recorder(Path(args.out), [s.strip() for s in args.series.split(",") if s.strip()])
    try:
        asyncio.run(rec.run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

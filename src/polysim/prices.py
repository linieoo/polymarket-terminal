"""Record public BTC/USD prices next to the market feed.

    polysim-record-prices --out data/prices --sources coinbase,binance

The markets resolve on the Chainlink BTC/USD 60-second TWAP. Polymarket's own
price stream (PolyBolt, ``price.crypto`` / ``price.crypto.twap``) needs CLOB
API credentials, and its Chainlink provider a Chainlink API key, so this
records two public exchange feeds that need no account, as close proxies:

- coinbase: wss://ws-feed.exchange.coinbase.com, channel ``ticker``, BTC-USD
  (one message per trade, with the trade time);
- binance: wss://data-stream.binance.vision/ws/btcusdt@aggTrade (Binance's
  market-data-only host; aggregated trades with the trade time).

Lines are ``{"recv_ns", "mono_ns", "run", "ingest", "src", "raw"}`` in hourly
``prices-YYYYMMDD-HH.jsonl.gz`` files (a few MB an hour). Replays merge them
with the market files by ``recv_ns`` and give bots ``PriceTick`` events.
Stop with ``pkill -TERM -f polysim-record-prices``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import signal
import time
from datetime import datetime
from pathlib import Path

from .events import PriceTick
from .recorder import Archive, take_lock

log = logging.getLogger("polysim.prices")

SOURCES = {
    "coinbase": ("wss://ws-feed.exchange.coinbase.com",
                 {"type": "subscribe", "product_ids": ["BTC-USD"], "channels": ["ticker"]}),
    "binance": ("wss://data-stream.binance.vision/ws/btcusdt@aggTrade", None),
}


def parse_price(src: str, raw: str, recv_ns: int = 0, ingest: int = 0) -> list[PriceTick]:
    try:
        m = json.loads(raw)
    except ValueError:
        return []
    if not isinstance(m, dict):
        return []
    if src == "coinbase" and m.get("type") == "ticker" and m.get("price") and m.get("time"):
        ts = int(datetime.fromisoformat(m["time"].replace("Z", "+00:00")).timestamp() * 1000)
        return [PriceTick(asset="btcusd", ts=ts, recv_ns=recv_ns, ingest=ingest, source=src,
                          price=m["price"], size=m.get("last_size", ""))]
    if src == "binance" and m.get("e") == "aggTrade":
        return [PriceTick(asset="btcusd", ts=int(m["T"]), recv_ns=recv_ns, ingest=ingest, source=src,
                          price=m["p"], size=m.get("q", ""))]
    return []


class PriceRecorder:
    def __init__(self, out: Path, sources: list[str], write_files: bool = True, on_tick=None) -> None:
        self.archive = Archive(out, prefix="prices", write_files=write_files)
        self.sources = sources
        self.on_tick = on_tick  # called on the event loop with each PriceTick (live paper)
        self.stop = asyncio.Event()
        self.counts: dict[str, int] = {s: 0 for s in sources}

    async def _source(self, name: str) -> None:
        import websockets

        url, sub = SOURCES[name]
        backoff = 1.0
        while True:
            started = time.monotonic()
            try:
                async with websockets.connect(url, max_size=None, ping_interval=20) as ws:
                    if sub:
                        await ws.send(json.dumps(sub))
                    self.archive.write({"ctl": "connected", "src": name})
                    async for frame in ws:
                        text = frame if isinstance(frame, str) else frame.decode()
                        recv_ns = time.time_ns()
                        self.archive.write({"src": name, "raw": text})
                        self.counts[name] += 1
                        if self.on_tick:
                            for t in parse_price(name, text, recv_ns):
                                self.on_tick(t)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.warning("%s ended: %s", name, e)
            self.archive.write({"ctl": "disconnected", "src": name})
            backoff = 1.0 if time.monotonic() - started > 60 else min(backoff * 2, 30.0)
            await asyncio.sleep(backoff)

    async def _status(self) -> None:
        while True:
            await asyncio.sleep(60)
            log.info("last 60s: %s | disk free %.1f GB", ", ".join(f"{k} {v}" for k, v in self.counts.items()),
                     self.archive.free_gb())
            self.counts = {k: 0 for k in self.counts}

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self.stop.set)
        tasks = [asyncio.create_task(self._source(s)) for s in self.sources] + [asyncio.create_task(self._status())]
        await self.stop.wait()
        for t in tasks:
            t.cancel()
        self.archive.write({"ctl": "stopped"})
        self.archive.close()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Record public BTC/USD prices (Coinbase, Binance)")
    ap.add_argument("--out", default="data/prices")
    ap.add_argument("--sources", default="coinbase,binance")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    out = Path(args.out)
    lock = take_lock(out)
    if lock is None:
        raise SystemExit(f"another price recorder is writing to {out}")
    sources = [s.strip() for s in args.sources.split(",") if s.strip() in SOURCES]
    asyncio.run(PriceRecorder(out, sources).run())


__all__ = ["PriceRecorder", "parse_price", "main"]

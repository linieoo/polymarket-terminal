"""Record the raw Polymarket market feed for BTC Up/Down 5m and 15m.

Every websocket frame is written unchanged with two clocks, so replays can be
re-parsed later and the exchange-clock offset can be measured:

    {"recv_ns": <host UTC ns>, "mono_ns": <host monotonic ns>, "ingest": n, "conn": c, "raw": "<frame>"}

Control lines (subscribe, resync, reconnect, discovered markets) have a
"ctl" key instead of "raw". Files rotate every hour (UTC); a finished hour is
gzipped (the live feed is roughly 1 GB an hour uncompressed).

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
import fcntl
import gzip
import json
import logging
import os
import shutil
import signal
import statistics
import threading
import time
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .feed import SeqCursor

WS_URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"
GAMMA = "https://gamma-api.polymarket.com"
SERIES = {"5m": ("btc-updown-5m", 300), "15m": ("btc-updown-15m", 900)}
PING_S = 10
DISCOVER_S = 20
STATUS_S = 60
MIN_FREE_GB = 3.0  # stop recording below this much free disk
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


def compress(path: Path) -> None:
    """Gzip a finished hourly file (about 10x smaller) and remove the original."""
    gz = path.with_name(path.name + ".gz")
    tmp = gz.with_name(gz.name + ".part")
    with open(path, "rb") as src, gzip.open(tmp, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst, 1 << 20)
    os.replace(tmp, gz)
    path.unlink()


class Archive:
    def __init__(self, out: Path, gzip_closed: bool = True) -> None:
        self.out = out
        self.out.mkdir(parents=True, exist_ok=True)
        self.gzip_closed = gzip_closed
        self._hour = None
        self._fh = None
        self._path: Path | None = None
        self.ingest = 0
        # Identifies this process's lines; "ingest" restarts at 1 in every run.
        self.run_id = f"{int(time.time())}-{os.getpid()}"

    def _compress_later(self, paths: list[Path]) -> None:
        if not (self.gzip_closed and paths):
            return

        def run() -> None:
            for p in paths:
                try:
                    compress(p)
                except Exception as e:
                    log.warning("could not gzip %s: %s", p, e)

        threading.Thread(target=run, daemon=False).start()

    def _file(self):
        hour = time.strftime("%Y%m%d-%H", time.gmtime())
        if hour != self._hour:
            done: list[Path] = []
            if self._fh:
                self._fh.close()
                done.append(self._path)
            self._path = self.out / f"market-{hour}.jsonl"
            if self._hour is None:  # first file: also pack hours left over from earlier runs
                done += [p for p in self.out.glob("market-*.jsonl") if p != self._path]
            self._fh = open(self._path, "a", encoding="utf-8")
            self._hour = hour
            self._compress_later(done)
        return self._fh

    def write(self, rec: dict) -> None:
        self.ingest += 1
        rec = {"recv_ns": time.time_ns(), "mono_ns": time.monotonic_ns(), "run": self.run_id, "ingest": self.ingest, **rec}
        fh = self._file()
        fh.write(json.dumps(rec, separators=(",", ":")) + "\n")

    def flush(self) -> None:
        if self._fh:
            self._fh.flush()

    def close(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None

    def free_gb(self) -> float:
        return shutil.disk_usage(self.out).free / 1e9


def take_lock(out: Path):
    """Only one recorder may write to a folder; two would interleave lines."""
    out.mkdir(parents=True, exist_ok=True)
    fh = open(out / ".recorder.lock", "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    fh.write(str(os.getpid()))
    fh.flush()
    return fh


class Recorder:
    def __init__(self, out: Path, series: list[str], gzip_closed: bool = True) -> None:
        self.archive = Archive(out, gzip_closed)
        self.series = series
        self.markets: dict[str, TrackedMarket] = {}  # slug -> market
        self.subscribed: set[str] = set()
        self.cursor = SeqCursor()
        self.conn = 0
        self.counts: Counter[str] = Counter()  # since the last status line
        self.lags_ms: list[float] = []
        self.total_frames = 0
        self.stop = asyncio.Event()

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

    def _status_line(self) -> str:
        c = self.counts
        lag = f"{statistics.median(self.lags_ms):.0f} ms" if self.lags_ms else "n/a"
        names = ", ".join(sorted(tm.slug for tm in self.markets.values())) or "none"
        line = (f"conn {self.conn} | {len(self.subscribed)} tokens | last {STATUS_S}s: {c['frames']} frames, "
                f"{c['book']} books, {c['price_change']} level changes, {c['last_trade_price']} trades, "
                f"{c['resync']} resyncs | feed lag (host clock - exchange ts) median {lag} | "
                f"total frames {self.total_frames} | disk free {self.archive.free_gb():.1f} GB | markets: {names}")
        self.counts = Counter()
        self.lags_ms = []
        return line

    async def _status(self) -> None:
        while True:
            await asyncio.sleep(STATUS_S)
            log.info(self._status_line())
            if self.archive.free_gb() < MIN_FREE_GB:
                log.error("less than %.0f GB of disk left: stopping the recorder", MIN_FREE_GB)
                self.archive.write({"ctl": "stopped", "reason": "disk"})
                self.stop.set()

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
            log.info("connected (conn %d), recording %d tokens in %d markets to %s", self.conn,
                     len(self.subscribed), len(self.markets), self.archive.out)
            tasks = [asyncio.create_task(self._pinger(ws)), asyncio.create_task(self._discoverer(ws)),
                     asyncio.create_task(self._status())]
            try:
                async for frame in ws:
                    text = frame if isinstance(frame, str) else frame.decode()
                    self.archive.write({"conn": self.conn, "raw": text})
                    self.total_frames += 1
                    self.counts["frames"] += 1
                    if text in ("PONG", "PING"):
                        continue
                    try:
                        data = json.loads(text)
                    except ValueError:
                        continue
                    need: set[str] = set()
                    now_ms = time.time_ns() / 1e6
                    for m in data if isinstance(data, list) else [data]:
                        if isinstance(m, dict):
                            self.counts[m.get("event_type", "?")] += 1
                            ts = m.get("timestamp")
                            if ts and m.get("event_type") in ("price_change", "last_trade_price"):
                                self.lags_ms.append(now_ms - int(ts))
                            need |= self.cursor.on_message(m)
                    if need:
                        self.counts["resync"] += len(need)
                        await self._resync(ws, need)
            finally:
                for t in tasks:
                    t.cancel()

    async def _run_forever(self) -> None:
        backoff = 1.0
        while True:
            started = time.monotonic()
            try:
                await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.warning("connection %d ended: %s", self.conn, e)
            self.archive.write({"ctl": "disconnected", "conn": self.conn})
            self.archive.flush()
            backoff = 1.0 if time.monotonic() - started > 60 else min(backoff * 2, 30.0)
            await asyncio.sleep(backoff)

    async def run(self) -> None:
        """Record until SIGINT/SIGTERM (or low disk), then close the file cleanly.
        Handlers are installed explicitly because a background job started
        with ``nohup ... &`` ignores SIGINT."""
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self.stop.set)
        task = asyncio.create_task(self._run_forever())
        await self.stop.wait()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        self.archive.write({"ctl": "stopped"})
        self.archive.close()
        log.info("recorder stopped, file closed")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--series", default="5m,15m")
    ap.add_argument("--no-gzip", action="store_true", help="keep finished hourly files uncompressed")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    out = Path(args.out)
    lock = take_lock(out)
    if lock is None:
        raise SystemExit(f"another recorder is already writing to {out}; stop it with: pkill -TERM -f polysim-record")
    rec = Recorder(out, [s.strip() for s in args.series.split(",") if s.strip()], gzip_closed=not args.no_gzip)
    asyncio.run(rec.run())


if __name__ == "__main__":
    main()

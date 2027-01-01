"""Record the raw Polymarket market feed for BTC Up/Down windows (5m and 15m; also 1h and 4h).

Every websocket frame is written unchanged with two clocks, so replays can be
re-parsed later and the exchange-clock offset can be measured:

    {"recv_ns": <host UTC ns>, "mono_ns": <host monotonic ns>, "ingest": n, "conn": c, "raw": "<frame>"}

Control lines (subscribe, resync, reconnect, discovered markets) have a
"ctl" key instead of "raw". Files rotate every hour (UTC) and are written
gzipped as they go (the live feed is about 2 GB an hour uncompressed, about
230 MB gzipped). A writer thread does all disk work so the socket is always
read promptly.

It hears every Bitcoin window, so it is also the one that notices when nobody
can trade on Polymarket any more: how things stand, the exchange's own
announcements and the last stops go to ``--exchange`` every two seconds, for
the programs that don't hear the windows (``guard``).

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
import queue
import shutil
import signal
import statistics
import threading
import time
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .fastjson import loads as _loads
from .feed import SeqCursor
from .guard import EXCHANGE, Guard, Watch
from .windows import SERIES, window_starts

WS_URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"
GAMMA = "https://gamma-api.polymarket.com"
PING_S = 10
DISCOVER_S = 20
STATUS_S = 60
WATCH_S, ASK_S = 2.0, 60.0  # how often the state of the exchange is written down, and its status page asked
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


def fetch_market(slug: str, timeout: float = 10.0, closed: bool = False) -> dict | None:
    """The Gamma market for ``slug``. Gamma leaves closed markets out unless
    asked (``closed=true``, checked 14 Dec), which a window that just ended
    already is."""
    url = f"{GAMMA}/markets?slug={slug}" + ("&closed=true" if closed else "")
    req = urllib.request.Request(url, headers={"User-Agent": "polysim-recorder"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode())
    return data[0] if data else None


def compress(path: Path) -> Path:
    """Gzip a finished plain file (about 9x smaller) and remove the original.
    Never overwrites: if the hour already has a .gz (a newer run writing it),
    the packed file gets a "-0", "-1" ... suffix that sorts before it."""
    gz = path.with_name(path.name + ".gz")
    i = 0
    while gz.exists():
        gz = path.with_name(f"{path.stem}-{i}{path.suffix}.gz")
        i += 1
    tmp = gz.with_name(gz.name + ".part")
    with open(path, "rb") as src, gzip.open(tmp, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst, 1 << 20)
    os.replace(tmp, gz)
    path.unlink()
    return gz


class Archive:
    """Writes records on its own thread so disk and compression never hold up
    reading the socket (the exchange drops slow readers with close code 1013).

    Files are written gzipped as they go (``market-YYYYMMDD-HH.jsonl.gz``,
    UTC hour) and flushed about once a second, so a crash loses at most the
    last second. A restart in the same hour appends a new gzip member, which
    gzip readers handle.
    """

    _STOP = object()

    def __init__(self, out: Path, gzip_live: bool = True, on_frame=None, write_files: bool = True,
                 prefix: str = "market") -> None:
        self.out = out
        self.prefix = prefix
        self.out.mkdir(parents=True, exist_ok=True)
        self.gzip_live = gzip_live
        self.write_files = write_files  # False: only call on_frame (paper runs that don't record)
        self.on_frame = on_frame  # called on the writer thread with (text, recv_ns)
        self._hour = None
        self._fh = None
        self._path: Path | None = None
        self.ingest = 0
        # Identifies this process's lines; "ingest" restarts at 1 in every run.
        self.run_id = f"{int(time.time())}-{os.getpid()}"
        self._q: queue.SimpleQueue = queue.SimpleQueue()
        self._last_flush = time.monotonic()
        self._thread = threading.Thread(target=self._loop, name="archive-writer", daemon=True)
        self._thread.start()

    # ---------------------------------------------------------- any thread
    def write(self, rec: dict) -> None:
        self._q.put((time.time_ns(), time.monotonic_ns(), rec))

    def frame(self, conn: int, text: str) -> None:
        self._q.put((time.time_ns(), time.monotonic_ns(), (conn, text)))

    def backlog(self) -> int:
        return self._q.qsize()

    def flush(self) -> None:
        pass  # the writer thread flushes about once a second

    def close(self) -> None:
        self._q.put(self._STOP)
        self._thread.join(timeout=30)

    def free_gb(self) -> float:
        return shutil.disk_usage(self.out).free / 1e9

    # ------------------------------------------------------- writer thread
    def _file(self, recv_ns: int):
        hour = time.strftime("%Y%m%d-%H", time.gmtime(recv_ns / 1e9))
        if hour != self._hour:
            if self._fh:
                self._fh.close()
            ext = ".jsonl.gz" if self.gzip_live else ".jsonl"
            first = self._hour is None
            self._path = self.out / f"{self.prefix}-{hour}{ext}"
            if self.gzip_live:
                self._fh = gzip.open(self._path, "at", encoding="utf-8", compresslevel=5)
            else:
                self._fh = open(self._path, "a", encoding="utf-8")
            self._hour = hour
            if first and self.gzip_live:  # pack plain hours left over from older versions
                left = [p for p in self.out.glob(f"{self.prefix}-*.jsonl")]
                if left:
                    threading.Thread(target=_compress_all, args=(left,), daemon=False).start()
        return self._fh

    def _loop(self) -> None:
        while True:
            item = self._q.get()
            if item is self._STOP:
                break
            recv_ns, mono_ns, body = item
            self.ingest += 1
            head = {"recv_ns": recv_ns, "mono_ns": mono_ns, "run": self.run_id, "ingest": self.ingest}
            if isinstance(body, tuple):
                conn, text = body
                head["conn"] = conn
                head["raw"] = text
            else:
                head.update(body)
            try:
                if self.write_files:
                    fh = self._file(recv_ns)
                    fh.write(json.dumps(head, separators=(",", ":")) + "\n")
                    now = time.monotonic()
                    if now - self._last_flush >= 1.0:
                        fh.flush()
                        self._last_flush = now
            except Exception as e:  # keep going; a full disk is caught by the guard
                log.error("archive write failed: %s", e)
            if isinstance(body, tuple) and self.on_frame:
                try:
                    self.on_frame(body[1], recv_ns)
                except Exception as e:
                    log.warning("frame hook: %s", e)
        if self._fh:
            self._fh.close()
            self._fh = None


def _compress_all(paths: list[Path]) -> None:
    for p in paths:
        try:
            compress(p)
        except Exception as e:
            log.warning("could not gzip %s: %s", p, e)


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
    def __init__(self, out: Path, series: list[str], gzip_live: bool = True, write_files: bool = True,
                 watch: Watch | None = None) -> None:
        self.watch = watch  # tells the other programs whether the exchange is open
        self.archive = Archive(out, gzip_live, on_frame=self._on_frame, write_files=write_files)
        self.loop: asyncio.AbstractEventLoop | None = None
        self.ws = None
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
            starts = window_starts(now, step, ahead=1)
            # after a restart, also the windows that ended recently: their resolution is still to come
            while starts[0] + KEEP_AFTER_END_S > now:  # the window before starts[0] ends at starts[0]
                starts.insert(0, starts[0] - step)
            for start in starts:
                slug = f"{prefix}-{start}"
                if slug in self.markets:
                    continue
                try:
                    m = fetch_market(slug)
                    if not m and start + step <= now:
                        m = fetch_market(slug, closed=True)
                except Exception as e:  # network errors are retried next round
                    log.warning("gamma %s: %s", slug, e)
                    continue
                if not m:
                    continue
                tm = market_from_gamma(m, start, step)
                self.markets[slug] = tm
                self.archive.write({"ctl": "market", "slug": slug, "market": m})
                self.on_market(slug, m)
        for slug, tm in list(self.markets.items()):
            if now > tm.end_s + KEEP_AFTER_END_S:
                del self.markets[slug]

    def on_market(self, slug: str, gamma: dict) -> None:
        """Hook for subclasses; called on the discovery thread."""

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

    def _on_frame(self, text: str, recv_ns: int) -> None:
        """Stats and sequence tracking, on the writer thread."""
        data = self._frame_data(text)
        if data is not None:
            self._frame_stats(data, recv_ns)

    def _frame_data(self, text: str):
        """Count the frame; its parsed JSON, or None (PING/PONG, not JSON)."""
        self.total_frames += 1
        self.counts["frames"] += 1
        if text in ("PONG", "PING"):
            return None
        try:
            return _loads(text)
        except ValueError:
            return None

    def _frame_stats(self, data, recv_ns: int) -> None:
        need: set[str] = set()
        now_ms = recv_ns / 1e6
        for m in data if isinstance(data, list) else [data]:
            if isinstance(m, dict):
                et = m.get("event_type", "?")
                self.counts[et] += 1
                ts = m.get("timestamp")
                if ts and et in ("price_change", "last_trade_price"):
                    self.lags_ms.append(now_ms - int(ts))
                    if self.watch is not None and et == "last_trade_price":
                        self.watch.guard.trade(int(ts))
                need |= self.cursor.on_message(m)
        if need and self.loop is not None and self.ws is not None:
            self.counts["resync"] += len(need)
            ws = self.ws
            self.loop.call_soon_threadsafe(lambda: asyncio.ensure_future(self._resync(ws, need)))

    def _status_line(self) -> str:
        c = self.counts
        lag = f"{statistics.median(self.lags_ms):.0f} ms" if self.lags_ms else "n/a"
        names = ", ".join(sorted(tm.slug for tm in self.markets.values())) or "none"
        line = (f"conn {self.conn} | {len(self.subscribed)} tokens | last {STATUS_S}s: {c['frames']} frames, "
                f"{c['book']} books, {c['price_change']} level changes, {c['last_trade_price']} trades, "
                f"{c['resync']} resyncs | feed lag (host clock - exchange ts) median {lag} | "
                f"write backlog {self.archive.backlog()} | "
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

    async def _watch_exchange(self) -> None:
        while True:
            try:
                await asyncio.to_thread(self.watch.write, int(time.time() * 1000))
            except Exception as e:  # noqa: BLE001 - whatever goes wrong here, the recording goes on
                log.warning("state of the exchange: %s", e)
            await asyncio.sleep(WATCH_S)

    async def _ask_status(self) -> None:
        while True:
            await asyncio.to_thread(self.watch.look)
            await asyncio.sleep(ASK_S)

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
        # A large receive queue lets the library keep draining the socket even
        # if this loop stalls for a moment.
        async with websockets.connect(WS_URL, ping_interval=None, max_size=None, max_queue=4096) as ws:
            self.archive.write({"ctl": "connected", "conn": self.conn})
            await self._sync_subscriptions(ws, first=True)
            log.info("connected (conn %d), recording %d tokens in %d markets to %s", self.conn,
                     len(self.subscribed), len(self.markets), self.archive.out)
            tasks = [asyncio.create_task(self._pinger(ws)), asyncio.create_task(self._discoverer(ws)),
                     asyncio.create_task(self._status())]
            self.ws = ws
            try:
                # Keep this loop minimal: everything else runs on the writer thread.
                async for frame in ws:
                    self.archive.frame(self.conn, frame if isinstance(frame, str) else frame.decode())
            finally:
                self.ws = None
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
            if self.watch is not None:
                self.watch.guard.cut(int(time.time() * 1000))
            backoff = 1.0 if time.monotonic() - started > 60 else min(backoff * 2, 30.0)
            await asyncio.sleep(backoff)

    async def run(self) -> None:
        """Record until SIGINT/SIGTERM (or low disk), then close the file cleanly.
        Handlers are installed explicitly because a background job started
        with ``nohup ... &`` ignores SIGINT."""
        loop = asyncio.get_running_loop()
        self.loop = loop
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self.stop.set)
        task = asyncio.create_task(self._run_forever())
        extra = [asyncio.create_task(t()) for t in (self._watch_exchange, self._ask_status)] if self.watch is not None else []
        await self.stop.wait()
        for t in [task, *extra]:
            t.cancel()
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
    ap.add_argument("--no-gzip", action="store_true", help="write plain .jsonl instead of .jsonl.gz")
    ap.add_argument("--exchange", default=EXCHANGE,
                    help="where to write every two seconds whether anybody can trade (needs the 5m windows; empty: nowhere)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    out = Path(args.out)
    lock = take_lock(out)
    if lock is None:
        raise SystemExit(f"another recorder is already writing to {out}; stop it with: pkill -TERM -f polysim-record")
    series = [s.strip() for s in args.series.split(",") if s.strip()]
    watch = Watch(Guard(), Path(args.exchange)) if args.exchange and "5m" in series else None
    rec = Recorder(out, series, gzip_live=not args.no_gzip, watch=watch)
    asyncio.run(rec.run())


if __name__ == "__main__":
    main()

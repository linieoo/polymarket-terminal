"""Record public BTC/USD prices next to the market feed.

    polysim-record-prices --out data/prices --sources coinbase,binance

The markets resolve on the Chainlink BTC/USD 60-second TWAP. Polymarket's own
price stream (PolyBolt, ``price.crypto`` / ``price.crypto.twap``) needs CLOB
API credentials, and its Chainlink provider a Chainlink API key, so this
records two public exchange feeds that need no account, as close proxies:

- coinbase: wss://ws-feed.exchange.coinbase.com, channel ``ticker``, BTC-USD
  (one message per trade, with the trade time);
- binance: wss://data-stream.binance.vision/ws/btcusdt@aggTrade (Binance's
  market-data-only host; aggregated trades with the trade time);
- gamma: not a stream but a poll of Polymarket's Gamma API
  (``/events?slug=``, past its CDN cache) for each window's official
  ``priceToBeat`` (the Chainlink TWAP at the start, out about 22 s in) and ``finalPrice``
  (the TWAP at the end, published with the resolution). Recording when they
  appeared lets replays hand them to bots at the same moment;
- gravia: Chainlink BTC/USD (spot and the 60 s TWAP the markets settle on)
  through Gravia's data API; needs a key (see ``chainlink.py``) and allows
  one stream per key.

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
import sys
import time
from datetime import datetime
from pathlib import Path

from .fastjson import loads as _loads
from .events import PriceTick, WindowInfo
from .recorder import Archive, GAMMA, take_lock
from .windows import SERIES, slug_window, window_start

log = logging.getLogger("polysim.prices")

SOURCES = {
    "coinbase": ("wss://ws-feed.exchange.coinbase.com",
                 {"type": "subscribe", "product_ids": ["BTC-USD"], "channels": ["ticker"]}),
    "binance": ("wss://data-stream.binance.vision/ws/btcusdt@aggTrade", None),
    "gamma": (GAMMA, None),  # polled, see GammaPoller
    "gravia": ("wss://data.gravia.trade/api/v1/streams/crypto-prices", None),  # Chainlink, needs a key
}
GAMMA_POLL_S = 2.0
GAMMA_GIVE_UP_S = 900  # stop asking for a window's final price this long after its end


def gamma_compact(ev: dict) -> dict:
    """The fields of a Gamma event that bots and reports use."""
    meta = ev.get("eventMetadata") or {}
    m = (ev.get("markets") or [{}])[0]
    return {"slug": ev.get("slug", ""), "priceToBeat": meta.get("priceToBeat"), "finalPrice": meta.get("finalPrice"),
            "closed": bool(ev.get("closed")), "outcomePrices": m.get("outcomePrices"),
            "closedTime": m.get("closedTime"), "resolutionStatus": m.get("resolutionStatus"),
            "start": ev.get("startTime") or m.get("eventStartTime"), "end": ev.get("endDate")}


def fetch_event(slug: str, timeout: float = 10.0) -> dict | None:
    import urllib.request

    # The plain URL is served from a CDN cache (max-age 300 s, measured 14 Dec: price to beat
    # visible 212 s into a window instead of 22 s); a unique parameter asks for a fresh copy.
    url = f"{GAMMA}/events?slug={slug}&_={time.time_ns() // 1_000_000}"
    req = urllib.request.Request(url, headers={"User-Agent": "polysim-recorder"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode())
    return data[0] if data else None


class GammaPoller:
    """Polls each running window until its price to beat is out, and each
    ended window until its final price is out; records every change."""

    def __init__(self, series: list[str] | None = None, every_s: float = GAMMA_POLL_S, fetch=fetch_event) -> None:
        self.series = [SERIES[s] for s in (series or list(SERIES))]
        self.every_s = every_s
        self.fetch = fetch
        self.seen: dict[str, dict] = {}  # slug -> last compact record

    def wanted(self, now_s: float) -> list[str]:
        out = []
        for prefix, step in self.series:
            cur = window_start(now_s, step)
            for start in range(cur - step * (1 + GAMMA_GIVE_UP_S // step), cur + 1, step):
                slug = f"{prefix}-{start}"
                last = self.seen.get(slug) or {}
                if start == cur:
                    if now_s >= start + 1 and last.get("priceToBeat") is None:
                        out.append(slug)
                elif now_s < start + step + GAMMA_GIVE_UP_S and \
                        (last.get("finalPrice") is None or last.get("priceToBeat") is None):
                    out.append(slug)
        return out

    def poll_once(self, now_s: float) -> list[dict]:
        """Fetch what is still missing; returns the records that changed."""
        changed = []
        for slug in self.wanted(now_s):
            try:
                ev = self.fetch(slug)
            except Exception as e:  # retried next round
                log.warning("gamma %s: %s", slug, e)
                continue
            if not ev:
                continue
            c = gamma_compact(ev)
            if c != self.seen.get(slug):
                self.seen[slug] = c
                changed.append(c)
        for slug in [s for s in self.seen if sum(slug_window(s) or (0, 0)) < now_s - 2 * GAMMA_GIVE_UP_S]:
            del self.seen[slug]
        return changed


def parse_price(src: str, raw: str, recv_ns: int = 0, ingest: int = 0) -> list[PriceTick]:
    try:
        m = _loads(raw)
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
    if src == "gravia":
        from .chainlink import parse_gravia
        return parse_gravia(raw, recv_ns, ingest)
    if src == "chainlink_csv":
        from .chainlink import parse_history
        return parse_history(raw, recv_ns, ingest)
    if src == "gamma" and m.get("slug"):
        def num(x):
            return "" if x is None else repr(float(x))
        return [WindowInfo(asset=m["slug"], ts=recv_ns // 1_000_000, recv_ns=recv_ns, ingest=ingest,
                           price_to_beat=num(m.get("priceToBeat")), final_price=num(m.get("finalPrice")),
                           closed=bool(m.get("closed")), backfill=bool(m.get("backfill")))]
    return []


class PriceRecorder:
    def __init__(self, out: Path, sources: list[str], write_files: bool = True, on_tick=None,
                 poller: GammaPoller | None = None, relay: str | None = None) -> None:
        self.archive = Archive(out, prefix="prices", write_files=write_files)
        self.sources = sources
        self.on_tick = on_tick  # called on the event loop with each PriceTick / WindowInfo (live paper)
        self.poller = poller or GammaPoller()
        self.stop = asyncio.Event()
        self.counts: dict[str, int] = {s: 0 for s in sources}
        # relay: "host:port" to also send every record as a UDP datagram, so that
        # live paper runs share this recorder's feeds (Gravia allows one connection per key)
        self.relay_addr = None
        self._relay_sock = None
        self._relay_n = 0
        if relay:
            import socket

            host, _, port = relay.rpartition(":")
            self.relay_addr = (host or "127.0.0.1", int(port))
            self._relay_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._relay_sock.setblocking(False)

    def _out(self, src: str, text: str, recv_ns: int) -> None:
        """One received record: to the file, the relay and the live-paper hook."""
        self.archive.write({"src": src, "raw": text})
        self.counts[src] = self.counts.get(src, 0) + 1
        if self._relay_sock is not None:
            self._relay_n += 1  # numbered, so the listener can count what the socket dropped
            data = json.dumps({"src": src, "raw": text, "recv_ns": recv_ns, "n": self._relay_n},
                              separators=(",", ":")).encode()
            if len(data) < 60_000:
                try:
                    self._relay_sock.sendto(data, self.relay_addr)
                except OSError:
                    pass  # nobody listening, or the buffer is full: the file has it
        if self.on_tick:
            for t in parse_price(src, text, recv_ns):
                self.on_tick(t)

    async def _gamma(self) -> None:
        while True:
            changed = await asyncio.to_thread(self.poller.poll_once, time.time())
            for c in changed:
                text = json.dumps(c, separators=(",", ":"))
                self._out("gamma", text, time.time_ns())
            await asyncio.sleep(self.poller.every_s)

    async def _gravia(self) -> None:
        """Chainlink spot and 60 s TWAP through Gravia's stream (see chainlink.py)."""
        import websockets

        from .chainlink import STREAM, connect_kwargs, gravia_key, keep_frame, subscribe_message

        key = gravia_key()
        if not key:
            log.warning("gravia: no API key (GRAVIA_API_KEY or ~/.polysim.env); source off")
            return
        backoff = 2.0
        while True:
            started = time.monotonic()
            try:
                async with websockets.connect(STREAM, max_size=None, ping_interval=20, **connect_kwargs(key)) as ws:
                    await ws.send(subscribe_message("btc"))
                    self.archive.write({"ctl": "connected", "src": "gravia"})
                    async for frame in ws:
                        text = frame if isinstance(frame, str) else frame.decode()
                        if not keep_frame(text):
                            continue
                        recv_ns = time.time_ns()
                        if '"type":"error"' in text.replace(" ", ""):
                            log.warning("gravia: %s", text[:300])
                        self._out("gravia", text, recv_ns)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # 429 stream_limit_reached, 503 stale upstream, network
                log.warning("gravia ended: %s", e)
            self.archive.write({"ctl": "disconnected", "src": "gravia"})
            backoff = 2.0 if time.monotonic() - started > 60 else min(backoff * 2, 60.0)
            await asyncio.sleep(backoff)

    async def _source(self, name: str) -> None:
        if name == "gamma":
            return await self._gamma()
        if name == "gravia":
            return await self._gravia()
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
                        self._out(name, text, time.time_ns())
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
    ap = argparse.ArgumentParser(description="Record public BTC/USD prices (Coinbase, Binance) and the "
                                             "official window prices (Gamma)")
    ap.add_argument("--out", default="data/prices")
    ap.add_argument("--sources", default="coinbase,binance,gamma,gravia")
    ap.add_argument("--relay", default=None, help="also send every record to this UDP host:port (for polysim-paper)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    out = Path(args.out)
    lock = take_lock(out)
    if lock is None:
        raise SystemExit(f"another price recorder is writing to {out}")
    sources = [s.strip() for s in args.sources.split(",") if s.strip() in SOURCES]
    asyncio.run(PriceRecorder(out, sources, relay=args.relay).run())


class RelayListener(asyncio.DatagramProtocol):
    """Receives a price recorder's ``--relay`` datagrams and hands each
    parsed PriceTick / WindowInfo to ``on_tick`` (on the event loop).

    The socket gets a large receive buffer: when the event loop is busy the
    kernel holds datagrams there, and drops them once it is full. ``lost``
    counts the gaps in the sender's numbers."""

    RCVBUF = 8 << 20

    def __init__(self, on_tick) -> None:
        self.on_tick = on_tick
        self.n = 0
        self.lost = 0
        self.last_n: int | None = None
        self.rcvbuf: int | None = None

    def connection_made(self, transport) -> None:
        import socket

        sock = transport.get_extra_info("socket")
        if sock is None:
            return
        # SO_RCVBUFFORCE (33 on Linux; Python may not name it) passes net.core.rmem_max with CAP_NET_ADMIN
        force = getattr(socket, "SO_RCVBUFFORCE", 33 if sys.platform.startswith("linux") else None)
        for opt in (force, socket.SO_RCVBUF):
            if opt is None:
                continue
            try:
                sock.setsockopt(socket.SOL_SOCKET, opt, self.RCVBUF)
                break
            except OSError:
                continue
        self.rcvbuf = sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)

    def datagram_received(self, data: bytes, addr) -> None:
        try:
            m = _loads(data)
            evs = parse_price(m["src"], m["raw"], int(m["recv_ns"]))
        except (ValueError, KeyError, TypeError):
            return
        self.n += 1
        k = m.get("n")
        if isinstance(k, int):
            if self.last_n is not None and k > self.last_n + 1:
                self.lost += k - self.last_n - 1
            self.last_n = k  # a smaller number: the recorder restarted
        for ev in evs:
            self.on_tick(ev)


async def listen_relay(addr: str, on_tick) -> asyncio.DatagramTransport:
    """Listen for a price recorder's relay; the transport's protocol
    (``transport.get_protocol()``) is the ``RelayListener`` with its counts."""
    host, _, port = addr.rpartition(":")
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(lambda: RelayListener(on_tick),
                                                       local_addr=(host or "127.0.0.1", int(port)))
    return transport


__all__ = ["GammaPoller", "PriceRecorder", "RelayListener", "fetch_event", "gamma_compact", "listen_relay",
           "parse_price", "main"]

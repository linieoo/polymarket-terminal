"""Chainlink BTC/USD through Gravia's data API (a third-party Polymarket tool).

The markets resolve on Chainlink's BTC/USD 60-second TWAP data stream.
Gravia relays Chainlink Data Streams:

- live: ``wss://data.gravia.trade/api/v1/streams/crypto-prices``, variants
  ``spot`` and ``twap_60s`` (one connection per key by default), recorded by
  ``polysim-record-prices --sources ...,gravia``;
- history: ``GET /api/v1/markets/crypto/ohlc`` returns every oracle price of
  up to 24 h as CSV (one request a minute per key), fetched by
  ``polysim-chainlink-history``.

The key is read from the ``GRAVIA_API_KEY`` environment variable or from a
``GRAVIA_API_KEY=...`` line in ``~/.polysim.env`` (outside the repository);
it is sent in the ``Authorization`` header and never written anywhere.

Ticks reach bots as ``PriceTick`` with source ``chainlink`` (spot) or
``chainlink_twap60`` (the 60 s TWAP itself).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import logging
import os
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .events import PriceTick

log = logging.getLogger("polysim.chainlink")

API = "https://data.gravia.trade"
STREAM = "wss://data.gravia.trade/api/v1/streams/crypto-prices?symbols=none"
VARIANTS = ("spot", "twap_60s")
ENV_FILE = Path.home() / ".polysim.env"


def gravia_key(env_file: Path | None = None) -> str | None:
    k = os.environ.get("GRAVIA_API_KEY", "").strip()
    if k:
        return k
    path = env_file or ENV_FILE
    try:
        for line in path.read_text().splitlines():
            line = line.strip()
            if line.startswith("GRAVIA_API_KEY="):
                return line.split("=", 1)[1].strip().strip("'\"") or None
    except OSError:
        return None
    return None


def source_name(variant: str) -> str:
    return {"spot": "chainlink", "twap_60s": "chainlink_twap60", "twap_30s": "chainlink_twap30"}.get(
        variant, "chainlink_" + variant)


def subscribe_message(symbol: str = "btc") -> str:
    return json.dumps({"action": "subscribe", "subscriptions": [{"symbol": symbol, "variant": v} for v in VARIANTS]})


def _price_items(m: dict) -> list[dict]:
    t = m.get("type")
    if t == "price":
        d = m.get("data")
        return [d] if isinstance(d, dict) else [m]
    if t in ("snapshot", "subscription_snapshot"):
        for key in ("prices", "data", "feeds", "snapshot"):
            v = m.get(key)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


def parse_gravia(raw: str, recv_ns: int = 0, ingest: int = 0) -> list[PriceTick]:
    """Price ticks from one stream frame (``price`` or snapshot messages)."""
    try:
        m = json.loads(raw)
    except ValueError:
        return []
    if not isinstance(m, dict):
        return []
    out = []
    for it in _price_items(m):
        if it.get("price") in (None, ""):
            continue
        sym = str(it.get("asset") or it.get("symbol") or "").lower()
        if not sym.startswith("btc"):
            continue
        variant = it.get("variant") or ("twap_60s" if "twap" in str(it.get("symbol", "")) else "spot")
        ts = it.get("observed_at_ms") or it.get("valid_from_ms") or recv_ns // 1_000_000
        out.append(PriceTick(asset="btcusd", ts=int(ts), recv_ns=recv_ns, ingest=ingest, source=source_name(variant),
                             price=str(it["price"]), size=""))
    return out


def parse_history(raw: str, recv_ns: int = 0, ingest: int = 0) -> list[PriceTick]:
    """One back-filled oracle price (a CSV row stored as JSON)."""
    try:
        m = json.loads(raw)
        return [PriceTick(asset="btcusd", ts=int(m["time"]) * 1000, recv_ns=recv_ns, ingest=ingest,
                          source=source_name(m["variant"]), price=str(m["price"]), size="")]
    except (ValueError, KeyError, TypeError):
        return []


def keep_frame(raw: str) -> bool:
    """Archive prices, snapshots and errors; skip heartbeats and the welcome (account details)."""
    try:
        t = json.loads(raw).get("type")
    except (ValueError, AttributeError):
        return False
    return t in ("price", "snapshot", "subscription_snapshot", "error", "subscribed")


def connect_kwargs(key: str) -> dict:
    import websockets

    major = int(str(getattr(websockets, "__version__", "14")).split(".")[0])
    hdr = {"Authorization": key}
    return {"additional_headers": hdr} if major >= 14 else {"extra_headers": hdr}


# ------------------------------------------------------------- history
def fetch_csv(key: str, variant: str, t0: int, t1: int, crypto: str = "BTC", timeout: float = 60.0) -> str:
    url = f"{API}/api/v1/markets/crypto/ohlc?crypto={crypto}&variant={variant}&from={t0}&to={t1}"
    req = urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "polysim"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode()


def history_lines(text: str, variant: str) -> list[dict]:
    """CSV rows -> price-recorder lines. A row is available a second after
    the later of its time and Gravia's receive time (both whole seconds)."""
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            t = int(row["time"])
            px = row.get("close") or row.get("open")
            got = int(row["received_at"]) if row.get("received_at") else t
        except (KeyError, ValueError):
            continue
        if not px:
            continue
        raw = json.dumps({"variant": variant, "time": t, "price": px, "received_at": got,
                          "data_source": row.get("data_source", "")}, separators=(",", ":"))
        out.append({"recv_ns": (max(t, got) + 1) * 1_000_000_000, "src": "chainlink_csv", "raw": raw})
    return out


def run_history(t0: int, t1: int, out: Path, key: str, variants=VARIANTS, fetch=fetch_csv,
                pause_s: float = 61.0) -> list[Path]:
    lines: list[dict] = []
    first = True
    for v in variants:
        for a in range(t0, t1, 86_400):
            if not first:
                time.sleep(pause_s)  # one request a minute per key
            first = False
            b = min(a + 86_400, t1)
            text = fetch(key, v, a, b)
            got = history_lines(text, v)
            log.info("%s %s..%s: %d prices", v, a, b, len(got))
            lines += got
    lines.sort(key=lambda r: (r["recv_ns"], r["raw"]))
    by_day: dict[str, list[dict]] = {}
    for i, rec in enumerate(lines):
        rec["ingest"] = i
        by_day.setdefault(time.strftime("%Y%m%d", time.gmtime(rec["recv_ns"] / 1e9)), []).append(rec)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for day, recs in by_day.items():
        path = out / f"chainlink-{day}.jsonl.gz"
        old = []
        if path.exists():
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                old = [json.loads(x) for x in fh if x.strip()]
        keep = {(r["recv_ns"], r["raw"]): r for r in old + recs}
        tmp = path.with_name(path.name + ".part")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            for r in sorted(keep.values(), key=lambda r: (r["recv_ns"], r["raw"])):
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        tmp.replace(path)
        written.append(path)
    return written


def _ts(s: str) -> int:
    s = s.strip().rstrip("Z")
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H", "%Y-%m-%d"):
        try:
            return int(datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).timestamp())
        except ValueError:
            continue
    raise SystemExit(f"bad time {s!r}: use YYYY-MM-DDTHH[:MM] (UTC)")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Fetch past Chainlink BTC/USD prices (spot and 60 s TWAP) from Gravia")
    ap.add_argument("--from", dest="t0", required=True, help="UTC, e.g. 2026-12-14T08")
    ap.add_argument("--to", dest="t1", required=True, help="UTC, exclusive")
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--out", default="data/chainlink")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    key = gravia_key()
    if not key:
        raise SystemExit(f"no Gravia key: set GRAVIA_API_KEY or put GRAVIA_API_KEY=... in {ENV_FILE}")
    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    for p in run_history(_ts(args.t0), _ts(args.t1), Path(args.out), key, variants):
        print(p)


__all__ = ["gravia_key", "history_lines", "keep_frame", "main", "parse_gravia", "parse_history", "run_history"]

"""Snapshot of every Polymarket market that pays liquidity rewards: terms, order book, a week of prices. Public data only, read-only, about 4 requests a second.

    nice -n 19 ~/polysim-venv/bin/python survey.py /root/rewards1222 [--histories 300]

Writes markets.json.gz (as the server sends it), books-1.jsonl.gz, books-2.jsonl.gz (at the end) and prices.jsonl.gz."""
import argparse
import gzip
import json
import time
import urllib.request
from pathlib import Path

from polysim.side import PRICES, get

CLOB = "https://clob.polymarket.com"


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"User-Agent": "polysim-side/1", "Content-Type": "application/json", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
        return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)


def reward_markets():
    out, cursor = [], None
    for _ in range(60):
        r = get(f"{CLOB}/rewards/markets/multi", {"page_size": 500} | ({"next_cursor": cursor} if cursor else {}))
        rows = r.get("data") if isinstance(r, dict) else r
        out += rows or []
        cursor = r.get("next_cursor") if isinstance(r, dict) else None
        if not rows or not cursor or cursor == "LTE=":
            break
        time.sleep(0.25)
    return out


def rate(m):
    """Dollars a day of all reward programs of a market that run today."""
    return sum(float(c.get("rate_per_day") or c.get("rewards_daily_rate") or 0) for c in m.get("rewards_config") or m.get("rewardsConfig") or [])


def tokens(m):
    return [str(t.get("token_id") or t.get("tokenId")) for t in m.get("tokens") or [] if t.get("token_id") or t.get("tokenId")]


def books(ms, path):
    ids = [t for m in ms for t in tokens(m)]
    with gzip.open(path, "wt") as fh:
        for i in range(0, len(ids), 100):
            try:
                got = post(f"{CLOB}/books", [{"token_id": t} for t in ids[i:i + 100]])
            except Exception as e:
                log("books", i, repr(e)[:200])
                continue
            for b in got:  # the 40 best levels: bids come worst first, asks too
                b["bids"], b["asks"] = (b.get("bids") or [])[-40:], (b.get("asks") or [])[-40:]
                fh.write(json.dumps({k: b.get(k) for k in ("asset_id", "market", "timestamp", "bids", "asks", "tick_size", "min_order_size")} | {"at": time.time()}) + "\n")
            time.sleep(0.25)
    log(path.name, len(ids), "tokens")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--histories", type=int, default=300)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    ms = reward_markets()
    for m in ms:
        m.pop("image", None)
    with gzip.open(a.out / "markets.json.gz", "wt") as fh:
        json.dump(ms, fh)
    ms = sorted((m for m in ms if rate(m) > 0), key=rate, reverse=True)
    log(len(ms), "markets with rewards,", round(sum(map(rate, ms))), "dollars a day; the first:", json.dumps(ms[0])[:1500] if ms else "none")
    books(ms, a.out / "books-1.jsonl.gz")
    end = int(time.time())
    # half of the histories for the best paid, half spread over the rest
    pick = ms[:a.histories // 2] + ms[a.histories // 2::max(1, (len(ms) - a.histories // 2) // max(1, a.histories // 2))][:a.histories // 2]
    with gzip.open(a.out / "prices.jsonl.gz", "wt") as fh:
        for n, m in enumerate(pick):
            try:
                r = get(PRICES, {"token_id": tokens(m)[0], "start": end - 7 * 86400, "end": end, "bucket_seconds": 300})
                fh.write(json.dumps({"token": tokens(m)[0], "points": [[p["timestamp"], p["price"]] for p in r.get("data") or []], "more": bool((r.get("pagination") or {}).get("has_more"))}) + "\n")
            except Exception as e:
                log("prices", n, repr(e)[:200])
            time.sleep(0.25)
    log("prices of", len(pick), "markets")
    books(ms, a.out / "books-2.jsonl.gz")
    log("DONE")


if __name__ == "__main__":
    main()

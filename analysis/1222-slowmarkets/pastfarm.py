"""Which of the markets that pay rewards now would have been worth it after what the fills cost?  Public data, read-only, 3 requests at a time, 20 to 30 minutes.

    nice -n 19 ~/polysim-venv/bin/python pastfarm.py /root/pastfarm --wallets /root/farmers/wallets.jsonl.gz

markets.jsonl.gz: every market that pays: terms, order book of this moment, what a quote of 50 shares at 40% of the largest distance would get, why it was followed (best, random) or not;
trades.jsonl.gz: {"c", "x": [[sec, taker goes Yes?, price of Yes, shares]]} of the last --days days; prices.jsonl.gz: {"c", "px": [[sec, price of Yes]]} each minute, only when it changed, the last 7 days;
cash.json: wallet -> dollars (pUSD) it had at hand, from the chain."""
import argparse
import collections
import concurrent.futures
import gzip
import json
import random
import time
import urllib.parse
import urllib.request
from pathlib import Path

from polysim.rewards import CLOB, WEATHER, RewardBot, middle, read_pool
from polysim.side import get
from polysim.slow import fetch, fetch_books

DATA = "https://data-api.polymarket.com/v2"
PUSD, RPCS = "0xC011a7E12a19f7B1f670d46F03B03f3342E82DFB", ("https://polygon-bor-rpc.publicnode.com", "https://polygon-rpc.com", "https://polygon.drpc.org")
DAY = 86400


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def rewards_list(least):
    rows, cursor = [], None
    for _ in range(400):
        r = get(f"{CLOB}/rewards/markets/multi", {"page_size": 500, "order_by": "rate_per_day", "position": "DESC"} | ({"next_cursor": cursor} if cursor else {}))
        page, cursor = r.get("data") or [], r.get("next_cursor")
        rows += page
        last = read_pool(page[-1]) if page else None
        if not page or not cursor or cursor == "LTE=" or not last or last.rate < least:
            break
        time.sleep(0.2)
    return rows


def cash(wallets):
    out, url = {}, None
    for w in wallets:
        body = {"jsonrpc": "2.0", "id": 1, "method": "eth_call", "params": [{"to": PUSD, "data": "0x70a08231" + w[2:].lower().rjust(64, "0")}, "latest"]}
        for u in [url] if url else RPCS:
            try:
                out[w], url = int(fetch(u, body)["result"], 16) / 1e6, u
                break
            except Exception as e:
                out[w] = repr(e)[:80]
        time.sleep(0.15)
    return out


def trades_of(ids, since):
    """All trades of up to 20 markets, newest first."""
    out, cursor = collections.defaultdict(list), None
    for page in range(60):
        r = get(f"{DATA}/trades", {"condition": ",".join(ids), "limit": 1000} | ({"cursor": cursor} if cursor else {}))
        rows = r.get("data") or []
        for x in rows:
            if int(x["timestamp"]) >= since:
                first, p = int(x.get("outcome_index") or 0) == 0, float(x["price"])
                out[x["condition_id"]].append([int(x["timestamp"]), int(first == (x["side"] == "BUY")), round(p if first else 1 - p, 4), round(float(x["size"]), 2)])
        more = r.get("pagination") or {}
        cursor = more.get("next_cursor")
        if not rows or int(rows[-1]["timestamp"]) < since or not cursor or not more.get("has_more"):
            return out, True
        time.sleep(0.1)
    return out, False


def series(token, start, end):
    """Prices each minute. The last point of an answer is the price of today, whatever was asked for: left out."""
    r = get(f"{DATA}/prices-history", {"token_id": token, "start": int(start), "end": int(end), "bucket_seconds": 60})
    return [[int(p["timestamp"]), round(float(p["price"]), 4)] for p in r.get("data") or []][:-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--wallets", type=Path)
    ap.add_argument("--days", type=float, default=10)
    ap.add_argument("--best", type=int, default=900)
    ap.add_argument("--random", type=int, default=300)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    pool = concurrent.futures.ThreadPoolExecutor(3)
    if a.wallets:
        with gzip.open(a.wallets, "rt") as fh:
            got = cash([json.loads(line)["w"] for line in fh])
        (a.out / "cash.json").write_text(json.dumps(got))
        log("cash of", len(got), "wallets, e.g.", list(got.items())[:3])
    rows = {m["condition_id"]: m for m in rewards_list(0.5)}
    pools = {c: p for c, p in ((c, read_pool(m)) for c, m in rows.items()) if p}
    log(len(pools), "markets pay", round(sum(p.rate for p in pools.values())), "dollars a day. One raw row:", json.dumps(next(iter(rows.values())))[:1800])
    books = fetch_books([p.yes for p in pools.values()], chunk=100)
    now, bot, table = time.time(), RewardBot.make("x", usd=50, mid_min=0.02), {}
    for c, p in pools.items():
        b = books.get(p.yes)
        m = rows[c]
        table[c] = {"c": c, "yes": p.yes, "no": p.no, "q": p.question, "slug": p.slug, "event": p.event, "end": None if p.end == float("inf") else p.end, "rate": p.rate, "v": p.v, "min": p.least, "vol": p.volume,
                    "comp": m.get("market_competitiveness"), "start": (m.get("rewards_config") or [{}])[0].get("start_date"), "created": m.get("created_at"), "bids": b.bids[:15] if b else [], "asks": b.asks[:15] if b else [],
                    "mid": middle(b, p.least) if b else None, "pay": round(bot.expects(p, b), 4) if b and p.least <= 50 else 0.0}
    fit = [c for c, p in pools.items() if p.end - now > 36 * 3600 and p.volume <= 50_000 and table[c]["mid"] and 0.02 <= table[c]["mid"] <= 0.98]
    best = sorted((c for c in fit if table[c]["pay"] >= 0.5), key=lambda c: -table[c]["pay"])
    calm = [c for c in best if not WEATHER.search(pools[c].question)][:a.best]
    rest = [c for c in fit if c not in set(calm)]
    random.seed(22)
    follow = calm + random.sample(rest, min(a.random, len(rest)))
    for c in follow:
        table[c]["why"] = "best" if c in set(calm) else "random"
    with gzip.open(a.out / "markets.jsonl.gz", "wt") as fh:
        for r in table.values():
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    log(len(fit), "fit,", len(best), "would pay 50 cents a day or more;", len(follow), "followed:", collections.Counter(table[c]["why"] for c in follow))
    since, n, cut = int(now - a.days * DAY), 0, 0
    with gzip.open(a.out / "trades.jsonl.gz", "wt") as fh:
        for i, (got, whole) in enumerate(pool.map(lambda ids: trades_of(ids, since), [follow[k:k + 20] for k in range(0, len(follow), 20)])):
            for c, x in got.items():
                n += len(x)
                fh.write(json.dumps({"c": c, "x": sorted(x), "whole": whole}, separators=(",", ":")) + "\n")
            cut += not whole
            if i % 15 == 0:
                log("trades: group", i, "|", n, "so far,", cut, "groups cut short")
    log(n, "trades")
    # how long a range one answer covers: the oldest day of a week asked alone and as part of the week
    t0, span = int(now - 7 * DAY), 7
    probe = max(follow, key=lambda c: (table[c]["vol"], c))
    for span in (7, 3, 1):
        long, short = series(pools[probe].yes, t0, t0 + span * DAY), series(pools[probe].yes, t0, t0 + DAY // 2)
        log("price test:", span, "days give", len(long), "points", long[:1], "| half a day alone", len(short), short[:1])
        if not short or long and long[0][0] <= short[0][0] + 600 and len(long) > 1.2 * len(short):
            break

    def week(c):
        out = []
        for k in range(0, 7, span):
            for _ in range(2):
                try:
                    out += series(pools[c].yes, t0 + k * DAY, min(t0 + (k + span) * DAY, now))
                    break
                except Exception as e:
                    err = repr(e)[:80]
            else:
                return c, out, err
            time.sleep(0.05)
        return c, [p for i, p in enumerate(out) if i == 0 or p[1] != out[i - 1][1] or i == len(out) - 1], None

    bad, points = collections.Counter(), 0
    with gzip.open(a.out / "prices.jsonl.gz", "wt") as fh:
        for i, (c, px, err) in enumerate(pool.map(week, follow)):
            points += len(px)
            bad[err] += err is not None
            fh.write(json.dumps({"c": c, "px": px}, separators=(",", ":")) + "\n")
            if (i + 1) % 200 == 0:
                log(i + 1, "price series,", points, "changes", +bad)
    log("DONE", len(follow), "price series", +bad)


if __name__ == "__main__":
    main()

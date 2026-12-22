"""Tape of markets that pay liquidity rewards: every minute the part of the order book that counts for the rewards, every five minutes all new trades, every two hours the list of markets with their terms. Read-only, public data.

    nice -n 19 ~/polysim-venv/bin/python rewardtape.py /root/rewardtape --hours 72
    nice -n 19 ~/polysim-venv/bin/python rewardtape.py /root/rewardtape15 --hours 48 --every 15 --list-min 10 --bots 130     (books every 15 seconds of the markets our bots would choose now)

Why: one look on 22 December said that a $100 quote on both sides of the best 40 markets would earn about $25 a day after what price moves cost it. That needs to be tested minute by minute, with real trades.

terms.jsonl.gz: what each market pays and asks for; books-<day>.jsonl.gz: {"t", "c": condition, "b": bids, "a": asks} of the first outcome whenever they changed, and {"t", "n"} once a round;
trades-<day>.jsonl.gz: {"c", "x": [seconds, first outcome?, taker bought?, price, shares]}."""
import argparse
import concurrent.futures
import gzip
import json
import random
import time
import urllib.request
from pathlib import Path

from polysim.rewards import RewardBot, pools
from polysim.side import get
from polysim.slowfeed import Book

CLOB, TRADES = "https://clob.polymarket.com", "https://data-api.polymarket.com/v2/trades"
QUOTE = 100.0  # dollars for a quote on both sides
LEVELS = 15


def log(*a):
    print(time.strftime("%d %H:%M:%S", time.gmtime()), *a, flush=True)


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"User-Agent": "polysim-side/1", "Content-Type": "application/json", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
        return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)


def reward_markets():
    out, cursor = [], None
    for _ in range(400):  # 500 a page; the newest markets come last
        r = get(f"{CLOB}/rewards/markets/multi", {"page_size": 500} | ({"next_cursor": cursor} if cursor else {}))
        out += r.get("data") or []
        cursor = r.get("next_cursor")
        if not r.get("data") or not cursor or cursor == "LTE=":
            break
        time.sleep(0.25)
    return [m for m in out if rate(m) > 0 and len(m.get("tokens") or []) == 2]


def rate(m):
    return sum(float(c.get("rate_per_day") or 0) for c in m.get("rewards_config") or [])


def books(tokens):
    out = {}
    for i in range(0, len(tokens), 100):
        try:
            for b in post(f"{CLOB}/books", [{"token_id": t} for t in tokens[i:i + 100]]):
                bids = sorted(((float(x["price"]), float(x["size"])) for x in b.get("bids") or []), reverse=True)
                asks = sorted((float(x["price"]), float(x["size"])) for x in b.get("asks") or [])
                out[str(b["asset_id"])] = bids, asks
        except Exception as e:
            log("books", i, repr(e)[:150])
        time.sleep(0.2)
    return out


def middle(bids, asks, least):
    """between the best orders that are big enough to count"""
    b, a = next((p for p, s in bids if s >= least), None), next((p for p, s in asks if s >= least), None)
    return None if b is None or a is None else (b + a) / 2


def worth(m, book):
    """middle, dollars a day a quote of $100 at the best prices would get now, dollars it binds"""
    (bids, asks), v, least = book, float(m.get("rewards_max_spread") or 0) / 100, float(m.get("rewards_min_size") or 0)
    mid = middle(bids, asks, least)
    if mid is None or v <= 0 or not bids or not asks:
        return None
    score = lambda p: max(0.0, (v - abs(p - mid)) / v) ** 2
    others = sum(score(p) * s for p, s in bids + asks if s >= least and abs(p - mid) < v) / 2
    gap = asks[0][0] - bids[0][0]
    n = max(least, QUOTE / max(0.05, 1 - gap))
    mine = score(mid - max(gap / 2, 0.0005)) * n
    return mid, rate(m) * mine / (mine + others) if mine else 0.0, n * (1 - gap)


def choose(before, most):
    ms = {m["condition_id"]: m for m in reward_markets()}
    got = books([str(m["tokens"][0]["token_id"]) for m in ms.values()])
    w = {c: x for c, m in ms.items() if (b := got.get(str(m["tokens"][0]["token_id"]))) and (x := worth(m, b))}
    best = [c for c in sorted(w, key=lambda c: -w[c][1]) if 0.03 < w[c][0] < 0.97 and w[c][2] <= 300][:most * 2 // 3]
    rest = [c for c in w if 0.05 < w[c][0] < 0.95 and float(ms[c].get("volume_24hr") or 0) > 200 and c not in best]
    random.Random(1222).shuffle(rest)
    keep = [c for c in before if c in ms]
    picked = list(dict.fromkeys(keep + best + rest[:most // 3]))[:most * 3 // 2]
    log(len(ms), "markets pay (the newest from", max(str(m.get("created_at"))[:16] for m in ms.values()) + ")", round(sum(map(rate, ms.values()))), "dollars a day;", len(picked), "followed; the best 40 would pay", round(sum(w[c][1] for c in best[:40]), 1), "dollars a day before losses")
    return {c: {"c": c, "token": str(ms[c]["tokens"][0]["token_id"]), "q": ms[c].get("question"), "slug": ms[c].get("market_slug"), "event": ms[c].get("event_slug"), "end": ms[c].get("end_date"), "rate": rate(ms[c]),
                "v": ms[c].get("rewards_max_spread"), "min": ms[c].get("rewards_min_size"), "vol": ms[c].get("volume_24hr"), "made": ms[c].get("created_at"), "comp": ms[c].get("market_competitiveness"), "mid": w[c][0] if c in w else None, "income": round(w[c][1], 3) if c in w else None} for c in picked}


BOTS = [RewardBot.make("near", usd=25, back=0.2, words=1), RewardBot.make("far", usd=25, back=0.4, words=1), RewardBot.make("large", usd=100, back=0.4, words=1), RewardBot.make("edge", usd=25, back=0.2, mid_min=0.03, mid_max=0.15, words=1)]


def choose_like_bots(before, most, now):
    """The markets that pay most now for one of four typical quotes. A market is followed for two hours after it was among them."""
    ps = pools(least=0.5)
    fit = {c: p for c, p in ps.items() if any(b.wants(p, now) for b in BOTS)}
    got = {t: Book(*b) for t, b in books([p.yes for p in fit.values()]).items()}
    out = {c: m for c, m in before.items() if c in ps and now - m["best"] < 2 * 3600}
    for b in BOTS:
        pay = {c: b.expects(p, got[p.yes]) for c, p in fit.items() if p.yes in got and b.wants(p, now)}
        for c in sorted(pay, key=lambda c: -pay[c])[:most]:
            p = fit[c]
            if pay[c] > 0:
                out[c] = {"c": c, "token": p.yes, "q": p.question, "slug": p.slug, "event": p.event, "end": None if p.end == float("inf") else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(p.end)), "rate": p.rate, "v": round(p.v * 100, 2), "min": p.least, "vol": p.volume, "day": p.day,
                          "made": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(p.created)), "best": now}
    for c in out:  # the pool of a market can change or end
        out[c] |= {"rate": ps[c].rate, "vol": ps[c].volume, "day": ps[c].day}
    log(len(ps), "markets pay", round(sum(p.rate for p in ps.values())), "dollars a day;", len(fit), "fit,", len(out), "followed,", len(out.keys() - before.keys()), "of them new")
    return out


class Out:
    def __init__(self, folder, stamp="%Y%m%d"):
        self.folder, self.stamp, self.files = folder, stamp, {}

    def write(self, name, rows, daily=True):
        path = self.folder / (f"{name}-{time.strftime(self.stamp, time.gmtime())}.jsonl.gz" if daily else f"{name}.jsonl.gz")
        if self.files.get(name, (None,))[0] != path:
            if name in self.files:
                self.files[name][1].close()
            self.files[name] = path, gzip.open(path, "at")
        for r in rows:
            self.files[name][1].write(json.dumps(r, separators=(",", ":")) + "\n")

    def flush(self):
        for _, fh in self.files.values():
            fh.flush()


def new_trades(conds, seen, since):
    out = []
    for i in range(0, len(conds), 20):
        cur = None
        for _ in range(5):
            r = get(TRADES, {"condition": ",".join(conds[i:i + 20]), "limit": 1000} | ({"cursor": cur} if cur else {}))
            rows, old = r.get("data") or [], False
            for x in rows:
                at, key = int(x["timestamp"]), (x.get("transaction_hash"), x.get("token_id"), x.get("price"), x.get("size"))
                if at < since:
                    old = True
                elif key not in seen:
                    seen[key] = at
                    out.append({"c": x["condition_id"], "x": [at, int(x.get("outcome_index") == 0), int(x.get("side") == "BUY"), round(float(x["price"]), 4), round(float(x["size"]), 2)]})
            p = r.get("pagination") or {}
            cur = p.get("next_cursor")
            if old or not rows or not cur or not p.get("has_more"):
                break
            time.sleep(0.2)
        time.sleep(0.2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--hours", type=float, default=72)
    ap.add_argument("--markets", type=int, default=180)
    ap.add_argument("--every", type=float, default=60, help="seconds between two looks at the books")
    ap.add_argument("--list-min", type=float, default=120, help="minutes between two lists of markets")
    ap.add_argument("--bots", type=int, default=0, help="follow the so many best markets of each of four typical bots instead")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    stop, w, follow, last, seen = time.time() + a.hours * 3600, Out(a.out, "%Y%m%d%H" if a.bots else "%Y%m%d"), {}, {}, {}
    next_list = next_trades = 0.0
    aside, job = concurrent.futures.ThreadPoolExecutor(1), None  # reading the list takes half a minute, the books don't wait for it
    since, rounds = time.time() - 60, 0
    while time.time() < stop:
        start = time.time()
        if start >= next_list and job is None:
            job = aside.submit(choose_like_bots, follow, a.bots, start) if a.bots else aside.submit(choose, follow, a.markets)
            next_list = start + a.list_min * 60
        if job and (job.done() or not follow):
            try:
                follow = job.result()
                w.write("terms", [x | {"at": round(time.time())} for x in follow.values()], daily=False)
            except Exception as e:
                log("list", repr(e)[:200])
                next_list = start + 600
            job = None
        got, rows = books([m["token"] for m in follow.values()]), []
        for c, m in follow.items():
            if m["token"] in got:
                bids, asks = got[m["token"]]
                mid, v = middle(bids, asks, 0), float(m["v"] or 0) / 100 + 0.02
                b, s = ([[p, round(q, 1)] for p, q in side if mid is None or abs(p - mid) <= v][:LEVELS] for side in (bids, asks))
                if last.get(c) != (b, s):
                    last[c] = b, s
                    rows.append({"t": round(time.time(), 1), "c": c, "b": b, "a": s})
        w.write("books", [*rows, {"t": round(time.time(), 1), "n": len(got)}])
        if start >= next_trades and follow:
            try:
                tr = new_trades(list(follow), seen, since - 120)
                w.write("trades", tr)
                since, next_trades = start, start + min(300, a.list_min * 30)
                seen = {k: t for k, t in seen.items() if t > start - 1800}
            except Exception as e:
                log("trades", repr(e)[:200])
                next_trades = start + 60
        rounds += 1
        if rounds in (1, 5) or rounds % round(3600 / a.every) == 0:
            log("round", rounds, "|", len(got), "books,", len(rows), "changed,", len(seen), "trades in half an hour, took", round(time.time() - start, 1), "s")
        if rounds % round(600 / a.every) == 0 or rounds < 6:
            w.flush()
        time.sleep(max(0.5, start + a.every - time.time()))
    w.flush()
    log("DONE", rounds, "rounds")


if __name__ == "__main__":
    main()

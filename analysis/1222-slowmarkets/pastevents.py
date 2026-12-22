"""Past Yes/No markets about events ("Will X happen by ...?") with their prices and trades, from Polymarket's public data. Read-only, about 4 requests a second.

    nice -n 19 ~/polysim-venv/bin/python pastevents.py /root/pastevents --hours 4

Why: a post of 16 November 2026 (lesswrong.com, "Manifold and Polymarket are biased against nothing ever happens") finds Yes too dear one week after a market opened. This fetches what it takes to
check that for our time, with the prices takers really paid.

events.jsonl.gz: every event of the tags below whose markets were due to end between --from and --to, resolved early or not (so the sample does not depend on the result).
markets.jsonl.gz: in random order until the time is up, one market a line: its terms and result, its price every 3 hours for the first 30 days, its trades (at most --pages x 1,000, newest first)."""
import argparse
import gzip
import json
import random
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from polysim.side import GAMMA, PRICES, get

TRADES = "https://data-api.polymarket.com/v2/trades"
TAGS = ("politics", "geopolitics", "world", "elections", "trump", "pop-culture", "culture", "movies", "music", "tech", "ai", "business", "finance", "economy", "economic-policy", "science", "space", "health",
        "middle-east", "ukraine", "mentions")
OUT_TAGS = {"sports", "esports", "crypto-prices", "weather", "daily-temperature", "tweets-markets", "up-or-down", "recurring", "games", "soccer", "nba", "nfl", "mlb", "nhl", "tennis"}
KEEP = ("id", "question", "conditionId", "slug", "createdAt", "startDate", "endDate", "closedTime", "closed", "acceptingOrdersTimestamp", "outcomes", "outcomePrices", "volumeNum", "clobTokenIds", "negRisk", "groupItemTitle",
        "umaResolutionStatus", "feesEnabled", "feeType", "feeSchedule", "orderPriceMinTickSize", "rewardsMinSize", "rewardsMaxSpread", "resolvedBy")
DAY = 86400


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def ts(iso):
    if not iso:
        return None
    s = str(iso).replace(" ", "T").replace("Z", "+00:00")
    s = s + ":00" if len(s) > 6 and s[-3] in "+-" else s  # "+00"
    d = datetime.fromisoformat(s)
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def listed(x):
    return json.loads(x) if isinstance(x, str) else x or []


def ask(url, params, pause=0.22):
    time.sleep(pause)
    return get(url, params, tries=4)


def fits(ev, m, min_volume, until):
    """A market with a Yes and a No that was open for three days or more, was traded and was due to end by now: (event, market, start, end)"""
    a, b = ts(m.get("startDate") or m.get("createdAt")), ts(m.get("endDate") or ev["end"])
    if listed(m.get("outcomes")) == ["Yes", "No"] and (m.get("volumeNum") or 0) >= min_volume and a and b and b - a >= 3 * DAY and b <= until and len(listed(m.get("clobTokenIds"))) == 2:
        return ev, m, a, b


def events(first, last, path, min_volume, until):
    """Writes all of them; returns the markets worth reading, by event, and three counts"""
    seen, fit, nm, bad = set(), [], 0, 0
    with gzip.open(path, "wt") as fh:
        for tag in TAGS:
            d, new = first, 0
            while d < last:
                e = min(d + timedelta(days=7), last)
                for page in range(20):  # the server stops near 2,000
                    try:
                        evs = ask(f"{GAMMA}/events", {"tag_slug": tag, "limit": 100, "offset": 100 * page, "end_date_min": d.strftime("%Y-%m-%d"), "end_date_max": e.strftime("%Y-%m-%d")})
                    except Exception as err:
                        bad += 1
                        log("events", tag, d.date(), page, repr(err)[:150])
                        break
                    for ev in evs or []:
                        if ev.get("slug") in seen:
                            continue
                        row = {"slug": ev.get("slug"), "title": ev.get("title"), "start": ev.get("startDate"), "end": ev.get("endDate"), "volume": ev.get("volume"),
                               "tags": [t.get("slug") for t in ev.get("tags") or []], "markets": [{k: m.get(k) for k in KEEP if m.get(k) is not None} for m in ev.get("markets") or []]}
                        seen.add(ev.get("slug"))
                        fh.write(json.dumps(row, separators=(",", ":")) + "\n")
                        new, nm, ms = new + 1, nm + len(row["markets"]), row.pop("markets")
                        if not OUT_TAGS & set(row["tags"]):
                            fit.append([x for m in ms if (x := fits(row, m, min_volume, until))])
                    if len(evs or []) < 100:
                        break
                d = e
            log("tag", tag, "new events", new, "| all", len(seen), "| markets worth reading", sum(map(len, fit)))
    return fit, len(seen), nm, bad


def candidates(fit):
    rng, out = random.Random(1222), []
    for ms in fit:
        rng.shuffle(ms)
        out += ms[:8]  # of an event with dozens of answers only some
    rng.shuffle(out)
    return out


def prices(token, a, b):
    pts = []
    for s in (a, a + 15 * DAY):
        if s < b:
            r = ask(PRICES, {"token_id": token, "start": int(s), "end": int(min(b, s + 15 * DAY)), "bucket_seconds": 10800})
            pts += [[p["timestamp"], p["price"]] for p in r.get("data") or []]
    return pts


def trades(cond, yes, since, pages):
    """[seconds, Yes?, taker bought?, price, shares], newest first, back to ``since`` or as far as ``pages`` go"""
    out, cur = [], None
    for _ in range(pages):
        r = ask(TRADES, {"condition": cond, "limit": 1000, "filter_type": "CASH", "filter_amount": 2} | ({"cursor": cur} if cur else {}))
        rows = r.get("data") or []
        out += [[int(x["timestamp"]), int(str(x.get("token_id")) == yes or (not x.get("token_id") and x.get("outcome") == "Yes")), int(x.get("side") == "BUY"), round(float(x["price"]), 4), round(float(x["size"]), 2)] for x in rows]
        p = r.get("pagination") or {}
        cur = p.get("next_cursor")
        if not rows or not cur or not p.get("has_more"):
            return out, False
        if out[-1][0] < since:
            return out, False
    return out, True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--hours", type=float, default=4)
    ap.add_argument("--from", dest="first", default="2026-06-01")
    ap.add_argument("--to", dest="last", default="2026-12-20")
    ap.add_argument("--min-volume", type=float, default=5000)
    ap.add_argument("--pages", type=int, default=5)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    stop, first, last = time.time() + a.hours * 3600, datetime.fromisoformat(a.first), datetime.fromisoformat(a.last)
    fit, ne, nm, bad = events(first, last, a.out / "events.jsonl.gz", a.min_volume, last.replace(tzinfo=timezone.utc).timestamp() + DAY)
    todo = candidates(fit)
    log(ne, "events,", nm, "markets,", bad, "failed pages;", len(todo), "markets to read; the first:", json.dumps(todo[0][1])[:700] if todo else "none")
    n = nt = errors = 0
    with gzip.open(a.out / "markets.jsonl.gz", "wt") as fh:
        for ev, m, t0, t1 in todo:
            if time.time() > stop:
                break
            yes = str(listed(m["clobTokenIds"])[0])
            try:
                end = min(ts(m.get("closedTime")) or t1, t0 + 30 * DAY)
                px = prices(yes, t0, end)
                tr, cut = trades(m["conditionId"], yes, t0 + DAY, a.pages)
            except Exception as err:
                errors += 1
                if errors <= 20 or errors % 100 == 0:
                    log("market", m.get("slug"), repr(err)[:150])
                if errors > 200 and errors > n:
                    log("STOP: more errors than markets")
                    break
                continue
            fh.write(json.dumps({"event": ev["slug"], "tags": ev["tags"], "m": m, "t0": t0, "t1": t1, "px": px, "tr": tr, "cut": cut}, separators=(",", ":")) + "\n")
            n, nt = n + 1, nt + len(tr)
            if n in (5, 50) or n % 500 == 0:
                fh.flush()
                log(n, "markets,", nt, "trades,", errors, "errors; last:", m.get("slug"), len(px), "prices,", len(tr), "trades")
    log("DONE", n, "markets,", nt, "trades,", errors, "errors")


if __name__ == "__main__":
    main()

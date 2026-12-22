"""All past markets on what somebody will say ("Will X say ... during ...?") with hourly prices and every trade, from Polymarket's public data. Read-only, about 4 requests a second.

    nice -n 19 ~/polysim-venv/bin/python words.py /root/pastevents/events.jsonl.gz /root/words --hours 1.5

Why: in our 177 larger ones since June "Yes" was 7 to 10 cents too dear (±4.5), and two counts of Kalshi's markets of the same kind say the same (a word at 50c was said 47% and 40% of the time). This takes all of them, small ones
too, whole events in random order until the time is up. events.jsonl.gz comes from pastevents.py.

markets.jsonl.gz: one market a line: {"event", "title", "tags", "m": terms and result, "t0", "t1", "px": [[s, price of Yes]] every hour of its first 15 days, "tr": [[s, Yes?, taker bought?, price, shares]] newest first, "cut"}"""
import argparse
import gzip
import json
import random
import re
import time
from pathlib import Path

import gzrows
from pastevents import OUT_TAGS, PRICES, ask, listed, log, trades, ts

SAY = re.compile(r"\b(say|says|said|mention|mentions|mentioned|utter|utters)\b", re.I)
HOUR, DAY = 3600, 86400


def wanted(ev):
    """the event's Yes/No markets on words that were traded and have a result"""
    out = []
    for m in ev["markets"]:
        pays = [float(x) for x in listed(m.get("outcomePrices"))]
        if SAY.search(m.get("question") or "") and listed(m.get("outcomes")) == ["Yes", "No"] and sorted(pays) == [0.0, 1.0] and (m.get("volumeNum") or 0) >= 200 and len(listed(m.get("clobTokenIds"))) == 2:
            a, b = ts(m.get("startDate") or m.get("createdAt")), ts(m.get("closedTime") or m.get("endDate") or ev["end"])
            if a and b and b > a + HOUR:
                out.append((m, a, b))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("events", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--hours", type=float, default=1.5)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    stop, todo, nm = time.time() + a.hours * 3600, [], 0
    for ev in gzrows.rows(str(a.events)):
        if (OUT_TAGS - {"recurring"}) & set(ev["tags"]):
            continue
        ms = wanted(ev)
        if ms:
            todo.append((ev, ms))
            nm += len(ms)
    random.Random(1223).shuffle(todo)
    yes = [float(listed(m["outcomePrices"])[0]) for _, ms in todo for m, _, _ in ms]
    log(len(todo), "events with", nm, "markets on words; came true", round(sum(yes) / max(1, len(yes)), 4), "| the first:", todo[0][0]["title"] if todo else None)
    n = nt = errors = done = 0
    with gzip.open(a.out / "markets.jsonl.gz", "wt") as fh:
        for ev, ms in todo:
            if time.time() > stop or errors > 200 and errors > n:
                break
            for m, t0, t1 in ms:
                yes = str(listed(m["clobTokenIds"])[0])
                try:
                    r = ask(PRICES, {"token_id": yes, "start": int(t0), "end": int(min(t1, t0 + 15 * DAY)), "bucket_seconds": HOUR})
                    px = [[p["timestamp"], p["price"]] for p in r.get("data") or []][:-1]  # the last point is today's price, the result
                    tr, cut = trades(m["conditionId"], yes, 0, 4)
                except Exception as err:
                    errors += 1
                    if errors <= 20 or errors % 100 == 0:
                        log("market", m.get("slug"), repr(err)[:150])
                    continue
                fh.write(json.dumps({"event": ev["slug"], "title": ev["title"], "tags": ev["tags"], "due": ev["end"], "m": m, "t0": t0, "t1": t1, "px": px, "tr": tr, "cut": cut}, separators=(",", ":")) + "\n")
                n, nt = n + 1, nt + len(tr)
                if n in (5, 50) or n % 500 == 0:
                    log(n, "markets,", nt, "trades,", errors, "errors; last:", m.get("slug"), len(px), "prices,", len(tr), "trades")
            done += 1
            fh.flush()
    log("DONE", done, "of", len(todo), "events,", n, "markets,", nt, "trades,", errors, "errors")


if __name__ == "__main__":
    main()

"""Minute prices, trades and the book of this moment for every market where a reward bot was filled, so that each fill can be judged later. Public data, read-only, about a minute.

    nice -n 19 ~/polysim-venv/bin/python fillprices.py ~/polymarket-terminal/data/paper-rewards/telemetry.jsonl /root/fillprices --since "2026-12-22 18:28"

prices.jsonl.gz: {"c", "px": [[sec, price of Yes]]}; trades.jsonl.gz: {"c", "x": [[sec, taker goes Yes?, price of Yes, shares]]}; books.json: condition -> bids, asks of Yes now."""
import argparse
import calendar
import gzip
import json
import time
from pathlib import Path

from pastfarm import log, series, trades_of

from polysim.slow import fetch_books

ap = argparse.ArgumentParser()
ap.add_argument("telemetry", type=Path)
ap.add_argument("out", type=Path)
ap.add_argument("--since", default="2026-12-22 18:28")
a = ap.parse_args()
since = calendar.timegm(time.strptime(a.since, "%Y-%m-%d %H:%M"))
first, info = {}, {}
for line in open(a.telemetry):
    r = json.loads(line)
    if r["type"] == "fill" and r["ts"] / 1000 >= since:
        c = r["market_info"]["condition"]
        first.setdefault(c, r["ts"] / 1000)
        info[c] = r["market_info"]
a.out.mkdir(parents=True, exist_ok=True)
log(len(info), "markets")
now, bad = time.time(), 0
with gzip.open(a.out / "prices.jsonl.gz", "wt") as fh:
    for c, m in info.items():
        try:
            fh.write(json.dumps({"c": c, "px": series(m["yes"], first[c] - 7200, now)}) + "\n")
        except Exception as e:
            bad += 1
            log(m["slug"][:60], repr(e)[:120])
        time.sleep(0.15)
ids = list(info)
with gzip.open(a.out / "trades.jsonl.gz", "wt") as fh:
    for i in range(0, len(ids), 20):
        got, whole = trades_of(ids[i:i + 20], since - 7200)
        for c, x in got.items():
            fh.write(json.dumps({"c": c, "x": x}) + "\n")
        if not whole:
            log("trades not complete", i)
books = fetch_books([m["yes"] for m in info.values()], chunk=100)
(a.out / "books.json").write_text(json.dumps({c: [b.bids[:15], b.asks[:15]] for c, m in info.items() if (b := books.get(m["yes"]))}))
log("DONE", len(info) - bad, "with prices,", len(books), "books")

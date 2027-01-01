"""On the server, in ~/polymarket-terminal: do the slow bots still take the same real order again?  again.py HH:MM[:SS] (UTC, today) counts the fills since then.
Per service and bot: taker fills, those at a price it had taken in that market within two minutes before, and the longest row; before the fix v26 had rows of 30."""
import json, sys, time, calendar
from collections import defaultdict
from pathlib import Path
t = time.gmtime(); h, m, *s = map(int, sys.argv[1].split(":")); since = calendar.timegm((t.tm_year, t.tm_mon, t.tm_mday, h, m, s[0] if s else 0)) * 1000
since -= 86_400_000 if since > time.time() * 1000 else 0
for p in sorted(Path("data").glob("paper-*/telemetry.jsonl")):
    with open(p, "rb") as f:
        f.seek(max(0, p.stat().st_size - 40_000_000)); f.readline(); n, again, row, best, last, usd, missed = defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(int), {}, defaultdict(float), defaultdict(int)
        for l in f:
            if b'"fill"' not in l and b'"missed"' not in l: continue
            try: r = json.loads(l)
            except ValueError: continue
            if r["ts"] < since: continue
            b = r["bot_id"]
            if r["type"] == "missed": missed[b] += 1; continue
            if r["type"] != "fill" or r.get("liquidity") != "taker": continue
            k = (b, r["asset"], r["side"], round(r["price_u"] / 1e6, 3)); n[b] += 1; hit = k in last and r["ts"] - last[k] < 120_000
            row[k] = row[k] + 1 if hit else 1; best[b] = max(best[b], row[k]); again[b] += hit; usd[b] += hit * r["price_u"] * r["size_u"] / 1e12; last[k] = r["ts"]
    print(p.parent.name, {b: f"{n[b]} fills, {again[b]} again (${usd[b]:.0f}), longest row {best[b]}, missed {missed[b]}" for b in sorted(set(n) | set(missed))})

"""How are the reward bots doing on paper?  rewardlive.py telemetry.jsonl [--since "2026-12-22 19:18"] [--fills BOT]   Pay, trading and fills of every bot, per day and per filled share, from its own record."""
import argparse
import calendar
import collections
import json
import time

ap = argparse.ArgumentParser()
ap.add_argument("file")
ap.add_argument("--since", default="2026-12-22 18:28")
ap.add_argument("--fills")
a = ap.parse_args()
since = calendar.timegm(time.strptime(a.since, "%Y-%m-%d %H:%M"))
R = [json.loads(x) for x in open(a.file)]
bots = sorted({r["bot_id"] for r in R if r.get("bot_id")}, key=lambda b: int(b[1:]))
print("bot  hours | paid a day | trading a day | net a day | promise now | markets | fills  shares  sold | pay per bought share, c | cash  held (cost)")
for b in bots:
    x = [r for r in R if r.get("bot_id") == b and r["ts"] / 1000 >= since]
    v = [r for r in x if r["type"] == "open_value"]
    if len(v) < 2:
        continue
    first, last = v[0], v[-1]
    t0, t1 = first["ts"] / 1000, last["ts"] / 1000
    paid = sum(r["usd"] for r in x if r["type"] == "reward" and t0 < r["ts"] / 1000 <= t1) + last["not_booked"] - first["not_booked"]
    worth = (last["cash"] + last["value"] + last["not_booked"]) - (first["cash"] + first["value"] + first["not_booked"])
    f = [r for r in x if r["type"] == "fill" and t0 < r["ts"] / 1000 <= t1]
    buys, sells = (sum(r["size_u"] / 1e6 for r in f if r["side"] == s) for s in ("BUY", "SELL"))
    q = [r for r in x if r["type"] == "quoting"][-1]
    h = max((t1 - t0) / 3600, 1e-9)
    print(f"{b:4s} {h:5.2f} | {24 * paid / h:9.0f} | {24 * (worth - paid) / h:9.0f} | {24 * worth / h:9.0f} | {last['pays_a_day']:8.0f} | {len(q['markets']):4d} | {len(f):4d} {buys:7.0f} {sells:6.0f} | {100 * paid / buys if buys else float('nan'):6.2f} | {last['cash']:8.2f} {last['value']:7.2f} ({last['cost']:.2f})")
if a.fills:
    for r in R:
        if r["type"] == "fill" and r["bot_id"] == a.fills and r["ts"] / 1000 >= since:
            print(time.strftime("%d %H:%M:%S", time.gmtime(r["ts"] / 1000)), r["side"], f"{r['size_u'] / 1e6:7.2f} at {r['price_u'] / 1e6:.3f}", "Yes" if r["asset"] == r["market_info"]["yes"] else "No ", f"{r['source']:8s} fee {float(r['fee']):.3f}", r["slug"][:80])

"""Which markets made the slow bots win or lose in a stretch of time, and what the coins did then.

  python lasthour.py FROM TO FOLDER...     (UTC, e.g. 2026-12-23T19:30 2026-12-23T20:20 data/paper-slow data/paper-far)
Reads the dashboard's copy of the rows (dashboard-rows.jsonl) or the telemetry, writes nothing. One line per market: how
many bots, which side they had, at which price and which own estimate, when they bought, what it brought together."""
import collections
import datetime as dt
import json
import statistics
import sys
import urllib.request
from pathlib import Path

ms = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
hm = lambda t: dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%H:%M")
frm, to = ms(sys.argv[1]), ms(sys.argv[2])
held, out = collections.defaultdict(list), []  # (bot, asset) -> its trades; finished: (bot, market info, yes?, trades, payout, ms)
for folder in sys.argv[3:]:
    path = Path(folder) / "dashboard-rows.jsonl"
    with open(path if path.exists() else Path(folder) / "telemetry.jsonl", "rb") as fh:
        for line in fh:
            if b'"fill"' not in line and b'"settlement"' not in line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("type") not in ("fill", "settlement") or r["ts"] > to:
                continue
            k = r["bot_id"], r["asset"]
            if r["type"] == "fill":
                held[k].append(r)
                left = sum(f["size_u"] * (1 if f["side"] == "BUY" else -1) for f in held[k])
                if left > 10_000:
                    continue
            f = held.pop(k, None)
            if f and r["ts"] >= frm:
                out.append((r["bot_id"], f[0].get("market_info") or {}, f, float(r.get("payout") or 0), r["ts"]))
by = collections.defaultdict(list)
for bot, m, fills, payout, ts in out:
    money = sum((-1 if f["side"] == "BUY" else 1) * f["price_u"] * f["size_u"] / 1e12 - float(f["fee"]) for f in fills)
    yes = fills[0]["asset"] == m.get("yes")
    by[m.get("slug", "?"), "Yes/Up" if yes else "No/Down"].append((bot, money + payout, fills, m))
total = collections.Counter()
for (slug, side), xs in by.items():
    total[xs[0][3].get("coin"), xs[0][3].get("kind")] += sum(x[1] for x in xs)
print("finished", len(out), "positions, together", round(sum(total.values()), 2))
print("by coin and kind:", ", ".join(f"{c} {k} {round(v)}" for (c, k), v in total.most_common()))
for (slug, side), xs in sorted(by.items(), key=lambda x: -abs(sum(y[1] for y in x[1])))[:18]:
    buys = [f for x in xs for f in x[2] if f["side"] == "BUY"]
    px = sum(f["price_u"] * f["size_u"] for f in buys) / sum(f["size_u"] for f in buys) / 1e4
    fair = statistics.mean(100 * f["fair"] for f in buys if f.get("fair") is not None) if any(f.get("fair") is not None for f in buys) else float("nan")
    m, spots = xs[0][3], [f["spot"] for f in buys if f.get("spot")]
    print(f"{sum(x[1] for x in xs):8.0f}  {slug[:62]:62} {side:7} {len({x[0] for x in xs}):2} bots, {len(buys):2} buys at {px:4.0f}c (own estimate {fair:3.0f}c) "
          f"{hm(min(f['ts'] for f in buys))}-{hm(max(f['ts'] for f in buys))}, line {m.get('lo') or m.get('hi')}, price at the buys {min(spots, default=0)}-{max(spots, default=0)}, end {hm(m.get('end', 0) * 1000)}")
for coin in sorted({x[1].get("coin") for x in out if x[1].get("coin")}):
    try:
        url = f"https://api.binance.com/api/v3/klines?symbol={coin.upper()}USDT&interval=5m&startTime={frm - 3_600_000}&endTime={to}"
        ks = json.load(urllib.request.urlopen(url, timeout=10))
        print(f"{coin}: " + " ".join(f"{hm(k[0])}={float(k[1]):g}" for k in ks) + f" now {float(ks[-1][4]):g}")
    except Exception as e:  # noqa: BLE001 - the prices are an extra
        print(coin, "no prices:", str(e)[:80])

"""One market around one moment: its order book and real trades from our raw recording, the trades Polymarket itself lists, Bitcoin's price each second (Binance) and the official numbers of the window. Read-only.

    nice -n 19 ~/polysim-venv/bin/python crash.py ~/polymarket-terminal/data/raw btc-updown-5m-1797952500 0x01baa277... TOKEN "2026-12-22 15:18:53.390" [--before 12] [--after 30]
"""
import argparse
import calendar
import json
import subprocess
import time
from pathlib import Path

from spikecheck import GAMMA, ask, real

ap = argparse.ArgumentParser()
ap.add_argument("raw", type=Path)
ap.add_argument("slug")
ap.add_argument("market")
ap.add_argument("token")
ap.add_argument("at")
ap.add_argument("--before", type=float, default=12)
ap.add_argument("--after", type=float, default=30)
a = ap.parse_args()
day, _, frac = a.at.partition(".")
at = calendar.timegm(time.strptime(day, "%Y-%m-%d %H:%M:%S")) * 1000 + int((frac or "0").ljust(3, "0")[:3])
t0, t1 = at - 1000 * a.before, at + 1000 * a.after
clock = lambda ms: time.strftime("%H:%M:%S", time.gmtime(ms / 1000)) + f".{int(ms % 1000):03d}"

ev = (ask(f"{GAMMA.rsplit('/', 1)[0]}/events?slug={a.slug}") or [{}])[0]
m = (ev.get("markets") or [{}])[0]
print(a.slug, "| price to beat and final price:", ev.get("eventMetadata"), "|", m.get("outcomes"), m.get("outcomePrices"), "| our token is number", (json.loads(m["clobTokenIds"]).index(a.token) + 1) if m.get("clobTokenIds") else "?")
k = ask(f"https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1s&startTime={int(t0)}&endTime={int(t1)}&limit=200") or []
btc = {int(x[0]) // 1000: float(x[4]) for x in k}

got = [x for x in real(a.market, a.token, t0) if t0 <= x[0] <= t1]
print(len(got), "trades on Polymarket's own list in these", a.before + a.after, "seconds. Per second: Bitcoin | trades in our side's price, shares, takers who bought our side / sold it")
for s in range(int(t0 // 1000), int(t1 // 1000) + 1):
    x = [g for g in got if g[0] // 1000 == s]
    print(f"  {clock(s * 1000)[:8]} BTC {btc.get(s, 0):9.2f} | " + (f"{100 * min(g[2] for g in x):.1f} to {100 * max(g[2] for g in x):.1f}c, {sum(g[3] for g in x if g[1]):.0f} bought, {sum(g[3] for g in x if not g[1]):.0f} sold in {len(x)} trades" if x else "-"))


def frames():
    """[received ms, message] of this market from the hour's recording"""
    h = time.strftime("%Y%m%d-%H", time.gmtime(at / 1000))
    gz, packed = a.raw / f"market-{h}.jsonl.gz", a.raw / f"market-{h}.pack.zst"
    if gz.exists():
        p = subprocess.Popen(f"zcat '{gz}' | grep -a -F '{a.market}'", shell=True, stdout=subprocess.PIPE)
        for line in p.stdout:
            try:
                r = json.loads(line)
                d = json.loads(r["raw"])
            except (ValueError, KeyError):
                continue
            for x in d if isinstance(d, list) else [d]:
                yield r["recv_ns"] / 1e6, x
            if r["recv_ns"] / 1e6 > t1:
                break
        p.kill()
    elif packed.exists():
        from polysim.feed import frame_data, is_frame, read_records
        for r in read_records([packed]):
            if not is_frame(r):
                continue
            if r["recv_ns"] / 1e6 > t1:
                break
            d = frame_data(r) or []
            for x in d if isinstance(d, list) else [d]:
                yield r["recv_ns"] / 1e6, x
    else:
        print("no recording of", h)


book = {"BUY": {}, "SELL": {}}
last = None
print("our recording (received at): best bid / best ask of our side, shares offered up to 10c; T = trade")
for recv, x in frames():
    if x.get("market") != a.market:
        continue
    kind = x.get("event_type")
    if kind == "book" and x.get("asset_id") == a.token:
        book = {"BUY": {float(q["price"]): float(q["size"]) for q in x["bids"]}, "SELL": {float(q["price"]): float(q["size"]) for q in x["asks"]}}
    elif kind == "price_change":
        for c in x.get("price_changes") or []:
            if c.get("asset_id") == a.token:
                book[c["side"]][float(c["price"])] = float(c["size"])
    elif kind == "last_trade_price" and recv >= t0:
        same = x.get("asset_id") == a.token
        q = float(x["price"])
        print(f"  {clock(recv)} (exchange {clock(int(x['timestamp']))[6:]}) T {'bought' if (x.get('side') == 'BUY') == same else 'sold  '} {float(x['size']):8.1f} at {100 * (q if same else 1 - q):.1f}c")
    if recv < t0:
        continue
    bid, offer = max((p for p, n in book["BUY"].items() if n > 0), default=None), min((p for p, n in book["SELL"].items() if n > 0), default=None)
    now = (bid, offer)
    if now != last and (last is None or None in (*now, *last) or abs(bid - last[0]) >= 0.03 or abs(offer - last[1]) >= 0.03):
        low = {p: n for p, n in sorted(book["SELL"].items()) if n > 0 and p <= 0.1001}
        print(f"  {clock(recv)} {bid} / {offer}" + ("  offers " + ", ".join(f"{n:.0f} at {100 * p:.0f}c" for p, n in low.items()) if low else ""))
        last = now
print("DONE")

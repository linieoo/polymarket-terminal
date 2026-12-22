"""Binance's one-second closes of BTC, ETH, SOL, XRP since FROM, for the hours that are not in the daily files yet. Only asks for what is missing.
bin1s_now.py OUT.json.gz 2026-12-21T22:30"""
import gzip, json, os, sys, time, urllib.request
from datetime import datetime, timezone
out, frm = sys.argv[1], int(datetime.fromisoformat(sys.argv[2]).replace(tzinfo=timezone.utc).timestamp())
have = json.load(gzip.open(out, "rt")) if os.path.exists(out) else {}
for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"):
    h = have.setdefault(sym, {"from": frm, "close": []})
    while (t := h["from"] + len(h["close"])) < time.time() - 5:
        u = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval=1s&startTime={t * 1000}&limit=1000"
        rows = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "polysim"}), timeout=20))
        rows = [r for r in rows if r[0] // 1000 < time.time() - 3]
        if not rows:
            break
        for r in rows:
            i = r[0] // 1000 - h["from"]
            while len(h["close"]) < i:  # a second without a row: the price stood still
                h["close"].append(h["close"][-1] if h["close"] else float(r[4]))
            if len(h["close"]) == i:
                h["close"].append(float(r[4]))
        time.sleep(0.15)
tmp = out + ".tmp"
with gzip.open(tmp, "wt") as f:
    json.dump(have, f, separators=(",", ":"))
os.replace(tmp, out)
print({k: len(v["close"]) for k, v in have.items()})

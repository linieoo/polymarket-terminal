"""Per UTC hour: Binance BTCUSDT open/high/low/close (aggTrade prices) and
realized volatility (stdev of 1 s log returns of the last price each second,
x sqrt(3600)). Usage: prices_hourly.py data/prices/prices-*.jsonl.gz > out.csv"""
import gzip, json, math, statistics, sys

print("hour_utc,open,high,low,close,n_trades,rv_1h")
for path in sorted(sys.argv[1:]):
    hour = path.rsplit("prices-", 1)[1][:11]  # YYYYMMDD-HH
    sec, n, hi, lo, first, last = {}, 0, -1e18, 1e18, None, None
    try:
        with gzip.open(path, "rt") as fh:
            for line in fh:
                if '"src":"binance"' not in line:
                    continue
                try:
                    m = json.loads(json.loads(line)["raw"])
                except (ValueError, KeyError):
                    continue
                if m.get("e") != "aggTrade":
                    continue
                p, t = float(m["p"]), int(m["T"])
                if f"{hour}" != __import__("time").strftime("%Y%m%d-%H", __import__("time").gmtime(t / 1000)):
                    continue
                n += 1
                first = first if first is not None else p
                last, hi, lo = p, max(hi, p), min(lo, p)
                sec[t // 1000] = p
    except EOFError:  # the hour being written
        pass
    if n < 2:
        continue
    ks = sorted(sec)
    px, prev = [], None
    for s in range(ks[0], ks[-1] + 1):  # carry the last price through quiet seconds
        prev = sec.get(s, prev)
        px.append(prev)
    rets = [math.log(b / a) for a, b in zip(px, px[1:])]
    rv = statistics.pstdev(rets) * math.sqrt(3600) if len(rets) > 1 else ""
    print(f"{hour},{first},{hi},{lo},{last},{n},{rv}")

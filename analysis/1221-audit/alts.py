"""Past 5m Up/Down windows of other coins from public history: Chainlink seconds (Gravia), Binance seconds, every taker trade of the
last 290 s of each window. For testing the safe rule on ETH, SOL, XRP (BTC as a control). Read-only, paced, can be stopped and started again.

    cd ~/polymarket-terminal && nice -n 19 ~/polysim-venv/bin/python /root/alts.py --out /root/alts --coins eth,sol,xrp,btc --from 1797523200
"""
import argparse, csv, io, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import zstandard

sys.path.insert(0, "src")
from polysim.chainlink import fetch_csv, gravia_key  # noqa: E402
from polysim.recorder import fetch_market  # noqa: E402
from polysim.wallets import Api  # noqa: E402


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def save(path, text):
    tmp = str(path) + ".part"
    with open(tmp, "wb") as f:
        f.write(zstandard.ZstdCompressor(level=12).compress(text.encode()))
    os.replace(tmp, path)


def retry(fn, n=4, wait=3.0):
    for i in range(n):
        try:
            return fn()
        except Exception as e:
            err = e
            time.sleep(wait * (i + 1))
    raise err


def chainlink(out, coins, t0, t1, key):
    first = True
    for c in coins:
        for v in ("twap_60s", "spot"):
            for a in range(t0, t1, 86_400):
                dst = out / f"cl-{c}-{v}-{a}.csv.zst"
                if dst.exists():
                    continue
                if not first:
                    time.sleep(61)
                first = False
                b = min(a + 86_400, t1)
                try:
                    txt = retry(lambda: fetch_csv(key, v, a, b, crypto=c.upper()), wait=61)
                except Exception as e:
                    log("chainlink", c, v, a, "failed:", str(e)[:200].replace(key, "***"))
                    break
                rows = []
                for r in csv.DictReader(io.StringIO(txt)):
                    px = r.get("close") or r.get("open")
                    if px:
                        rows.append(f"{r['time']},{px}")
                save(dst, "time,price\n" + "\n".join(rows) + "\n")
                log("chainlink", c, v, a, len(rows), "rows")


def binance(out, coins, t0, t1):
    for c in coins:
        dst = out / f"bi-{c}.csv.zst"
        if dst.exists():
            continue
        rows, t = [], t0 * 1000
        try:
            while t < t1 * 1000:
                url = f"https://api.binance.com/api/v3/klines?symbol={c.upper()}USDT&interval=1s&startTime={t}&limit=1000"
                d = retry(lambda: json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "polysim"}), timeout=15).read()))
                if not d:
                    break
                rows += [f"{k[0] // 1000},{k[4]},{k[5]}" for k in d]
                t = d[-1][0] + 1000
                time.sleep(0.15)
        except Exception as e:
            log("binance", c, "failed:", str(e)[:200])
            continue
        save(dst, "sec,close,vol\n" + "\n".join(rows) + "\n")
        log("binance", c, len(rows), "seconds")


def trades(out, coins, t0, t1, rate):
    api = Api(rate=rate)
    for c in coins:
        for day0 in range(t0 // 86_400 * 86_400, t1, 86_400):
            dst = out / f"wt-{c}-{day0}.csv.zst"
            if dst.exists():
                continue
            starts = [s for s in range(max(t0, day0) // 300 * 300, min(t1, day0 + 86_400), 300)]
            slugs = [f"{c}-updown-5m-{s}" for s in starts]

            def meta(slug):
                try:
                    return retry(lambda: fetch_market(slug, closed=True), n=3)
                except Exception as e:
                    log("gamma", slug, str(e)[:100])

            with ThreadPoolExecutor(3) as ex:
                metas = list(ex.map(meta, slugs))
            lines, nw = [], 0
            for s, m in zip(starts, metas):
                if not m or not m.get("conditionId"):
                    continue
                nw += 1
                try:
                    for page in api.pages("/trades", {"condition": m["conditionId"], "start": s + 10, "limit": 1000}, max_pages=8):
                        for r in page:
                            up = (r.get("outcome") == "Up") == ((r.get("side") or "")[:1].upper() == "B")
                            p = float(r["price"])
                            if (r.get("side") or "")[:1].upper() != "B":
                                p = 1 - p
                            lines.append(f"{s},{r['timestamp']},{int(up)},{p:.4f},{float(r['size']):.2f}")
                except Exception as e:
                    log("trades", c, s, str(e)[:120])
            save(dst, "start,ts,up_buy,p,size\n" + "\n".join(lines) + "\n")
            log("trades", c, time.strftime("%d %b", time.gmtime(day0)), nw, "windows", len(lines), "trades", api.calls, "calls")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--coins", default="eth,sol,xrp,btc")
    ap.add_argument("--from", dest="t0", type=int, required=True)
    ap.add_argument("--to", dest="t1", type=int, default=0)
    ap.add_argument("--rate", type=float, default=6.0)
    ap.add_argument("--only", default="", help="chainlink, binance or trades")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    f = out / "range.json"
    rng = json.loads(f.read_text()) if f.exists() else {"t0": a.t0, "t1": a.t1 or int(time.time()) // 300 * 300 - 1800}
    f.write_text(json.dumps(rng))
    coins = a.coins.split(",")
    with ThreadPoolExecutor(3) as ex:
        fs = []
        if a.only in ("", "binance"):
            fs.append(ex.submit(binance, out, coins, rng["t0"], rng["t1"]))
        if a.only in ("", "trades"):
            fs.append(ex.submit(trades, out, coins, rng["t0"], rng["t1"], a.rate))
        if a.only in ("", "chainlink"):
            key = gravia_key()
            fs.append(ex.submit(chainlink, out, coins, rng["t0"], rng["t1"], key))
        for x in fs:
            x.result()
    log("done")

"""Binance futures prices of the last hours, one per second (the daily files come a day late): the last trade of every second, from the public aggTrades endpoint.
fut1s.py 2026-12-22T04:20 [END] [COINS]   writes fut1s-<start>.json.gz: {coin: [[second, price], ...]}. Keeps to 1,500 of the 2,400 request weight a minute."""
import calendar, gzip, json, sys, time, urllib.error, urllib.request

URL = "https://fapi.binance.com/fapi/v1/aggTrades?symbol={}USDT&limit=1000&{}"
STEP = 20 / 1500 * 60  # a request weighs 20


def when(text):
    return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M"))


def get(url):
    for k in range(6):
        try:
            with urllib.request.urlopen(url, timeout=15) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (418, 429):
                sys.exit(f"Binance says stop ({e.code}), nothing more is asked")
            time.sleep(2 * (k + 1))
        except OSError:
            time.sleep(2 * (k + 1))
    sys.exit("no answer from Binance")


def coin(c, a, b):
    out, last, t0 = {}, None, time.time()
    q = f"startTime={a * 1000}&endTime={(a + 3600) * 1000 - 1}"
    while True:
        rows = get(URL.format(c.upper(), q))
        time.sleep(max(0.0, STEP - (time.time() - t0)))
        t0 = time.time()
        if not rows:
            break
        for r in rows:
            out[r["T"] // 1000] = float(r["p"])
        last = rows[-1]
        if last["T"] >= b * 1000:
            break
        q = f"fromId={last['a'] + 1}"
    return sorted((t, p) for t, p in out.items() if t < b)


if __name__ == "__main__":
    a = when(sys.argv[1])
    b = when(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != "now" else int(time.time()) - 5
    R = {}
    for c in (sys.argv[3] if len(sys.argv) > 3 else "btc,eth,sol,xrp").split(","):
        R[c] = coin(c, a, b)
        print(c, len(R[c]), "seconds", time.strftime("%H:%M:%S", time.gmtime()), flush=True)
        with gzip.open(f"fut1s-{sys.argv[1].replace(':', '')}.json.gz", "wt") as f:
            json.dump(R, f)

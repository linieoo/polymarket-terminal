import gzip, json, time
D = "/home/user/live28/twins/"; ny = lambda t: time.strftime("%d %H:%M:%S", time.gmtime(t - 5 * 3600)); V = []
for f in ("views-20261227.jsonl.gz", "views-20261228.jsonl.gz"):
    try:
        for x in gzip.open(D + f, "rt"): V.append(json.loads(x))
    except (EOFError, ValueError) as e: print(f, type(e).__name__)
print(len(V), {k: (str(v)[:300]) for k, v in V[100].items()})
def show(event, name, t0, a=-15, b=25):
    for v in V:
        m = (v["ts"] - t0) / 60
        if a <= m <= b:
            for e, rows in v["views"]:
                if e == event:
                    for r in rows:
                        if name in r[0]: print(f"  {ny(v['ts'])} {m:+5.1f} min  Kalshi {r[1]}  PM Yes bid {r[2]} ask {r[3]}")
import calendar
at = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S")) + 5 * 3600
show("where-will-it-rain-on-december-27-2026", "Tampa", at("2026-12-27 16:40:42")); print(); show("where-will-it-rain-on-december-27-2026", "San Francisco", at("2026-12-28 00:28:48"), -20, 25)
print("---- films/gas around the moments of the buys")
show("the-angry-birds-movie-3-rotten-tomatoes-score-20261228", "25+", at("2026-12-27 19:26:00"), -12, 20); print()
show("jumanji-open-world-rotten-tomatoes-score-20261228", "45+", at("2026-12-27 15:42:00"), -5, 10); print()
show("us-gas-price-on-december-29-2026", "$3.3300-3.3399", at("2026-12-28 10:48:00"), -10, 25)

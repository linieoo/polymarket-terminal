"""On the server, read only: every time since 14 December that nobody traded in any Bitcoin window, and what our bots "bought" and "sold" in those minutes.
   allstops.py OUTDIR      in ~/polymarket-terminal
1. data/recorder.log has one line a minute: minutes without a single trade, and minutes in which the messages came over a second late. All minutes go to minutes-all.csv.gz.
2. Fills inside the stops (from the copies the dashboard keeps), with what each made: bought and held to the result, or sold against the result."""
import gzip, json, re, statistics, sys, time
from collections import defaultdict
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); D = Path("data"); t0 = time.time(); say = lambda *a: print(*a, flush=True)
ut = lambda t: time.strftime("%d %b %H:%M:%S", time.gmtime(t)); rows, drops = [], []
P = re.compile(r"last (\d+)s: (\d+) frames, (\d+) books, (\d+) level changes, (\d+) trades, (\d+) resyncs \| feed lag .*? median (-?\d+|n/a)")
for p in sorted(D.glob("recorder.log*")):
    for l in (gzip.open(p, "rt", errors="replace") if p.suffix == ".gz" else open(p, errors="replace")):
        m = P.search(l)
        if not m and "connected (conn" not in l and "ended" not in l: continue
        try: t = time.mktime(time.strptime(l[:19], "%Y-%m-%d %H:%M:%S"))
        except ValueError: continue
        if m: rows.append((t, *map(int, m.groups()[:-1]), None if m[7] == "n/a" else int(m[7])))
        else: drops.append((t, l[24:150].strip()))
rows.sort()
with gzip.open(OUT / "minutes-all.csv.gz", "wt") as f: f.writelines(",".join("" if v is None else f"{v:.0f}" for v in r) + "\n" for r in rows)
say(len(rows), "minutes from", ut(rows[0][0]), "to", ut(rows[-1][0]), "|", len(drops), "lines about connections")
n = sorted(r[5] for r in rows if r[5]); say("trades in a minute: fewest", n[:10], "one in 1,000 under", n[len(n) // 1000], "one in 100 under", n[len(n) // 100], "middle", n[len(n) // 2])
def groups(hit, join):
    out = []
    for r in rows:
        if hit(r):
            if out and r[0] - out[-1][-1][0] <= join: out[-1].append(r)
            else: out.append([r])
    return out
STOPS = []
say("== minutes without a trade")
for g in groups(lambda r: r[5] == 0, 130):
    a, b = g[0][0] - g[0][1], g[-1][0]; STOPS.append((a, b)); say("  ", ut(a), "to", ut(b), f"{(b - a) / 60:5.0f} min | messages a minute", [r[2] for r in g][:25])
say("== minutes with few trades (under 50), not in a stop"); say("  ", [(ut(r[0]), r[5], r[2]) for r in rows if 0 < r[5] < 50][:40])
say("== late minutes (half of the messages over a second old)")
late = groups(lambda r: r[7] is not None and r[7] > 1000, 130); say("  ", len(late), "times,", sum(map(len, late)), "minutes;", [(ut(g[0][0] - 60), len(g), max(r[7] for r in g)) for g in late][-40:])
say("== fills inside the stops")
inside = lambda t: any(a + 60 <= t <= b for a, b in STOPS); T = defaultdict(list)
files = [(p.parent.name, p) for p in sorted((D / "paper").glob("*/dashboard-rows.jsonl"))] + [(p.parent.name, p) for p in sorted(D.glob("paper-*/dashboard-rows.jsonl"))]
for run, p in files:
    fills, won = [], {}
    with open(p, "rb") as fh:
        for l in fh:
            if b'"fill"' in l[:400]:
                try: r = json.loads(l)
                except ValueError: continue
                if r.get("type") == "fill" and inside(r["ts"] / 1000): fills.append(r)
            elif b'"settlement"' in l[:400]:
                try: r = json.loads(l)
                except ValueError: continue
                if r.get("type") == "settlement" and r.get("winner") is not None: won[r["asset"]] = bool(r["winner"])
    for r in fills:
        n, q, w = r["size_u"] / 1e6, r["price_u"] / 1e6, won.get(r["asset"]); s = 1 if r["side"] == "BUY" else -1
        T[r["bot_id"]].append({"run": run, "t": r["ts"], "side": r["side"], "asset": r["asset"], "slug": r.get("slug"), "n": n, "p": q, "fee": float(r.get("fee") or 0), "maker": r.get("liquidity"), "source": r.get("source"), "won": w,
                               "pnl": None if w is None else round(s * n * (w - q) - float(r.get("fee") or 0), 3), "order_id": r.get("order_id")})
with gzip.open(OUT / "fills-in-stops.jsonl.gz", "wt") as f: f.writelines(json.dumps({"bot": b, **x}) + "\n" for b, v in T.items() for x in v)
for b, v in sorted(T.items(), key=lambda kv: -abs(sum(x["pnl"] or 0 for x in kv[1]))):
    say(f"   {b:6} {len(v):4} fills, ${sum(x['n'] * x['p'] for x in v):8.0f}, made {sum(x['pnl'] or 0 for x in v):+8.2f}, no result yet {sum(x['pnl'] is None for x in v):3} | last night {sum(x['pnl'] or 0 for x in v if x['t'] > 1798770000000):+8.2f} of {sum(x['t'] > 1798770000000 for x in v)}")
say("DONE", round(time.time() - t0), "s")

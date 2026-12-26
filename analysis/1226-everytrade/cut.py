"""Where a bot wins and loses: price, side, coin, kind, hours left, hour of the day, day.  python cut.py OUTDIR BOT..."""
import sys, numpy as np, pandas as pd, re, time
O = sys.argv[1]; bots = sys.argv[2:]; P = pd.read_pickle(O + "/pos.pkl"); B = pd.read_pickle(O + "/buys.pkl")
exec(open("perbot.py").read().split("def line")[0].split("P = pd")[0].replace("import sys", "import sys as _s").replace("O = sys.argv[1]; only = sys.argv[2:]", ""))
def endof(p):
    if p.end == p.end and p.end: return int(p.end)
    m = re.search(r"-(\d+)([mh])-(\d{10})$", p.slug if isinstance(p.slug, str) else "")
    if m: return int(m[3]) + int(m[1]) * (60 if m[2] == "m" else 3600)
    return int((p.tend if p.tend == p.tend and p.tend else p.t0) // 1000 // 300 * 300)
P["e"] = [endof(p) for p in P.itertuples()]
def kindof(p):
    s = p.slug if isinstance(p.slug, str) else ""; m = re.search(r"updown-(\w+)-\d+$", s)
    if m: return m[1]
    if re.search(r"-\d+(am|pm)-et$", s): return "strike@hour"
    return str(p.kind)
P["k"] = [kindof(p) for p in P.itertuples()]; P["c"] = [(p.coin if isinstance(p.coin, str) else (p.slug or "?")[:3] if isinstance(p.slug, str) else "?") for p in P.itertuples()]
ny = lambda t: time.gmtime(t - 5 * 3600)
def tab(g, by, name):
    r = []
    for k, x in g.groupby(by, observed=True):
        ev = x.groupby("e").pnl.sum(); st = x.cost.sum() + x.fee.sum(); h = (x.sh * x.win.astype(float) - x.cost - x.fee)[x.win.notna()].sum()
        r.append(f"{str(k):>14} {len(x):4d} pos {len(ev):3d} ends {st:7.0f}$ {x.pnl.sum():+7.0f} ({100 * x.pnl.sum() / st if st else 0:+5.1f}%, t {ev.sum() / max(1e-9, np.sqrt((ev ** 2).sum())):+4.1f}) held {h:+6.0f}, won {100 * x.win.astype(float).mean():3.0f}% paid {100 * x.cost.sum() / x.sh.sum():3.0f}c")
    print(f"  by {name}"); print("\n".join("  " + x for x in r))
for b in bots:
    g = P[(P.bot == b) & ~P.open].copy(); g["px"] = g.cost / g.sh
    print(f"\n===== {b}: {len(g)} positions, {g.pnl.sum():+.0f}")
    tab(g, pd.cut(g.px, [0, .15, .3, .5, .7, .85, .95, 1]), "price"); tab(g, "k", "market"); tab(g, "c", "coin"); tab(g, np.where(g.yes.astype(object) == True, "Yes/Up", "No/Down"), "side")
    tab(g, pd.cut((g.e - g.t0 / 1000) / 60, [-1, 1, 2, 4, 7, 15, 30, 60, 180, 720, 1e6]), "minutes left at the first buy"); tab(g, [time.strftime("%d %a", ny(t)) for t in g.e], "day (New York)"); tab(g, [f"{ny(t).tm_hour // 4 * 4:02d}-{ny(t).tm_hour // 4 * 4 + 4:02d}" for t in g.e], "hours of the day (New York)")

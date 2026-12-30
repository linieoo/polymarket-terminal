"""The slow bots' real code (SlowBot.wants) on the books recorded since 22 December, 1-hour and 4-hour windows only: a look every 5 s, best offer only, filled at the next look if it is still within the limit.
Hedged = without what the coin's own move explains.    python real38.py SETS.json [first day] [last day]"""
import collections, gzip, json, math, os, pickle, re, sys, time
import multiprocessing as mp
import numpy as np
from scipy.stats import norm
sys.path.insert(0, "/home/user/polymarket-terminal/src")
from polysim.slow import Book, Market, Position, SlowBot, fee_of
A = "/home/user/audit/d/"; B = "/home/user/r30/b/exp/slow/books-202612"
FILES = [A + "slow1224/slow-books-20261222.jsonl.gz", A + "slow1224/slow-books-20261223.jsonl.gz", A + "judge1225/slow-books-20261224.jsonl.gz", A + "noon1225/slow-books-20261225.jsonl.gz"] + [f"{B}{d}.jsonl.gz" for d in range(26, 31)]
UD = re.compile(r"(btc|eth|sol|xrp)-updown-(1h|4h)-(\d+)")
def read(f):
    p = f"/home/user/r30/tape/{os.path.basename(f)}.pkl"
    if os.path.exists(p): return pickle.load(open(p, "rb"))
    out = []
    for l in gzip.open(f, "rt"):
        try: r = json.loads(l)
        except ValueError: continue
        out.append((r[0], r[1], {k: v for k, v in r[2].items() if "-updown-1h-" in k or "-updown-4h-" in k}))
    pickle.dump(out, open(p, "wb")); return out
class Sp:
    def exposure(s, m, now): return 0.0
def run(a):
    bot, kw = a; b = SlowBot.make(bot, **kw); M, hedge, last, todo, low, got = {}, collections.defaultdict(float), {}, [], 1000.0, {}
    spent = collections.defaultdict(float); spots = {c: Sp() for c in ("btc", "eth", "sol", "xrp")}; px, nb, top = {}, 0, 1000.0; fall = 0.0; cat = {}
    def own(): return b.cash + sum(x.shares * ((last[x.market.slug] if x.yes else 1 - last[x.market.slug])) for x in b.held.values())
    for t, sp, mk in LINES:
        ms, books, fair = {}, {}, {}
        for tok, x in b.held.items():  # the coin's own move since the last look
            s = x.market.slug; c = x.market.coin
            if sp.get(c) and px.get(c) and s in DLT: hedge[tok] += (1 if x.yes else -1) * x.shares * DLT[s] * math.log(sp[c] / px[c])
        for k, (f, bd, bu, ak, au) in mk.items():
            m = M.get(k)
            if m is None:
                c, kd, s = UD.match(k).groups(); m = M[k] = Market(k, k, k, c, 1.0, math.inf, int(s) + (3600 if kd == "1h" else 14400), k + "|Y", k + "|N", 0.01, kind=kd)
            last[k] = f; ms[k] = m; fair[k] = f; left = m.end - 40 - t
            V = VOL[m.coin]; i = min(max(np.searchsorted(V[0], t) - 1, 0), len(V[0]) - 1); DLT[k] = norm.pdf(norm.ppf(min(max(f, .003), .997))) / (V[1][i] * math.sqrt(max(left, 20))) if left > 20 else 0.0
            al = [(ak, au / ak)] if ak else []; bl = [(bd, bu / bd)] if bd else []
            books[m.yes] = Book(bids=bl, asks=al); books[m.no] = Book(bids=[(round(1 - p, 4), s) for p, s in al], asks=[(round(1 - p, 4), s) for p, s in bl])
        px = {**px, **{c: p for c, p in sp.items() if p}}
        for o in todo:
            m = o["market"]; tok = m.yes if o["yes"] else m.no; bk = books.get(tok)
            if not bk or not bk.asks or bk.asks[0][0] > o["limit"] + 1e-9: continue
            p, s = bk.asks[0]; n = min(o["usd"] / p, s)
            if n < 5: continue
            c = n * (p + fee_of(p, m.fee_rate)); b.cash -= c; x = b.held.get(tok); nb += 1; spent[tok] += c; cat[tok] = (m.coin, m.kind)
            if x: x.shares += n; x.cost += c
            else: b.held[tok] = Position(m, o["yes"], n, c)
            q = b.traded.get(m.slug, (0, 0.)); b.traded[m.slug] = (q[0] + 1, t)
        for tok, x in list(b.held.items()):
            if x.market.end + 60 < t: k = x.market.slug; y = float(last[k] > .5); v = x.shares * (y if x.yes else 1 - y); b.cash += v; got[tok] = v; b.held.pop(tok)
        low = min(low, b.cash); o_ = own(); top = max(top, o_); fall = max(fall, top - o_)
        todo = b.wants(t, ms, books, spots, fair, {})
    for tok in list(b.held): spent.pop(tok, None)  # still open at the end
    g = collections.defaultdict(lambda: [0, 0., 0., 0.]); byend = collections.defaultdict(float)
    for tok, c in spent.items():
        r = got[tok] - c; h = r - hedge[tok]; k = tok[:-2]; byend[M[k].end] += h
        for key in ("all", "%s %s" % cat[tok]): q = g[key]; q[0] += 1; q[1] += c; q[2] += r; q[3] += h
    e = np.array(list(byend.values())); T = e.sum() / math.sqrt((e ** 2).sum()) if len(e) else 0
    return f"{bot:6s} {nb:4d} buys, {g['all'][0]} sides ${g['all'][1]:.0f}: raw {g['all'][2]:+.0f}, hedged {g['all'][3]:+.0f} = {100 * g['all'][3] / max(g['all'][1], 1):+.1f}% (t {T:+.1f} over {len(e)} ends), deepest fall {fall:.0f}, least cash {low:.0f}\n       " + " | ".join(f"{k} {v[0]} ${v[1]:.0f} {v[2]:+.0f}/{v[3]:+.0f} {100 * v[3] / v[1]:+.0f}%" for k, v in sorted(g.items()) if k != "all")
if __name__ == "__main__":
    t0 = time.time(); SETS = json.load(open(sys.argv[1])); d0, d1 = (int(x) for x in (sys.argv[2:4] + ["22", "30"][len(sys.argv) - 2:])); mp.set_start_method("fork", force=True)
    with mp.Pool(4) as pool: parts = pool.map(read, [f for f in FILES if d0 <= int(f[-11:-9]) <= d1])
    seen, LINES = set(), []
    for r in sorted((r for p in parts for r in p), key=lambda r: r[0]):
        if r[0] not in seen and r[2]: seen.add(r[0]); LINES.append(r)
    VOL, DLT = {}, {}
    for c in ("btc", "eth", "sol", "xrp"):
        v = np.array([(t, sp[c]) for t, sp, _ in LINES if sp.get(c)]); r = np.r_[0, np.diff(np.log(v[:, 1]))]; dt = np.r_[5, np.diff(v[:, 0])]; ok = dt < 60; r2 = np.cumsum(np.where(ok, r * r, 0)); T = np.cumsum(np.where(ok, dt, 0)); n = 720
        VOL[c] = (v[:, 0], np.sqrt(np.maximum((r2 - np.r_[np.zeros(n), r2[:-n]]) / np.maximum(T - np.r_[np.zeros(n), T[:-n]], 60), 1e-12)))
    print(len(LINES), "looks", time.strftime("%d %b %H:%M", time.gmtime(LINES[0][0])), "to", time.strftime("%d %b %H:%M", time.gmtime(LINES[-1][0])), "UTC,", round(time.time() - t0), "s", flush=True)
    with mp.Pool(4) as pool:
        for r in pool.imap(run, list(SETS.items())): print(r, flush=True)
    print(round(time.time() - t0), "s")

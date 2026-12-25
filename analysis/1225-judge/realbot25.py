"""The real bot code (SlowBot.wants / exits) on the 53-hour tape: one look every 5 s, fills at the best offer of the same look (late=0) or of the next one if it is still within the limit (late=1), leftovers at the real result."""
import os, sys, json, math, time, collections, gzip, glob
sys.path.insert(0, "/home/user/polymarket-terminal/src"); sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); os.chdir(os.environ.get("RES", "/home/user/slowcheck"))
import numpy as np, tape
from polysim.slow import Book, Market, Position, SlowBot, fee_of
tape.D = os.environ.get("TD", "/home/user/audit/d/slow1224"); os.environ["TAPE"] = "slow-books-"
W = json.load(open("results.json")); FEE = lambda c, k: .05 if (c, k) == ("btc", "15m") else .01
SETS = json.load(open(os.path.join("/home/user/slow25", sys.argv[1]))); KINDS = {"noon", "daily", "1d", "strikes", "1h", "4h", "15m"}
class Sp:  # the coin's part of a market's price, from the tape's own prices
    def __init__(s): s.d = {}
    def exposure(s, m, now): return s.d.get(m.slug, 0.) * .01
def run(a):
    bot, kw, late = a; b = SlowBot.make(bot, **kw); kinds = set(kw.get("kinds", "noon").split(",")); M = {}; END = {}; last = {}; pnl = collections.defaultdict(float); put = 0.; nb = ns = 0; todo = []; lo_cash = b.cash; byside = collections.defaultdict(lambda: [0, 0., 0.]); cost = {}
    for t, sp, mk in LINES:
        spots = {c: Sp() for c in ("btc", "eth", "sol", "xrp")}; ms, books, fair = {}, {}, {}
        for k, (f, bd, bu, a_, au) in mk.items():
            m = M.get(k)
            if m is None:
                c, kd = tape.kind(k); kd = "noon" if kd in ("daily", "1d") else kd
                m = M[k] = Market(k, k, k, c, 1.0, math.inf, tape.end_of(k), k + "|Y", k + "|N", FEE(c, kd), kind=kd)
            last[k] = f
            if m.kind not in kinds: continue
            ms[k] = m; fair[k] = f; spots[m.coin].d[k] = DEL.get((k, t), 0.)
            A = [(a_, au / a_)] if a_ else []; B = [(bd, bu / bd)] if bd else []
            books[m.yes] = Book(bids=B, asks=A); books[m.no] = Book(bids=[(round(1 - p, 4), s) for p, s in A], asks=[(round(1 - p, 4), s) for p, s in B])
        def buy(o):
            nonlocal put, nb
            m = o["market"]; tok = m.yes if o["yes"] else m.no; bk = books.get(tok)
            if not bk or not bk.asks or bk.asks[0][0] > o["limit"] + 1e-9: return
            p, s = bk.asks[0]; n = min(o["usd"] / p, s)
            if n < 5: return
            c = n * (p + fee_of(p, m.fee_rate)); b.cash -= c; x = b.held.get(tok)
            if x: x.shares += n; x.cost += c
            else: b.held[tok] = Position(m, o["yes"], n, c)
            q = b.traded.get(m.slug, (0, 0.)); b.traded[m.slug] = (q[0] + 1, t); put += n * p; nb += 1; cost.setdefault(tok, [m.kind, p >= .5, 0., 0.]); cost[tok][2] += n * p; cost[tok][3] -= c
        def sell(o):
            nonlocal ns
            x = o["position"]; tok = x.token; bk = books.get(tok)
            if tok not in b.held or not bk or not bk.bids or bk.bids[0][0] < o["bid"] - 1e-9: return
            p, s = bk.bids[0]; n = min(x.shares, s); g = n * (p - fee_of(p, x.market.fee_rate)); b.cash += g; cost[tok][3] += g; x.cost *= 1 - n / x.shares; x.shares -= n; ns += 1
            if x.shares < 1e-6: b.held.pop(tok)
        for f_, o in todo: f_(o)
        todo = []
        for tok, x in list(b.held.items()):
            if x.market.end + 60 < t:
                k = x.market.slug; y = W.get(k, None); y = float(np.clip(last[k], 0, 1)) if y is None else y; v = x.shares * (y if x.yes else 1 - y); b.cash += v; cost[tok][3] += v; b.held.pop(tok)
        lo_cash = min(lo_cash, b.cash)
        for f_, os_ in ((sell, b.exits(t, books, fair)), (buy, b.wants(t, ms, books, spots, fair, {}))):
            for o in os_: todo.append((f_, o)) if late else f_(o)
    for tok, x in list(b.held.items()):
        k = x.market.slug; y = W.get(k); y = float(np.clip(last[k], 0, 1)) if y is None else y; v = x.shares * (y if x.yes else 1 - y); b.cash += v; cost[tok][3] += v
    for kd, lead, pu, g in cost.values(): c = byside[kd + (" leader" if lead else " behind")]; c[0] += 1; c[1] += pu; c[2] += g
    ends = collections.defaultdict(float); days = collections.defaultdict(float)
    for tok, (kd, lead, pu, g) in cost.items(): e = M[tok[:-2]].end; ends[e] += g; days[time.strftime("%d", time.gmtime(e - 5 * 3600))] += g
    top = sorted(ends.values())
    return f"{bot:5s}{' 5 s late' if late else ' at once '} {nb:4d} buys ${put:6.0f}, {ns:3d} sales: {b.cash-1000:+8.1f} (least cash {lo_cash:4.0f}; best end {top[-1]:+.0f}, worst {top[0]:+.0f}) | by day " + " ".join(f"{d}:{v:+.0f}" for d, v in sorted(days.items())) + " | " + ", ".join(f"{k} {n}x ${p:.0f} {g:+.0f}" for k, (n, p, g) in sorted(byside.items()))
if __name__ == "__main__":
    t0 = time.time(); tape.vols(); LINES = sorted(([r[0], r[1], {k: v for k, v in r[2].items() if tape.kind(k)[1] in KINDS}] for r in tape.lines() if float(os.environ.get("FROM", 0)) <= r[0]), key=lambda r: r[0])
    T = collections.defaultdict(list)
    for t, sp, mk in LINES:
        for k, v in mk.items(): T[k].append((t, sp[tape.kind(k)[0]], v[0]))
    DEL = {}
    for k, v in T.items():
        A = np.array(v, float); d = tape.deltas(A[:, 0], A[:, 1], A[:, 2], k)
        for x, y in zip(A[:, 0], d): DEL[k, x] = float(y)
    print(len(LINES), "looks", len(T), "markets", round(time.time() - t0), "s", flush=True)
    import multiprocessing as mp; mp.set_start_method("fork", force=True)
    with mp.Pool(4) as pool:
        for r in pool.imap(run, [(b, kw, l) for b, kw in SETS.items() for l in (0, 1)]): print(r, flush=True)
    print(round(time.time() - t0), "s")

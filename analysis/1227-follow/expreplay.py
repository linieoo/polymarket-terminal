"""The bots' real code (ExpertBot: follows, wants, exits, the desk's fills) on past trades: every trade by somebody else on a followed side is an offer of its size at its price; what sellers got is the bid.
expreplay.py DIR OUT [FROM yyyy-mm-dd] [NAME=setting:value,setting:value ...]   prints a line per bot"""
import heapq, json, sys, tempfile, time; sys.path.insert(0, "/home/user/polymarket-terminal/src")
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
from polysim.desk import Desk
from polysim.experts import ExpertBot, Question, Signal, Signals
from polysim.slowfeed import Book
D, O = Path(sys.argv[1]), Path(sys.argv[2]); FROM = pd.Timestamp(sys.argv[3] if len(sys.argv) > 3 else "2026-02-01").timestamp(); DAY = 86400.
class Mem:
    def __init__(self): self.rows = []
    def write(self, r): self.rows.append(r)
    def flush(self): pass
class Sim(Desk):
    market, strategy, name, letter = Question, "E", "e", "e"
    def __init__(self, bots): self.bots = {b.bot_id: b for b in bots}; self.n, self.now, self.sink = 0, 0., Mem(); self.clock = lambda: self.now
def main(specs):
    T = pd.read_pickle(D / "trades.pkl"); T = T[(T.usd > .01) & T.c.between(.001, .999) & T.won.notna()]; EV = pd.read_pickle(D / "events.pkl").set_index("ev"); s = pd.read_pickle(O / "sig.pkl"); s = s[(s.skill >= 1) & (s.n >= 5) & s.won.notna()]
    import gzip; rate = {(i, j): m[6] for i, e in enumerate(json.loads(x) for x in gzip.open(D / "events.jsonl.gz", "rt")) for j, m in enumerate(e["m"])}
    bots = [ExpertBot.make(k, **v) for k, v in specs.items()]; sim = Sim(bots); sig = Signals(Path("/nonexistent")); mk = set(zip(s.ev, s.mk)); key = T.ev.astype("int64") * 1000 + T.mk; T = T[key.isin({a * 1000 + b for a, b in mk})].sort_values("ts", kind="stable"); T = T[T.ts >= FROM - 60 * DAY]
    S = {(ev, m, sd, w): (sk, n) for ev, m, sd, w, sk, n in zip(s.ev, s.mk, s.side, s.w, s.skill, s.n)}; first = {(ev, m, sd, w): t for ev, m, sd, w, t in zip(s.ev, s.mk, s.side, s.w, s.ts)}; Q, bid, buyers = {}, {}, defaultdict(set); ends = []; opened = set(); pnl = defaultdict(list); eq = {b.bot_id: [] for b in bots}; t0 = time.time()
    slugs, kinds, end, done, vol = EV.slug.to_dict(), EV["cat"].to_dict(), EV.end.to_dict(), EV.done.to_dict(), EV.volume.to_dict(); won = {}
    def close(until):
        while ends and ends[0][0] <= until:
            t, ev, m = heapq.heappop(ends)
            for b in bots:
                for tok in (f"{ev}-{m}-0", f"{ev}-{m}-1"):
                    if tok in b.held: x = b.held.pop(tok); pay = x.shares * won[tok]; b.cash += pay; pnl[b.bot_id].append((t, pay - x.cost, x.cost, ev, x.since))
    for ev, m, sd, c, usd, ts, w, bought, wn in zip(*(T[k].to_numpy() for k in ("ev", "mk", "side", "c", "usd", "ts", "w", "bought", "won"))):
        ts = float(ts); close(ts); tok, oth = f"{ev}-{m}-{sd}", f"{ev}-{m}-{1 - sd}"; c = round(float(c), 4); sim.now = ts; new = first.get((ev, m, sd, w)) == ts and bought and (ev, m, sd, w) not in opened
        if tok not in Q:
            e_ = end[ev]; q = Question(f"{slugs[ev]}-{m}", f"{ev}-{m}", slugs[ev], kinds[ev], str(m), e_ if e_ == e_ else 4102444800., f"{ev}-{m}-0", f"{ev}-{m}-1", rate.get((ev, m), .01), float(min(vol[ev], 400_000))); Q[tok], Q[oth] = (q, sd == 0), (q, sd == 1); won[tok], won[oth] = float(wn), 1 - float(wn); heapq.heappush(ends, (done[ev] if done[ev] == done[ev] else ts, ev, m))
        bid[oth] = 1 - c  # who goes for this side at c sold the other one at 1 - c
        q, yes = Q[tok]
        if ts >= FROM and tok in sig.where and any(ts - x.at >= 30 for x in sig.of.get(tok, ())) and w not in buyers[tok]:
            book = Book([], [(c, float(usd) / c)])
            for b in bots:
                for o in b.wants(ts, [tok], sig, {tok: book}): b.had.pop(tok, None); sim._fill(b, o, book); b.had.pop(tok, None)
        for b in bots:
            if b.sells and oth in b.held:
                x = b.held[oth]; bk = {oth: Book([(1 - c, 1e9)], [(1 - c + .01, 1.)])}
                for o in b.exits(ts, bk):
                    paid, cash = x.cost, b.cash; sim._fill(b, o, bk[oth]); pnl[b.bot_id].append((ts, b.cash - cash - paid, paid, ev, x.since))
        if new:
            sk, n = S.get((ev, m, sd, w), (0, 0)); opened.add((ev, m, sd, w))
            if sk >= 1: sig._keep(q, yes, Signal(int(w), c, float(usd), ts, float(sk), int(n))); buyers[tok].add(w)
    close(1e18); print(round(time.time() - t0), "s,", sig.count, "signals")
    for b in bots:
        L = pd.DataFrame(pnl[b.bot_id], columns=["t", "pn", "cost", "ev", "since"]).sort_values("t"); days = (L.t.max() - FROM) / DAY; cu = L.pn.cumsum(); wk = L.groupby(L.t // (7 * DAY)).pn.sum(); cut = pd.Timestamp("2026-09-18").timestamp(); late = L[L.t > cut]
        print(f"{b.bot_id:10s} {len(L):5d} positions of ${L.cost.mean():5.1f}: {100 * L.pn.sum() / L.cost.sum():+5.1f}%, ${L.pn.sum():+6.0f} = ${L.pn.sum() / days:+5.1f} a day (since 18 Sep {late.pn.sum() / ((L.t.max() - cut) / DAY):+5.1f}), worst fall ${(cu.cummax() - cu).max():4.0f}, weeks up {(wk > 0).sum()}/{len(wk)}, won {100 * (L.pn > 0).mean():.0f}%, held {((L.t - L.since) / DAY).median():.1f} d, {L.ev.nunique()} questions"); L.to_pickle(O / f"replay_{b.bot_id}.pkl")
if __name__ == "__main__":
    specs = {}
    for a in sys.argv[4:]:
        k, _, v = a.partition("="); specs[k] = {n: x.replace("+", ",") for n, x in (x.split(":") for x in v.split(",") if x)}
    main(specs or {"e1": {"due_max_d": 30}})

"""Are some kinds of bets on games priced wrongly for everybody? Every token once, at the average price of its buys in the last 3 hours before the start, by kind of market and price.   sport5.py DIR"""
import io, contextlib, sys
with contextlib.redirect_stdout(io.StringIO()): from sport2 import *
T["left"] = (T.start - T.ts) / 3600; k = M.set_index(["ev", "mk"]).kind; T["kind"] = k.reindex(pd.MultiIndex.from_arrays([T.ev, T.mk])).to_numpy(); T["sport"] = T.ev.map(G.sport); mid = T.ts.median()
A = T[T.left.between(0, 3)].groupby("tok").agg(ev=("ev", "first"), kind=("kind", "first"), sport=("sport", "first"), c=("c", "mean"), won=("won", "first"), rate=("rate", "first"), ts=("ts", "first"), n=("c", "size"), side=("side", "first"), usd=("usd", "sum")).reset_index(); A["pn"] = gain(A.c, A.won, A.rate); A["raw"] = A.won - A.c; print(len(A), "tokens,", round(100 * A.raw.mean(), 2), "c a share before fees,", round(100 * A.pn.mean(), 2), "after")
def show(by, least=250):
    for key, g in A.groupby(by, observed=True):
        q = g.groupby("ev").pn.agg(["sum", "size"]); 
        if len(g) < least: continue
        r = q["sum"]; t = r.mean() / r.std() * len(r) ** .5; a, b = g[g.ts < mid].pn.mean(), g[g.ts >= mid].pn.mean()
        if abs(t) > 2 and g.pn.mean() > 0: print(f"  {str(key):62s} {len(g):6d} tokens at {g.c.mean():.2f}: {100 * g.pn.mean():+5.2f}c a share after fees (t {t:+.1f}), halves {100 * a:+.2f} {100 * b:+.2f}")
A["p"] = pd.cut(A.c, [0, .1, .2, .35, .5, .65, .8, .9, 1]); print("everything with a gain and |t| > 2:"); show(["kind", "p"]); show(["sport", "p"]); show(["sport", "kind"]); show(["sport", "kind", "p"], 150); show(["sport", "kind", "side"], 150); print("by price, all:"); [print(f"  {str(p):12s} {len(g):6d} {100 * g.raw.mean():+.2f}c before, {100 * g.pn.mean():+.2f}c after fees") for p, g in A.groupby("p", observed=True)]

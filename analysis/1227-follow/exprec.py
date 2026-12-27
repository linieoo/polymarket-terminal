"""Every finished event of the study through the bots' own results(): OUT/rows.pkl (event, wallet, three results) and OUT/record.db, the record the bots start with.   exprec.py DIR OUT"""
import gzip, json, sys, time; sys.path.insert(0, "/home/user/polymarket-terminal/src")
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
from polysim.experts import Record, Trade, results
D, O = Path(sys.argv[1]), Path(sys.argv[2])
def work(part):
    T = pd.read_pickle(D / "trades.pkl"); T = T[(T.ev % 4 == part) & T.won.notna()]; out = []; rate = {(i, j): m[6] for i, e in enumerate(json.loads(x) for x in gzip.open(D / "events.jsonl.gz", "rt")) if i % 4 == part for j, m in enumerate(e["m"])}
    for ev, g in T.groupby("ev"):
        g = g.iloc[::-1]; won = g.drop_duplicates("mk"); mk = {str(m): (float(w if s == 0 else 1 - w), rate[ev, m]) for m, s, w in zip(won.mk, won.side, won.won)}
        r = results([Trade(str(m), int(s), float(c), float(u) / float(c), int(t), int(w), bool(b)) for m, s, c, u, t, w, b in zip(g.mk, g.side, g.c, g.usd, g.ts, g.w, g.bought) if u > 0], mk)
        out += [(ev, w, x[0], np.nan if x[1] is None else x[1], np.nan if x[2] is None else x[2]) for w, x in r.items()]
    return out
if __name__ == "__main__":
    t0 = time.time()
    with Pool(4) as p: rows = [x for y in p.map(work, range(4)) for x in y]
    R = pd.DataFrame(rows, columns="ev w own staked later".split()); R.to_pickle(O / "rows.pkl"); print(len(R), "rows", round(time.time() - t0), "s")
    E = [json.loads(x) for x in gzip.open(D / "events.jsonl.gz", "rt")]; names = [int(x, 16) for x in (D / "wallets.txt").read_text().split("\n")]; EV = pd.read_pickle(D / "events.pkl").set_index("ev"); (O / "record.db").unlink(missing_ok=True); r = Record(O / "record.db"); r.db.execute("PRAGMA synchronous = OFF"); N = lambda v: None if v != v else float(v)
    for ev, g in R.groupby("ev"): r.add(int(E[ev]["id"]), float(EV.done[ev]), {names[w]: [float(a), N(b), N(c)] for w, a, b, c in zip(g.w, g.own, g.staked, g.later)})
    for ev in set(range(len(E))) - set(R.ev): r.add(int(E[ev]["id"]), float(EV.done[ev]), {})
    r.db.execute("VACUUM"); x = r.experts(1.25, 10); print(len(r.events()), "events;", len(x), "wallets of 1.25+,", sum(s >= 2 for s, _ in x.values()), "of 2+; file", round((O / "record.db").stat().st_size / 1e6, 1), "MB", round(time.time() - t0), "s")

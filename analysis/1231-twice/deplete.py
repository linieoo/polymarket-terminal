"""How much of what a slow bot bought had it already taken before?  The tape of best offers (a row every 5 s near the end, 30 s before) with the simulator's own depletion rule
of the fast bots: what we took stays taken until the real offer at that price shrinks below it or goes away."""
import pandas as pd, numpy as np, gzip, orjson, io, subprocess, collections, sys
from concurrent.futures import ProcessPoolExecutor
D = pd.read_pickle("twice.pkl"); P = pd.read_pickle("/home/user/r32/out/all.pkl").drop_duplicates(["bot", "asset"]).set_index(["bot", "asset"])
D["slug"] = [P.slug.get((b, a)) for b, a in zip(D.bot, D.asset)]; D["yes"] = [P.yes.get((b, a)) for b, a in zip(D.bot, D.asset)]
fs = [l.split("\t")[1] for l in subprocess.run(["git", "-C", "/home/user/ad", "ls-tree", "-r", "origin/audit-data"], capture_output=True, text=True).stdout.splitlines() if "books-202612" in l and l.endswith(".jsonl.gz") and any(k in l for k in ("slow1224/", "exp/slow/", "judge1225/slow-books"))]
W = set(D.slug.dropna())
def one(f):
    b = subprocess.run(["git", "-C", "/home/user/ad", "show", f"origin/audit-data:{f}"], capture_output=True).stdout; out = []
    try:
        for l in gzip.open(io.BytesIO(b)):
            x = orjson.loads(l)
            for k, v in x[2].items():
                if k in W and v[3] is not None or k in W and v[1] is not None: out.append((k, x[0], v[1], v[2], v[3], v[4], "far" in f))
    except EOFError: pass
    return f, out
if __name__ == "__main__":
    T = collections.defaultdict(list)
    with ProcessPoolExecutor(4) as ex:
        for f, o in ex.map(one, fs):
            for k, *r in o: T[k].append(r)
    for k in T: T[k].sort(key=lambda r: r[0])
    pd.to_pickle(dict(T), "tape_all.pkl"); print(len(T), "markets on tape of", len(W))

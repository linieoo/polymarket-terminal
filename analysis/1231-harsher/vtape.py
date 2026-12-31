"""The tape of best offers for the markets that v4b bought, 22-30 Dec, from the originals (only 10 AM - noon New York)."""
import pandas as pd, gzip, orjson, io, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
F, S, M = pd.read_pickle("v4b.pkl"); want = {x["slug"] for x in F}
fs = [l.split("\t")[1] for l in subprocess.run(["git", "-C", "/home/user/ad", "ls-tree", "-r", "origin/audit-data"], capture_output=True, text=True).stdout.splitlines() if "books-202612" in l and l.endswith(".jsonl.gz") and "far-books" not in l and ("slow1224/" in l or "slowbooks/" in l or "exp/slow/" in l or "judge1225/slow-books" in l)]
def one(f):
    b = subprocess.run(["git", "-C", "/home/user/ad", "show", f"origin/audit-data:{f}"], capture_output=True).stdout; out = []
    try:
        for l in gzip.open(io.BytesIO(b)):
            x = orjson.loads(l)
            if 14.9 <= (x[0] % 86400) / 3600 <= 17.0:
                r = {k: v for k, v in x[2].items() if k in want}
                if r: out.append((x[0], r))
    except EOFError: pass
    return f, out
if __name__ == "__main__":
    T = {}
    with ProcessPoolExecutor(4) as ex:
        for f, o in ex.map(one, fs): print(f, len(o)); T.update(dict(o))
    pd.to_pickle(sorted(T.items()), "vtape.pkl"); print(len(T))

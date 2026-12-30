"""The experts buy 4.5c under the middle of the book: with resting bids.  What if we rest a bid, too?  Filled when the best offer comes down to it or the best bid falls under it (then everybody at our price was served)."""
import gzip, json, sys, glob, collections, numpy as np, pandas as pd, re
D = sys.argv[1]; T = collections.defaultdict(list); 
for f in sorted(glob.glob(D + "/views-*.jsonl.gz")):
    for l in gzip.open(f, "rt"):
        try: r = json.loads(l)
        except ValueError: continue
        for t, (b, a) in r["tops"].items(): T[t].append((r["ts"], b[0] if b else 0, a[0] if a else 1))
T = {k: np.array(sorted(v), float) for k, v in T.items()}; R = pd.read_pickle("/home/user/r30/out/exp30.pkl"); W = {}
for l in gzip.open("/home/user/r30/d/tele-experts.jsonl.gz", "rt"):
    if '"settlement"' in l: d = json.loads(l); W[d["asset"]] = 1.0 if d["winner"] else 0.0
def test(S, price, hours=24):
    out = []
    for r in S.itertuples():
        V = T[r.tok]; i = np.searchsorted(V[:, 0], r.ts); b0, a0 = V[i, 1:]; q = price(r, b0, a0)
        if q is None or not .03 <= q <= .95 or q >= a0: out.append((r.slug, 0, np.nan, np.nan)); continue
        A = V[i + 1:]; A = A[A[:, 0] <= r.ts + hours * 3600]; hit = (A[:, 2] <= q + 1e-9) | ((A[:, 1] < q - 1e-9) & (b0 >= q - 1e-9)); k = np.argmax(hit) if hit.any() else -1
        if k < 0: out.append((r.slug, 0, np.nan, np.nan)); continue
        last = W.get(r.tok, (V[-1, 1] + V[-1, 2]) / 2); out.append((r.slug, 1, q, last - q))
    X = pd.DataFrame(out, columns="slug hit q g".split()); h = X[X.hit == 1]
    if len(h) < 5: return "few"
    ev = (h.g / h.q).groupby(h.slug.map(lambda s: re.sub(r"[-0-9a-z]{0,12}$", "", s)[:38])).mean(); return f"{len(h):3d} of {len(X)} filled, now {100 * h.g.mean():+5.1f}c = {100 * (h.g / h.q).mean():+5.1f}% (t by event {ev.mean() / ev.std() * len(ev) ** .5:+.1f}, {len(ev)}), median {100 * h.g.median():+.1f}c"
live = R.kind.isin(["tweets", "mentions"])
for n, S in (("experts, slow kinds", R[R.good & ~live]), ("skill 1-2, slow kinds", R[~R.good & ~live]), ("experts, tweets and mentions", R[R.good & live])):
    print("==", n)
    for m, f in (("at his price", lambda r, b, a: r.p), ("1c under his price", lambda r, b, a: r.p - .01), ("at the best bid", lambda r, b, a: b), ("middle - 1c", lambda r, b, a: round((a + b) / 2 - .01, 3)), ("middle - 2c", lambda r, b, a: round((a + b) / 2 - .02, 3)), ("middle - 3c", lambda r, b, a: round((a + b) / 2 - .03, 3)), ("middle - 5c", lambda r, b, a: round((a + b) / 2 - .05, 3))): print(f"  bid {m:20} {test(S, f)}")

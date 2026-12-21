import pandas as pd, numpy as np, json, glob
from pxlib import zread, D
P = pd.concat([zread(p) for p in glob.glob(f"{D}/audit2/prints-20261221-19*.zst")])
tok = json.load(open(f"{D}/audit2/tokens.json")); short = {k[-10:]: v for k, v in tok.items()}
P["asset"] = P.asset.astype(str).str.zfill(10)
P["slug"] = P.asset.map(lambda a: (short.get(a) or [None])[0]); P["oi"] = P.asset.map(lambda a: (short.get(a) or [None, None])[1])
print("prints", len(P), "with slug", P.slug.notna().mean(), "lag ms", (P.recv_ms - P.ts).describe(percentiles=[.5, .9, .99]).round(0).to_dict())
P5 = P[P.slug.fillna("").str.contains("-5m-")].copy(); P5["outcome"] = np.where(P5.oi == 0, "Up", "Down")
T = pd.read_pickle("T.pkl"); T = T[T.slug.isin(P5.slug.unique())]
print("per slug prints vs trades"); 
a = P5.groupby("slug")["size"].agg(["size", "sum"]); b = T.groupby("slug")["size"].agg(["size", "sum"]); print(a.join(b, rsuffix="_wt").head(14).round(0).to_string())
# match on slug, outcome, price, size: ts difference
P5["k"] = P5.slug + P5.outcome + P5.price.round(4).astype(str) + P5["size"].round(2).astype(str) + P5.side
T["k"] = T.slug + T.outcome + T.price.round(4).astype(str) + T["size"].round(2).astype(str) + T.side.str[0]
u = P5.drop_duplicates("k", keep=False).merge(T.drop_duplicates("k", keep=False)[["k", "ts"]], on="k", suffixes=("", "_w"))
d = u.ts / 1000 - u.ts_w; print("matched", len(u), "print ts - trade ts (s)", d.describe(percentiles=[.01, .1, .5, .9, .99]).round(2).to_dict())

"""All looks of the hourly Bitcoin market (five offers each) that the fast service logged, 21-31 Dec, at their full pace."""
import pandas as pd, glob, io, subprocess, zstandard, os
fs = sorted(glob.glob("/home/user/audit/d/alltrades1226/feat-*.csv.zst") + glob.glob("/home/user/r30/d/feat-*.csv.zst") + glob.glob("/home/user/r31/d/feat-*.csv.zst") + glob.glob("/home/user/r32/d/feat-*.csv.zst"))
out = []
for f in fs:
    for a in pd.read_csv(f, chunksize=400000): out.append(a[a.series == "1h"].assign(src=os.path.basename(f)))
A = pd.concat(out).sort_values("ts"); print(len(A), A.columns.tolist()); A.to_pickle("feat1h.pkl")
d = A.groupby("start").ts.diff(); print("step between looks (ms):", d.describe(percentiles=[.1, .5, .9]).round(0).to_dict()); print(A.groupby("src").agg(n=("ts", "size"), a=("ts", "min"), b=("ts", "max")).assign(a=lambda x: pd.to_datetime(x.a, unit="ms"), b=lambda x: pd.to_datetime(x.b, unit="ms")).to_string())
print(A.tail(1).T.to_string()[:2500])

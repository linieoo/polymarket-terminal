import pandas as pd, numpy as np, glob, json
A = "/home/user/ad/analysis/"
fs = [pd.read_csv(A + d + "/features.csv.gz") for d in ("1218f", "1218b", "1219")]
F = pd.concat(fs, ignore_index=True)
F = F[(F.bot == "a1") & (F.series == "5m")].drop_duplicates(["run", "ts", "window"])
ws = [pd.read_csv(A + d + "/windows.csv.gz") for d in ("1218f", "1218b", "1219")]
W = pd.concat(ws, ignore_index=True)
win = W.dropna(subset=["winner"]).drop_duplicates("window").set_index("window")["winner"]
F["winner"] = F.window.map(win)
F["start"] = F.window.str.rsplit("-", n=1).str[1].astype(int)
F = F.sort_values(["start", "ts"]).reset_index(drop=True)
print(F.shape, F.start.nunique(), F.winner.isna().mean())
print(pd.to_datetime(F.start.min(), unit="s"), pd.to_datetime(F.start.max(), unit="s"))
F.to_pickle("F1.pkl")
print(F.describe().T[["count", "mean", "min", "50%", "max"]].to_string())

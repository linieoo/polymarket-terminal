"""h bots: real fair price (from the limit the bot sent), edge at the fill, results by edge, price, time left, side, hour.  python hdeep.py OUTDIR"""
import sys, io, glob, gzip, json, re, time, numpy as np, pandas as pd, zstandard
O = sys.argv[1]; D = "/home/user/audit/d/alltrades1226"
def csv(f): return pd.read_csv(io.BytesIO(zstandard.ZstdDecompressor().stream_reader(open(f, "rb")).read()), dtype={"order_id": str, "did": str})
ords, par = [], {}
for f in sorted(glob.glob(D + "/orders-*.csv.zst")):
    r = f.split("orders-")[1][:15]; o = csv(f); o["run"] = r; ords.append(o)
    t = json.load(gzip.open(f"{D}/tele-{r}.json.gz")); par[r] = {b: x["params"] for b, x in t["params"].items()}
A = pd.concat(ords, ignore_index=True); A.to_pickle(O + "/orders.pkl"); pd.to_pickle(par, O + "/params.pkl")
B = pd.read_pickle(O + "/buys.pkl"); P = pd.read_pickle(O + "/pos.pkl"); k = P.set_index(["svc", "run", "bot", "asset"])[["win", "yes", "tend"]]
b = B[(B.svc == "fast") & B.bot.str.match(r"^[hgl]\d")].merge(A[["run", "bot", "order_id", "ts", "ask", "limit", "z", "p_up", "outcome", "book_age_ms", "window", "send_ts", "answer_ts"]].rename(columns={"ts": "dts", "limit": "lim", "z": "zz"}), left_on=["run", "bot", "oid"] if "oid" in B else ["run", "bot", "tid"], right_on=["run", "bot", "order_id"], how="left") if "oid" in B else None
print(B.columns.tolist())

"""The slow questions over $400,000 as a data set for analysis/1227-follow/expreplay.py: buys since 1 November, skill from the record of the smaller questions at that moment (as e12 does it live). What isn't over yet counts at its last price.
bigslow.py SPORT_DIR SLOW_DIR OUT"""
import gzip, json, sys; sys.path[:0] = ["/home/user/polymarket-terminal/src", "/home/user/ad/analysis/1227-follow"]
from pathlib import Path
import numpy as np, pandas as pd
from polysim.experts import kind_of
S, L, O = map(Path, sys.argv[1:4]); T = pd.read_pickle(S / "T.pkl"); T = T[T.game == 0].copy(); G = pd.read_pickle(S / "G.pkl"); ids = np.sort(T.ev.unique()); new = {e: i for i, e in enumerate(ids)}; f = S / "events-slim.jsonl.gz"
E = [json.loads(x) for i, x in enumerate(gzip.open(f if f.exists() else S / "events.jsonl.gz")) if i in new]; end = T.ts.max()
with gzip.open(O / "events.jsonl.gz", "wt") as h: [h.write(json.dumps(e) + "\n") for e in E]
T["ev"] = T.ev.map(new); old = {w: i for i, w in enumerate((L / "wallets.txt").read_text().split("\n"))}; names = (S / "wallets.txt").read_text().split(); ref = np.array([old.get(w, len(old) + i) for i, w in enumerate(names)]); T["w"] = ref[T.w]; print("wallets seen in both:", sum(w in old for w in names), "of", len(names))
last = T.sort_values("ts").groupby(["ev", "mk"]).tail(1).set_index(["ev", "mk"]); a = np.where(last.side == 0, last.c, 1 - last.c); mark = pd.Series(a, last.index).reindex(pd.MultiIndex.from_arrays([T.ev, T.mk])).to_numpy(); T["open"] = T.won.isna(); T["won"] = np.where(T.open, np.where(T.side == 0, mark, 1 - mark), T.won).astype("float32"); T["bought"] = 1; T["fee"] = T.rate
T[["ev", "mk", "side", "c", "usd", "ts", "w", "bought", "won", "fee", "open"]].to_pickle(O / "trades.pkl")
EV = pd.DataFrame([dict(ev=i, slug=e["slug"], cat=kind_of({"tags": [{"slug": t} for t in e["tags"]]}) or "other", end=float(e["end"] or np.nan), done=float(e["done"] or end), volume=e["v"]) for i, e in enumerate(E)]); EV.to_pickle(O / "events.pkl"); print(EV.cat.value_counts().to_dict())
from expskill import signals
t0 = pd.read_pickle(L / "trades.pkl"); t0 = t0[(t0.usd > .01) & t0.c.between(.001, .999)]; ev0 = pd.read_pickle(L / "events.pkl").set_index("ev"); _, C = signals(t0, ev0, pd.read_pickle(L / "r" / "rows.pkl"))
s = T[(T.usd >= 20) & T.c.between(.03, .95)].sort_values("ts", kind="stable").drop_duplicates(["ev", "mk", "side", "w"]); s = pd.merge_asof(s.drop(columns="done").assign(ts=s.ts.astype("float64"), w=s.w.astype("int32")), C.assign(w=C.w.astype("int32")), left_on="ts", right_on="done", by="w", allow_exact_matches=False); s["n"] = s.n.fillna(0); s["skill"] = s.skill.fillna(0.); s.drop(columns="done").to_pickle(O / "sig.pkl")
x = s[(s.skill >= 2) & (s.n >= 10)]; print(len(s), "first buys,", len(x), "by", x.w.nunique(), "experts in", x.ev.nunique(), "events,", round(len(x) / 57, 1), "a day; share of open:", round(x.open.mean(), 2))

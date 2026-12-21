"""Market + corrected model + book shape combined, fitted on other days only (leave one block of hours out); log loss and trading at the ask."""
import numpy as np, pandas as pd, lightgbm as lgb, warnings
from sklearn.linear_model import LogisticRegression
warnings.filterwarnings("ignore")
F = pd.read_pickle("F5.pkl").sort_values(["start", "ts"]).reset_index(drop=True)
F["sec"] = (F.ts // 1000).astype(int); F = F.drop_duplicates(["start", "sec"], keep="last").reset_index(drop=True)
F = F[F.mid.notna() & F.secs_left.between(8, 298)].copy()
lg = lambda p: np.log(p / (1 - p)); e = 2e-3
F["lm"] = lg(np.clip(F.mid, e, 1 - e)); F["zv"] = np.clip((F.m2 - F.K) / F.sdv, -6, 6); F["lp"] = lg(np.clip(F.pv, e, 1 - e))
F["im1"] = (F.b1s - F.a1s) / (F.b1s + F.a1s); F["im5"] = (F[[f"b{i}s" for i in range(1, 6)]].sum(axis=1) - F[[f"a{i}s" for i in range(1, 6)]].sum(axis=1)) / (F[[f"b{i}s" for i in range(1, 6)]].sum(axis=1) + F[[f"a{i}s" for i in range(1, 6)]].sum(axis=1))
g = F.groupby("start")
for d in (5, 20):
    F[f"dm{d}"] = F.mid - g.mid.shift(d); F[f"dl{d}"] = (F.lead - g.lead.shift(d)) / F.sdv
F["lv"] = np.log(F.v3); F["block"] = (F.start // 14400).astype(int)
F["w"] = 1 / g.ts.transform("size")
y = F.up.values
blocks = F.block.unique(); fold = {b: i % 5 for i, b in enumerate(blocks)}; F["fold"] = F.block.map(fold)
tb = pd.cut(F.secs_left, [8, 20, 40, 60, 90, 120, 180, 240, 298], labels=False)
P = {"book": np.clip(F.mid.values, e, 1 - e)}
P["logit book+z by time"] = np.zeros(len(F)); P["gbm"] = np.zeros(len(F)); P["logit book by time"] = np.zeros(len(F))
fe = ["lm", "zv", "lp", "secs_left", "im1", "im5", "dm5", "dm20", "dl5", "dl20", "lv"]
for k in range(5):
    tr = (F.fold != k).values; te = ~tr
    for b in range(8):
        a, c = tr & (tb == b).values, te & (tb == b).values
        X = F[["lm", "zv"]].values
        m = LogisticRegression(C=100, fit_intercept=False).fit(X[a], y[a], sample_weight=F.w.values[a] * 1e3); P["logit book+z by time"][c] = m.predict_proba(X[c])[:, 1]
        m = LogisticRegression(C=100, fit_intercept=False).fit(X[a][:, :1], y[a], sample_weight=F.w.values[a] * 1e3); P["logit book by time"][c] = m.predict_proba(X[c][:, :1])[:, 1]
    # gbm: learns a correction on top of the book, symmetric data (mirror every row)
    A = F.loc[tr, fe]; B = A.copy(); 
    for c_ in fe:
        if c_ not in ("secs_left", "lv"): B[c_] = -B[c_]
    X2 = pd.concat([A, B]); y2 = np.concatenate([y[tr], 1 - y[tr]]); w2 = np.concatenate([F.w.values[tr]] * 2)
    d = lgb.Dataset(X2, y2, weight=w2 / w2.mean(), init_score=X2.lm.values)
    m = lgb.train({"objective": "binary", "learning_rate": .03, "num_leaves": 8, "min_data_in_leaf": 4000, "feature_fraction": .7, "bagging_fraction": .5, "bagging_freq": 1, "lambda_l2": 50, "verbose": -1, "num_threads": 4}, d, 150)
    P["gbm"][te] = 1 / (1 + np.exp(-(m.predict(F.loc[te, fe], raw_score=True) + F.lm.values[te])))
L = pd.DataFrame({k: -(y * np.log(np.clip(v, 1e-3, .999)) + (1 - y) * np.log(1 - np.clip(v, 1e-3, .999))) for k, v in P.items()}); L["tb"] = tb.values; L["start"] = F.start.values; L["per"] = F.per.values
print(L.groupby("tb")[list(P)].mean().round(4).to_string())
for k in list(P)[1:]:
    for per in ("P1", "P2"):
        d = (L.book - L[k])[L.per == per].groupby(L.start).mean(); print(k, per, f"gain {d.mean():+.5f} t {d.mean() / d.std() * len(d) ** .5:+.2f}")
F["da"] = 1 - F.b1p; fee = lambda a: .05 * a * (1 - a)
for k in ("logit book+z by time", "gbm"):
    p = P[k]; eu = p - F.a1p - fee(F.a1p); ed = 1 - p - F.da - fee(F.da); side = (eu >= ed).values; ed_ = np.where(side, eu, ed); a = np.where(side, F.a1p, F.da)
    print("==", k)
    for tlo, thi in ((8, 60), (60, 120), (120, 298), (8, 298)):
        for thr in (.005, .01, .02, .03):
            ok = (ed_ >= thr) & F.secs_left.between(tlo, thi).values & (a > .03) & (a < .993)
            X = F[ok].assign(side=side[ok], a=a[ok]).drop_duplicates("start"); won = np.where(X.side, X.up, 1 - X.up); r = won / X.a - 1 - .05 * (1 - X.a)
            s = " | ".join(f"{per} n {m.sum():3d} ask {X.a[m].mean():.3f} won {won[m].mean():.3f} ret {100 * r[m].mean():+.2f}% t {r[m].mean() / max(r[m].std(), 1e-9) * m.sum() ** .5:+.1f}" for per in ("P1", "P2") for m in [(X.per == per).values] if m.sum() > 5)
            print(f"  {tlo:3d}-{thi:3d} s edge {thr}: {s}")
F["pl"] = P["logit book+z by time"]; F["pg"] = P["gbm"]; F.to_pickle("Fp.pkl")

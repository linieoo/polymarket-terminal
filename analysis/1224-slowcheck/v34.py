"""The proposed bot v34 (4c under our price, held to the end: hourly strikes both sides, noon and 4-hour windows only the side that leads; Bitcoin and Ether) on 21 Nov - 20 Dec and on the 53-hour tape; $20 an order."""
import numpy as np, pandas as pd
P = pd.read_pickle("pasthold.pkl"); P = P[P.rule == "4c"]; P["day"] = pd.to_datetime(P["T"] - 5 * 3600, unit="s").dt.date
pick = lambda D, kd, side, coin: ((D[kd] == "strikes") & D[coin].isin(["btc", "eth"])) | (D[kd].isin(["noon", "4h"]) & (D[side] == "leader") & D[coin].isin(["btc", "eth"]))
P["kd"] = P.kind.map({"hourly strikes": "strikes", "noon": "noon", "4-hour windows": "4h", "hourly windows": "1h"}); Q = P[pick(P, "kd", "side", "coin")]
days = pd.date_range("2026-11-21", "2026-12-20").date
for t in ("first", "late", "against", "hardest"):
    g = Q[Q.test == t]; d = g.groupby("day").pnl.sum().reindex(days, fill_value=0.); put = g.put.sum(); sd = d.std()
    print(f"past month {t:8s} {len(g)/30:4.0f} buys ${put/30:4.0f}/day | {d.mean():+6.1f} $/day (sd {sd:3.0f}, t {d.mean()/sd*30**.5:+.1f}), {100*(d>0).mean():.0f}% of days up, worst {d.min():+.0f}, best {d.max():+.0f} | {100*g.pnl.sum()/put:+.1f}% | halves {d[:15].mean():+.0f} {d[15:].mean():+.0f} | " + ", ".join(f"{k} {s} {x.pnl.sum()/30:+.1f}" for (k, s), x in g.groupby(["kd", "side"])))
Z = pd.read_pickle("live53.pkl"); Z = Z[(Z.m == .04) & (Z.x == 9.)]; Z = Z[pick(Z, "kind", "side", "coin")]; Z["day"] = pd.to_datetime(Z["T"], unit="s", utc=True).dt.tz_convert("America/New_York").dt.strftime("%d Dec")
for l in (0, 1):
    g = Z[Z.late == l]; e = g.groupby("T").raw.sum(); print(f"tape {'5 s late' if l else 'at once '} {g.buys.sum()} buys ${g.put.sum():.0f}: plain {g.raw.sum():+.0f} (best end {e.max():+.0f}), no direction {g.free.sum():+.0f} | " + ", ".join(f"{d} {x.raw.sum():+.0f}/{x.free.sum():+.0f}" for d, x in g.groupby("day")) + " | " + ", ".join(f"{k} {s} {x.raw.sum():+.0f}/{x.free.sum():+.0f}" for (k, s), x in g.groupby(["kind", "side"])))

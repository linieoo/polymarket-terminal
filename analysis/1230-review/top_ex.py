import pandas as pd, numpy as np, sys
B = pd.read_pickle("out/buys.pkl"); P = pd.read_pickle("all.pkl"); P = P[~P.open]
ny = lambda t: pd.to_datetime(t - 5 * 3600, unit="s").strftime("%d %b %H:%M:%S")
for b in sys.argv[2:]:
    p = P[P.bot == b].sort_values("tc").tail(int(sys.argv[1])); print("==", b)
    for r in p.itertuples():
        x = B[(B.bot == b) & (B.asset == r.asset) & ((B.run == r.run) | B.run.isna() | pd.isna(r.run))].sort_values("ts")
        if not len(x): continue
        f = x.iloc[0]; print(f"  {ny(f.ts/1000)} {str(r.slug)[:62]:62} {'Up/Yes' if f.up==1 or r.yes==True else 'Dn/No'} n{len(x):2} px {np.average(x.px, weights=x.sh):.3f} cost {r.cost+r.fee:7.2f} fair {f.fair if f.fair==f.fair else 0:.3f} left {(f.left_h or 0)*60:6.1f}m spot {f.spot} pnl {r.pnl:+8.2f} how {r.how}")

"""Where on the map do takers as a group win or lose? Per share, before and after fees; the maker side is minus the gross."""
import numpy as np, pandas as pd
T = pd.read_pickle("T.pkl"); T = T[(T.pb > 0) & (T.pb < 1)]
T["day"] = pd.to_datetime(T.ts, unit="s").dt.strftime("%m-%d")
T["per"] = np.where(T.ts < 1797524000, "P0b", np.where(T.ts < 1797670800, "P1", "P2"))
for ser in ("5m", "15m"):
    X = T[T.ser == ser]
    print("=====", ser, "trades", len(X), "windows", X.slug.nunique(), "shares M", round(X["size"].sum() / 1e6, 1), "cost $M", round(X.cost.sum() / 1e6, 2), "taker gross $", round(X.gross.sum()), "fees $", round(X.fee.sum()), "net $", round(X.pnl.sum()))
    def tab(g):
        a = X.groupby(g, observed=True).agg(n=("pnl", "size"), sh=("size", "sum"), cost=("cost", "sum"), gross=("gross", "sum"), fee=("fee", "sum"), pnl=("pnl", "sum"))
        a["gross_c"] = 100 * a.gross / a.sh; a["net_c"] = 100 * a.pnl / a.sh; a["roi%"] = 100 * a.pnl / a.cost
        # t over windows of gross P&L
        w = X.groupby([g, "slug"], observed=True).gross.sum().reset_index()
        t = w.groupby(g, observed=True).gross.agg(lambda v: v.mean() / v.std() * len(v) ** .5); a["t_gross"] = t
        return a.round(2)
    print(tab("day").to_string())
    X = X.assign(pbk=pd.cut(X.pb, [0, .03, .1, .2, .35, .5, .65, .8, .9, .97, 1]), lb=pd.cut(X.left, [-400, -5, 0, 10, 30, 60, 120, 180, 240, 300, 330, 400, 600, 1200]), sz=pd.cut(X["size"], [0, 5, 20, 100, 500, 2000, 1e9]))
    print(tab("pbk").to_string()); print(tab("lb").to_string()); print(tab("sz").to_string())

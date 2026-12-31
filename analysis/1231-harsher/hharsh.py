"""What is left of the h bots' paper profit if real orders miss, come late or cost more?  Plain results and results without Bitcoin's own move (strict: counted from the next look)."""
import pandas as pd, numpy as np
X = pd.read_pickle("hstay.pkl"); X = X[X.win.notna()].copy(); fee = lambda p: .01 * p * (1 - p)
X["pnl"] = X.sh * (X.win - X.px) - X.fee; X["cost"] = X.sh * X.px
late = lambda k: X[f"got{k}"].fillna(0) * X.win - X[f"paid{k}"].fillna(0) - .01 * X[f"paid{k}"].fillna(0) * (1 - X[f"paid{k}"].fillna(0) / X[f"got{k}"].clip(lower=.01).fillna(1))
for k in (0, 1, 2, 6): X[f"late{k}"] = np.where(X[f"got{k}"].fillna(0) >= 5, late(k), 0.0); X[f"lc{k}"] = np.where(X[f"got{k}"].fillna(0) >= 5, X[f"paid{k}"], 0.0)
S = np.minimum(X.there0.fillna(0), X.sh) / X.sh; X["stay"], X["gone"] = X.pnl * S, X.pnl * (1 - S); X["sc"], X["gc"] = X.cost * S, X.cost * (1 - S)
for c in (1, 2, 3): X[f"dear{c}"] = X.pnl - X.sh * c / 100
def t(x, c): w = x.groupby("start")[c].sum(); return w.sum() / np.sqrt((w ** 2).sum())
rows = []
for b in ("h3b", "h10", "h11", "h9", "h6", "all"):
    x = X if b == "all" else X[X.bot == b]; pc = lambda c, k: f"{x[c].sum():+.0f} ({100 * x[c].sum() / max(x[k].sum(), 1):+.1f}%)"
    rows.append({"bot": b, "orders": len(x), "hours": x.start.nunique(), "paper": pc("pnl", "cost"), "5s late": pc("late0", "lc0"), "15s late": pc("late1", "lc1"), "25s late": pc("late2", "lc2"), "65s late": pc("late6", "lc6"), "still there 5s later": pc("stay", "sc"), "snapped up": pc("gone", "gc"), "1c dearer": pc("dear1", "cost"), "2c": pc("dear2", "cost"), "3c": pc("dear3", "cost"), "even at": f"{100 * x.pnl.sum() / x.sh.sum():.1f}c"})
print(pd.DataFrame(rows).T.to_string())
print("t of paper / 5 s late / still there:", {b: tuple(round(t(X[X.bot == b], c), 1) for c in ("pnl", "late0", "stay")) for b in ("h3b", "h10", "h11", "h9", "h6")})
print("filled when 5/15/25/65 s late:", {b: [round((X[X.bot == b][f"lc{k}"] > 0).mean(), 2) for k in (0, 1, 2, 6)] for b in ("h3b", "h10", "h11", "h9", "h6")})
X.to_pickle("hharsh.pkl")

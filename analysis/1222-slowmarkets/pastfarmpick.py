"""Which 36 markets should a $1,000 bot take?  pastfarmpick.py SIM.pkl [--col end]   (SIM.pkl: output of pastfarmsim.py)

Every day of the past week: rank the markets by a rule that knows only the day before, take the best 36 (at most two an event is ignored here), add what they pay by the book of today and what the fills of that day cost.
The cost of a rule that needs a fit is learned on the other days."""
import argparse

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("sim")
ap.add_argument("--most", type=int, default=36)
ap.add_argument("--least", type=float, default=0.5)
ap.add_argument("--col", default="h6")
a = ap.parse_args()
T = pd.read_pickle(a.sim)
T = T[(T.hours > 36) & (T.pay > 0)].copy()
T["loss"] = -T[a.col].fillna(0)
T["mid"] = np.minimum(T.price, 1 - T.price)
T["lv"] = np.log1p(T.before_usd)
rng = np.random.default_rng(1)
pd.set_option("display.width", 220, "display.max_rows", 200)


def table(by, name):
    g = T.groupby(by, observed=True)
    o = pd.DataFrame({"days": g.size(), "markets": g.c.nunique(), "pay": g.pay.mean(), "pay_median": g.pay.median(), "fills": g.fills.mean(), "shares": g.shares.mean(), "loss": g.loss.mean(), "cents": 100 * g.loss.sum() / g.shares.sum()})
    o["net"] = o.pay - o.loss
    print("\n" + name)
    print(o.round(2).to_string())


table(pd.cut(T.before_usd, [-1, 0, 20, 100, 300, 1000, 3000, 10000, 1e9]), "dollars traded the day before")
table(pd.cut(T.before_n, [-1, 0, 2, 5, 10, 20, 50, 1e9]), "trades the day before")
table(pd.cut(T.mid, [0, .05, .1, .2, .3, .4, .5]), "price of the less likely side")
table(pd.cut(T.v * 100, [0, 2.6, 3.6, 4.6, 5.6, 10]), "largest distance, cents")
table(pd.cut(T.age, [-1, .01, 1, 2, 4, 8]), "days since the first price of the week")
table("tick", "price step")
table("why", "why followed")
table(pd.cut(T.pay, [0, .5, 1, 2, 4, 8, 16, 1000]), "pay a day")


def learn(x):
    """Expected loss a day: shares hit ~ a (1 + dollars)^b, cents a share by price."""
    A = np.column_stack([np.ones(len(x)), x.lv])
    y = x.shares.values
    b = np.array([0.5, 0.5])
    for _ in range(50):  # Poisson with log link
        m = np.exp(np.clip(A @ b, -10, 10))
        H = (A * m[:, None]).T @ A + 1e-6 * np.eye(2)
        step = np.linalg.solve(H, A.T @ (y - m))
        b += np.clip(step, -1, 1)
        if np.abs(step).max() < 1e-8:
            break
    cents = x.loss.sum() / x.shares.sum()
    p4 = 4 * x.mid * (1 - x.mid)
    k = (x.loss * p4).sum() / (x.shares * p4 * p4).sum()
    return b, cents, k


rules = {
    "most pay": lambda x, f: x.pay,
    "pay, traded < $25,000": lambda x, f: x.pay.where(x.before_usd <= 25000, -1),
    "pay, traded < $5,000": lambda x, f: x.pay.where(x.before_usd <= 5000, -1),
    "pay, traded < $1,000": lambda x, f: x.pay.where(x.before_usd <= 1000, -1),
    "pay, traded < $300": lambda x, f: x.pay.where(x.before_usd <= 300, -1),
    "pay, traded < $100": lambda x, f: x.pay.where(x.before_usd <= 100, -1),
    "pay, traded < $20": lambda x, f: x.pay.where(x.before_usd <= 20, -1),
    "pay less expected loss": lambda x, f: x.pay - np.exp(f[0][0] + f[0][1] * x.lv) * f[1],
    "pay less 2x expected loss": lambda x, f: x.pay - 2 * np.exp(f[0][0] + f[0][1] * x.lv) * f[1],
    "pay less expected loss by price": lambda x, f: x.pay - np.exp(f[0][0] + f[0][1] * x.lv) * f[2] * 4 * x.mid * (1 - x.mid),
}
print(f"\nthe best {a.most} markets of each day, dollars a day (loss at `{a.col}`)")
fits = {}
for d in sorted(T.day.unique()):
    fits[d] = learn(T[T.day != d])
print("fit: shares hit a day = exp(%.2f + %.2f ln(1+dollars)), loss %.2fc a share, by price %.2fc x 4p(1-p)" % (*fits[min(fits)][0], 100 * fits[min(fits)][1], 100 * fits[min(fits)][2]))
out = []
for name, rule in rules.items():
    pay, loss, n, held = [], [], [], []
    for d, x in T.groupby("day"):
        s = rule(x, fits[d])
        y = x[s >= a.least].assign(s=s).nlargest(a.most, "s")
        pay.append(y.pay.sum()); loss.append(y.loss.sum()); n.append(len(y)); held.append(y.shares.sum())
    net = np.array(pay) - np.array(loss)
    out.append(dict(rule=name, markets=np.mean(n), pay=np.mean(pay), shares=np.mean(held), loss=np.mean(loss), net=net.mean(), worst=net.min(), days_up=(net > 0).mean(), se=net.std(ddof=1) / len(net) ** .5))
print(pd.DataFrame(out).round(2).to_string(index=False))

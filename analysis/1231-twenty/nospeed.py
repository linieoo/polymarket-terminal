"""Does v4b's rule need speed?  The same rule with our price 0, 1, 2, 3 and 5 s old is in oos-n-*; older ages were tested on 22 Dec (0-120 s, no difference)."""
import pandas as pd
for c in ("btc", "eth"):
    for i, A in enumerate(pd.read_pickle(f"/home/user/audit/slow/oos-n-{c}.pkl")):
        y = A[(A.edge >= .02) & (A.edge < .15) & A.q.between(.6, .98) & A.left.between(15, 120) & (A["size"] * A.q >= 5)].sort_values(["market", "ts"]).drop_duplicates("market"); print(c, ["0", "1", "2", "3", "5"][i], "s old:", len(y), "buys", f"{100 * (y.ret / y.q).mean():+.1f}% a buy")

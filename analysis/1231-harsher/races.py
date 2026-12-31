"""Friend's point: on paper the bots take 100% of the book without rivals.  What do the race records of the fast service say?"""
import pandas as pd, numpy as np, zstandard, io, subprocess, sys
RUNS = [("live1230", "20261226-140552"), ("live1230", "20261226-180550"), ("live1231", "20261230-120551"), ("live1231b", "20261231-100550")]
def rd(d, n):
    b = subprocess.run(["git", "-C", "/home/user/ad", "show", f"origin/audit-data:{d}/{n}.csv.zst"], capture_output=True).stdout
    return pd.read_csv(io.BytesIO(zstandard.ZstdDecompressor().stream_reader(b).read()), low_memory=False)
R = pd.concat([rd(d, f"races-{r}").assign(run=r) for d, r in RUNS]); O = pd.concat([rd(d, f"orders-{r}").assign(run=r) for d, r in RUNS]); F = pd.concat([rd(d, f"fills-{r}").assign(run=r) for d, r in RUNS])
R.to_pickle("races.pkl"); O.to_pickle("orders.pkl"); F.to_pickle("fills.pkl")
print(R.outcome.value_counts().to_dict(), "\norder status", O.status.value_counts(dropna=False).to_dict())
g = R.assign(got=R.filled / R.wanted, part=R.filled / R.match_avail.replace(0, np.nan), left=R.match_avail / R.seen_avail.replace(0, np.nan), none=R.filled <= 0).groupby("bot")
t = pd.DataFrame({"n": g.size(), "got_all": g.got.apply(lambda x: (x > .99).mean()), "got_some": g.got.apply(lambda x: ((x > 0) & (x <= .99)).mean()), "nothing": g.none.mean(), "share_filled": R.groupby("bot").filled.sum() / R.groupby("bot").wanted.sum(),
                  "part_of_book_med": g.part.median(), "part>=90%": g.part.apply(lambda x: (x > .9).mean()), "wanted_med": g.wanted.median(), "avail_med": g.match_avail.median(), "window_ms": g.race_window_ms.median()})
print(t[t.n >= 20].sort_values("n", ascending=False).round(2).to_string())

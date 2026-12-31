"""Every single buy of the h bots since 21 Dec, from the four cuts."""
import pandas as pd
P = pd.read_pickle("/home/user/r32/out/all.pkl"); P = P[P.bot.str.match(r"^h(3b|6|9|10|11)$")]
B = pd.concat([pd.read_pickle(f"{d}/buys.pkl") for d in ("/home/user/et/newout", "/home/user/r30/out", "/home/user/r31/out", "/home/user/r32/out")]); B = B[B.bot.str.match(r"^h(3b|6|9|10|11)$")].drop_duplicates(["bot", "tid", "ts", "px", "sh"])
print(B.groupby("bot").agg(n=("ts", "size"), a=("ts", "min"), b=("ts", "max")).assign(a=lambda x: pd.to_datetime(x.a, unit="ms"), b=lambda x: pd.to_datetime(x.b, unit="ms")).to_string())
D = B.drop(columns=[c for c in ("win", "yes", "end") if c in B]).merge(P[["bot", "asset", "yes", "win", "end", "open"]], on=["bot", "asset"], how="left"); print("no position:", D.win.isna().sum(), "of", len(D)); D.to_pickle("hbuys.pkl")
print(D.head(3).T.to_string()[:1800])

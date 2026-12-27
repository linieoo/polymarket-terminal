import pandas as pd,numpy as np
s=pd.read_pickle("/home/user/spec/r/sig.pkl"); EV=pd.read_pickle("/home/user/spec/events.pkl").set_index("ev"); R=pd.read_pickle("/home/user/spec/r/rows.pkl"); names=open("/home/user/spec/wallets.txt").read().split("\n")
s["cat"]=s.ev.map(EV.cat); now=s.ts.max(); g=s[(s.skill>=2)&(s.n>=10)]; m=g[g.ts>now-30*86400]; print("last 30 days: signals of 2+/10+:",len(m),"by",m.w.nunique(),"wallets; market sides",m.drop_duplicates(["ev","mk","side"]).shape[0])
top=m.groupby("w").agg(signals=("ts","size"),kinds=("cat",lambda x:", ".join(f"{k} {v}" for k,v in x.value_counts().head(3).items())),skill=("skill","last"),n=("n","last"),usd=("usd","median")).join(R.groupby("w").own.sum().rename("won")); top["wallet"]=[names[w][:6] for w in top.index]; print(top.sort_values("signals",ascending=False).head(25).round(1).to_string(index=False))
print("signals a wallet, last 30 d:",np.percentile(top.signals,[10,50,90,99]).round(1)); print("won since January by wallets of 2+ in the last 30 days: median $",round(top.won.median()),"sum $",round(top.won.sum()))
d=pd.to_datetime(m.ts,unit="s").dt.date.value_counts().sort_index(); print("signals a day:",d.tolist())

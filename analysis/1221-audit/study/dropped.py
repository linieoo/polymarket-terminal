import pandas as pd, numpy as np, calendar, time
L=pd.read_pickle("/home/user/audit/work/Lall.pkl"); L["run"]=L.run.str.lstrip("-")
runs=sorted(L.run.unique()); ms=lambda n: calendar.timegm(time.strptime(n,"%Y%m%d-%H%M%S"))
nxt={r:ms(runs[i+1]) if i+1<len(runs) else None for i,r in enumerate(runs)}
L["wstart"]=L.window.str.rsplit("-",n=1).str[1].astype(int); L["len"]=np.where(L.window.str.contains("-15m-"),900,300); L["wend"]=L.wstart+L.len
L["nx"]=L.run.map(nxt); d=L[L.nx.notna()&(L.wend>L.nx-15)]
print("runs",len(runs),"dropped fills",len(d),"bot-windows",d.groupby(["bot","run","window"]).ngroups,"pnl",round(d.pnl.sum()))
print(d.groupby("bot").pnl.agg(["sum","size"]).round(1).sort_values("sum").to_string())

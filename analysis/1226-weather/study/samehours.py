import json,sys,pandas as pd,datetime as dt
for D in sys.argv[3:]:
    R=[json.loads(l) for l in open(D+"/telemetry.jsonl")]
    F=pd.DataFrame([r for r in R if r["type"]=="fill" and r.get("side")!="SELL"]); F=F.sort_values("ts").drop_duplicates(["bot_id","asset"]); u=pd.to_datetime(F.ts,unit="ms"); F["d"]=u.dt.date; F["m"]=u.dt.hour*60+u.dt.minute
    a,b=[int(x[:2])*60+int(x[3:]) for x in sys.argv[1:3]]
    g=F[(F.m>=a)&(F.m<b)]; print(D,F.d.min(),F.d.max()); print(g.groupby(["bot_id","d"]).size().unstack(fill_value=0).to_string()); print(F.groupby("bot_id").size().to_dict())

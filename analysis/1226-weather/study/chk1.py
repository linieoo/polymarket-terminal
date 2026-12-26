from base import *
E=[e for e in events() if e["w"] is not None and e["date"]>=dt.date(2026,10,23)]; R=reports(); R.to_pickle("reports.pkl"); print(len(R),"reports", R.t.min(), R.t.max(), "exact share by station (US):", R[R.st.str.startswith("K")].exact.mean().round(3))
R["min"]=(R.t//60)%60; 
# usual minutes of a station: those that hold more than 8% of its reports
us={}
for s,g in R.groupby("st"): c=g["min"].value_counts(normalize=True); us[s]=set(c[c>.05].index)
print({s:sorted(v) for s,v in us.items()})
R["routine"]=[(t=="METAR") or (t=="?" and m in us[s]) for s,m,t in zip(R.st,R["min"],R.typ)]
G={s:g for s,g in R.groupby("st")}; res=collections.defaultdict(lambda:[0,0,0]); bad=[]
for e in E:
    s=CITY.get(e["city"]); 
    if s not in G: res[e["city"],"no data"][2]+=1; continue
    a,b=local_day(s,e["date"]); g=G[s]; g=g[(g.t>=a)&(g.t<b)]; 
    for nm,h in (("routine",g[g.routine]),("all",g)):
        if len(h)<12: res[e["kind"],nm][2]+=1; continue
        v=value(h.v.max() if e["kind"]=="highest" else h.v.min(), e["unit"]); lo,hi,_=e["b"][e["w"]]; ok=lo<=v<=hi; res[e["kind"],nm][0]+=ok; res[e["kind"],nm][1]+=1
        if not ok and nm=="routine": bad.append((e["city"],e["kind"][:4],str(e["date"]),(lo,hi),float(v),len(h)))
for k,v in res.items(): print(k, f"right {v[0]} of {v[1]} = {100*v[0]/max(1,v[1]):.1f}%, too few reports {v[2]}")
print(len(bad)); print(collections.Counter(x[0] for x in bad).most_common(20)); print(*bad[:25],sep="\n")

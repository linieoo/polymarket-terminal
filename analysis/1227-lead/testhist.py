"""the pairing of twinhist.py on the lists of December"""
import sys,json,gzip,re; sys.argv=["x","/tmp/th"]; sys.path.insert(0,"/home/user/ad/analysis/1227-lead"); import twinhist as t, collections as C
P=[json.loads(l) for l in gzip.open("poly-events.jsonl.gz","rt")]; K=[json.loads(l) for l in gzip.open("kalshi-events.jsonl.gz","rt")]; KE=C.defaultdict(dict)
for k in K: KE[k[1]][k[0]]={"t":k[2],"m":[]}
D={f:[{**e,"endDate":e["end"],"startDate":e["start"]} for e in P if re.match(t.FAM[f][1],e["slug"])] for f in t.FAM}
X,no=t.build(D,KE); print({f:(len(D[f]),sum(x["g"]==f for x in X)) for f in D}); print("no partner",{f:v[:12] for f,v in no.items()})
seen=set()
for x in X:
    if (x["g"],x["ks"]) in seen: continue
    seen.add((x["g"],x["ks"])); print(x["g"],x["slug"][:75],"<->",x["k"],"|",x["kt"][:80],"|",round((x["b"]-x["a"])/86400,1),"days",len(x["p"]))
old={x["slug"]:x["k"] for x in json.load(gzip.open("pairs1.json.gz","rt")) if x["g"] in("rain","gas","approval","netflix")}; new={x["slug"]:x["k"] for x in X}; print("same partners as before:",sum(new.get(s)==k for s,k in old.items()),"of",len(old),[(s,k,new.get(s)) for s,k in old.items() if new.get(s)!=k][:6])

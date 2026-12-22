import gzip,json,re,collections
R=[json.loads(l) for l in gzip.open("/home/user/audit/d/hist2/out/finscan.jsonl.gz","rt")]
def key(r):
    t=r["title"] or ""; t=re.sub(r"\b(January|February|March|April|May|June|July|August|September|October|November|December|Dec|Nov)\b\.? ?\d*(st|nd|rd|th)?(,? ?20\d\d)?","<d>",t); t=re.sub(r"\d[\d,.:]*(AM|PM)?","#",t); return (r["series"][0] if r["series"] else "-")+" | "+t[:60]
G=collections.defaultdict(list)
for r in R: G[key(r)].append(r)
S=sorted(G.items(),key=lambda kv:-sum(float(x["vol"] or 0) for x in kv[1]))
print(len(R),"events",len(S),"groups")
for k,v in S[:75]:
    f=v[0]["fee"]; rate=(f.get("feeSchedule") or {}).get("rate") if isinstance(f.get("feeSchedule"),dict) else f.get("feeSchedule")
    print(f"{sum(float(x['vol'] or 0) for x in v)/1000:9.0f}k  n={len(v):3d} mk={sum(x['n'] for x in v):4d} fee={rate} {k}")

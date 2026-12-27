"""first look: which pairs to fetch. groups of sports with up to N games each, and the few other questions both repeat every day or week -> pairs1.json"""
import json, gzip, random, re, collections as C, datetime as dt
random.seed(27); X=json.load(open("pairs.json")); P={e["slug"]:e for e in (json.loads(l) for l in gzip.open("poly-events.jsonl.gz","rt"))}; K=[json.loads(l) for l in gzip.open("kalshi-events.jsonl.gz","rt")]
ts=lambda s:int(dt.datetime.fromisoformat(re.sub(r"\+00$","+00:00",s.replace("Z","+00:00").replace(" ","T"))).timestamp()) if s else None
G={"itf":"itf","atp":"tennis","wta":"tennis","cbb":"cbb","cwbb":"cwbb","nba":"nba","nhl":"nhl","khl":"hockey","nfl":"nfl","cfb":"cfb","cs2":"cs2","dota2":"dota2","val":"val","lol":"val","pdcdarts":"darts"}; BIG={"epl","lal","sea","bun","fl1","ucl","uel","por","mls","ere"}
def group(x):
    p=x["pre"]; 
    if p in G: return G[p]
    if p.startswith("bk") or p=="euroleague": return "basketball elsewhere"
    if p.startswith("cri"): return "cricket"
    if p in BIG: return "soccer big"
    if re.search("GAME$",x["ks"]) and "Yes" in (x["m"][0]["outcomes"] or ""): return "soccer small"
    return "other"
N={"nba":60,"nhl":70,"cbb":80,"cwbb":60,"itf":80,"tennis":70,"cs2":60,"dota2":50,"val":40,"nfl":56,"cfb":40,"soccer big":60,"soccer small":70,"basketball elsewhere":70,"cricket":50,"darts":30,"hockey":25,"other":30}
by=C.defaultdict(list)
for x in X:
    a=ts(x["m"][0]["gameStartTime"]); b=ts(x["m"][0]["closedTime"])
    if not a or not b or b<a or b-a>12*3600*(4 if "cric" in x["pre"] else 1) or (x["volume"] or 0)<3000: continue
    by[group(x)].append(dict(g=group(x),k=x["k"],ks=x["ks"],kt=x["ktitle"],swap=x["swap"],slug=x["slug"],title=x["title"],names=x["names"],start=a,end=b,a=a-12*3600,b=b+600,p=[dict(q=m["question"],c=m["conditionId"],t=json.loads(m["clobTokenIds"]) if isinstance(m["clobTokenIds"],str) else m["clobTokenIds"],o=m["outcomes"],r=m["outcomePrices"],v=round(m["volumeNum"] or 0),l=m.get("groupItemTitle")) for m in x["m"]]))
print({g:len(v) for g,v in by.items()}); out=[]
for g,v in by.items(): random.shuffle(v); out+=[(i/N[g],x) for i,x in enumerate(v[:N[g]])]
out=[x for _,x in sorted(out,key=lambda z:z[0])]
MON="january february march april may june july august september october november december".split(); KE={k[0]:k for k in K}; extra=[]
def add(g,slug,k):
    e=P.get(slug)
    if e and k in KE: b=ts(e["end"]); a=ts(e["start"]); extra.append(dict(g=g,k=k,ks=KE[k][1],kt=KE[k][2],swap=0,slug=slug,title=e["title"],names=[],start=b,end=b,a=max(a,b-8*86400),b=min(b+86400,int(dt.datetime(2026,12,27,14,tzinfo=dt.timezone.utc).timestamp())),p=[dict(q=m["question"],c=m["conditionId"],t=json.loads(m["clobTokenIds"]) if isinstance(m["clobTokenIds"],str) else m["clobTokenIds"],o=m["outcomes"],r=m.get("outcomePrices"),v=round(m["volumeNum"] or 0),l=m.get("groupItemTitle")) for m in e["markets"]]))
for d in range(6,28):
    D=dt.date(2026,12,d); t=D.strftime("%y%b%d").upper(); w=f"{MON[D.month-1]}-{d}"; add("rain",f"where-will-it-rain-on-{w}-2026","KXRAIN-"+t); add("gas",f"us-gas-price-on-{w}-2026","KXAAAGASD-"+t); add("approval",f"trump-approval-rating-on-{w}","KXTRUMPAPPROVE-"+t); add("approval",f"trump-approval-rating-at-least-on-{w}","KXTRUMPAPPROVE-"+t)
    for a_,b_ in (("top-us-netflix-show","KXNETFLIXRANKSHOW"),("top-us-netflix-movie","KXNETFLIXRANKMOVIE"),("top-global-netflix-show","KXNETFLIXRANKSHOWGLOBAL"),("top-global-netflix-movie","KXNETFLIXRANKMOVIEGLOBAL")): add("netflix",f"what-will-be-the-{a_}-this-week-{w}",b_+"-"+(D-dt.timedelta(1)).strftime("%y%b%d").upper())
print("others:",C.Counter(x["g"] for x in extra)); print([s for s in P if "netflix" in s][:4],[s for s in P if "approval" in s][:6],[s for s in P if "gas-price" in s][:4]); print([k for k in KE if k.startswith("KXNETFLIXRANK")][:6])
json.dump(out[:200]+extra+out[200:],open("pairs1.json","w"),separators=(",",":")); print(len(out),"games",len(extra),"others",C.Counter(x["g"] for x in out)); import os; print(os.path.getsize("pairs1.json"))

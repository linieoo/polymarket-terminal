"""pairs of the same game on both exchanges"""
import json, gzip, re, collections as C, unicodedata, datetime as dt
K=[json.loads(l) for l in gzip.open("kalshi-events.jsonl.gz","rt")]; P=[json.loads(l) for l in gzip.open("poly-events.jsonl.gz","rt")]; S={s["ticker"]:s for s in json.load(gzip.open("kalshi-series.json.gz","rt"))}
MON={m:i for i,m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(),1)}
SYN={"st":"state","saint":"st.","mount":"mt","intl":"international","utd":"united","n":"north","s":"south","e":"east","w":"west","ole":"ole"}
DROP=set("fc cf ac sc afc cd ca club de the vs team esports esport gaming clan u20 u21 w women men and of la el".split())
def toks(s):
    s=unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower().replace("st.","state").replace("'",""); return [t for t in re.findall(r"[a-z0-9]+",s) if t not in DROP] or re.findall(r"[a-z0-9]+",s)
def like(a,b):
    """how much of the shorter name is in the longer one"""
    A,B=toks(a),toks(b); 
    if not A or not B: return 0
    if len(A)>len(B): A,B=B,A
    hit=0
    for x in A:
        if any(x==y or (min(len(x),len(y))>=4 and (x.startswith(y) or y.startswith(x))) or (len(x)==1 and y.startswith(x)) or (len(y)==1 and x.startswith(y)) for y in B): hit+=1
    return hit/len(A)
KG=C.defaultdict(list); bad=C.Counter()
for t,s,title,sub,cat,sd,u in K:
    if not re.search(r"(GAME|MATCH|FIGHT|BOUT)$",s) or S.get(s,{}).get("category")!="Sports": continue
    m=re.match(r"^[A-Z0-9]+-(\d\d)([A-Z]{3})(\d\d)(\d{4})?([A-Z0-9]*)",t); q=re.split(r"\s+vs\.?\s+|\s+at\s+|\s+@\s+",re.sub(r"\s*\(.*\)$","",title or ""))
    if not m or m[2] not in MON or len(q)!=2: bad[s]+=1; continue
    d=dt.date(2000+int(m[1]),MON[m[2]],int(m[3])); KG[d].append((t,s,q[0],q[1],(sub or "").split(" (")[0],m[5]))
print("Kalshi games",sum(map(len,KG.values())),"unread",bad.most_common(12))
def names(e):
    ml=[m for m in e["markets"] if m.get("sportsMarketType")=="moneyline"]
    if not ml: return None
    o=json.loads(ml[0]["outcomes"]); 
    if o!=["Yes","No"]: return ml[0]["outcomes"] and o,ml[:1]
    t=re.split(r"\s+vs\.?\s+",re.sub(r"\s+-\s+.*$","",e["title"])); return (t,ml[:3]) if len(t)==2 else None
ab=lambda s:[x.lower() for x in re.split(r"\s+vs\.?\s+",s)]
FAM=[("nba",r"KXNBAGAME"),("cbb",r"KXNCAAMBGAME"),("cwbb",r"KXNCAAWBGAME"),("nhl",r"KXNHLGAME"),("nfl",r"KXNFLGAME"),("cfb",r"KXNCAAFGAME"),("(atp|wta|itf)",r"KX(ATP|WTA|ITF).*MATCH"),("cs2",r"KXCS2GAME"),("dota2",r"KXDOTA2GAME"),("lol",r"KXLOLGAME"),("val",r"KXVALORANTGAME"),("(ufc)",r"KXUFCFIGHT")]
out=[]; un=C.Counter(); tot=C.Counter(); taken=set()
for e in sorted((e for e in P if "games" in e["tags"] or "sports" in e["tags"] or "esports" in e["tags"]),key=lambda e:-(e["volume"] or 0)):
    pre=e["slug"].split("-")[0]; n=names(e); m=re.search(r"(\d{4})-(\d\d)-(\d\d)",e["slug"])
    if not n or not m: continue
    tot[pre]+=1; d=dt.date(*map(int,m.groups())); pat=next((k for p,k in FAM if re.fullmatch(p,pre)),None); best=(0,None)
    for dd in (0,1,-1):
        for g in KG.get(d+dt.timedelta(dd),[]):
            if pat and not re.match(pat,g[1]): continue
            if not pat and re.match(r"KX(NBA|NCAA|NHL|NFL|ATP|WTA|ITF|CS2|DOTA|LOL|VAL|UFC)",g[1]): continue
            for sw in (0,1):
                a,b=(g[2],g[3]) if not sw else (g[3],g[2]); s=min(like(n[0][0],a),like(n[0][1],b)); sl=e["slug"].split("-")[1:3]; kab=ab(g[4]); 
                if len(kab)==2 and pre in("nba","nhl","nfl") and (kab if not sw else kab[::-1])==sl: s=1.5
                s-=.05*abs(dd)
                if s>best[0]: best=(s,g,sw)
    if best[1] is None or best[0]<.9 or best[1][0] in taken: un[pre]+=1; continue
    taken.add(best[1][0]); out.append(dict(pre=pre,slug=e["slug"],title=e["title"],k=best[1][0],ks=best[1][1],ktitle=best[1][2]+" vs "+best[1][3],swap=best[2],score=round(best[0],2),volume=e["volume"],names=n[0],m=[{k:x.get(k) for k in ("question","conditionId","clobTokenIds","outcomes","outcomePrices","volumeNum","gameStartTime","closedTime","groupItemTitle","spread")} for x in n[1]]))
print(len(out),"pairs"); c=C.Counter(x["pre"] for x in out); v=C.defaultdict(float)
for x in out: v[x["pre"]]+=sum(m["volumeNum"] or 0 for m in x["m"])
print([(p,f"{n}/{tot[p]}",f"${v[p]/n/1000:.0f}k a game",C.Counter(x["ks"] for x in out if x["pre"]==p).most_common(2)) for p,n in c.most_common(45)]); print("not paired",un.most_common(25)); json.dump(out,open("pairs.json","w"))
import random; random.seed(1)
for x in random.sample(out,14): print(x["slug"],"|",x["title"],"|",x["k"],x["ktitle"],x["swap"],x["score"])

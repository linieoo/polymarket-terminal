"""every kind of small twin: each real trade on Polymarket next to what Kalshi's prices said a minute before.   twinall.py [DELAY s] -> all.pkl"""
import json,gzip,re,sys,time,math,numpy as np,pandas as pd,datetime as dt
from statistics import NormalDist
from load import lines
D=float(sys.argv[1]) if len(sys.argv)>1 else 60.; N=NormalDist(); plain=lambda s:re.sub(r"[^a-z0-9]+"," ",s.lower().replace("’","'").replace("'","")).strip()
TICK=dict(gas=.0001,ships=1,shippeak=1,approval=.1,rotten=1,wetmonth=.01); AI=dict(google="gemini",openai="chatgpt",anthropic="claude",xai="grok",spacexai="grok",meta="muse",moonshot="kimi",alibaba="qwen",deepseek="deepseek",amazon="amazon nova")
def span(l,t):
    n=[float(v) for v in re.findall(r"\d+(?:\.\d+)?",l.replace(",",""))]
    if len(n)==1 and re.match(r"\s*[<]",l): return None,n[0]-t
    if len(n)==1 and re.match(r"\s*[>]",l): return n[0]+t,None
    if len(n)==1 and (l.rstrip().endswith("+") or "or higher" in l): return n[0],None
    return (n[0],n[1]) if len(n)==2 and n[0]<=n[1] else None
def over(P,x):
    if x<=P[0][0]: return P[0][1] if x==P[0][0] else None
    for (a,p),(b,q) in zip(P,P[1:]):
        if x<=b+1e-9:
            if abs(x-b)<1e-7: return q
            u,v=(N.inv_cdf(min(max(c,.004),.996)) for c in(p,q)); return N.cdf(u+(v-u)*(x-a)/(b-a))
    return None
def numbers(M,q,lo,hi,t):
    """q: list of (bid, ask) or None by market -> (middle, low, high)"""
    L=sorted((m[4]+t/2,(b[0]+b[1])/2,b[0],b[1]) for m,b in zip(M,q) if b and m[3]=="greater" and m[4] is not None)
    if len(L)<2: return None
    C=[]
    for i in(1,2,3):
        best=1.; o=[]
        for z in L: best=min(best,z[i]); o.append((z[0],best))
        C.append(o)
    a=1. if lo is None else over(C[0],lo-t/2); b=0. if hi is None else over(C[0],hi+t/2)
    if a is None or b is None: return None
    al=1. if lo is None else over(C[1],lo-t/2); ah=1. if lo is None else over(C[2],lo-t/2); bl=0. if hi is None else over(C[1],hi+t/2); bh=0. if hi is None else over(C[2],hi+t/2); near=max([min(abs(z[0]-v) for z in L)/t for v in ([] if lo is None else [lo-t/2])+([] if hi is None else [hi+t/2])]+[0]); pn=next((z[1] for z in sorted(L,key=lambda z:abs(z[0]-(lo-t/2)))),None) if lo is not None and hi is None else -1.; return max(a-b,0),max(al-bh,0),min(ah-bl,1),near,pn
def steps(M,q,lo,hi,t):
    """approval: Kalshi's markets of one step each and the two ends"""
    tot=p=wd=0.
    for m,b in zip(M,q):
        if not b: return None
        mid=(b[0]+b[1])/2; tot+=mid; wd+=b[1]-b[0]; L,H=(m[4],m[5]) if m[3]=="between" else (None,m[5]-t) if m[3]=="less" else (m[4]+t,None)
        if (lo is None or L is not None and L>=lo-1e-6) and (hi is None or H is not None and H<=hi+1e-6): p+=mid
        elif not((hi is not None and L is not None and L>hi+1e-6) or (lo is not None and H is not None and H<lo-1e-6)): return None      # an end that lies across the range's border
    return (p/tot,max(p/tot-wd/2,0),min(p/tot+wd/2,1),0,-1.) if .7<tot<1.4 else None
X=json.load(gzip.open("hist/pairs.json.gz","rt")); K={}
for f in("min1/kalshi.jsonl.gz","hist/kalshi.jsonl.gz"):
    for z in lines(f):
        if z["q"] or z["k"] not in K: K[z["k"]]=z if z["q"] else K.get(z["k"],z)
P={z["slug"]:z for z in lines("hist/poly.jsonl.gz")}; rows=[]; miss={}; res=[]; t0=time.time()
for x in X:
    g=x["g"]; k=K.get(x["k"]); pz=P.get(x["slug"])
    if not k or not pz or not k["q"]: miss[g,"no Kalshi prices"]=miss.get((g,"no Kalshi prices"),0)+1; continue
    M=k["m"]; n=len(M); S=[([],[]) for _ in range(n)]
    for r in k["q"]:
        if r[2] is not None or r[3] is not None: S[r[1]][0].append(k["t0"]+60*r[0]); S[r[1]][1].append(((r[2] or 0)/100,(100 if r[3] is None else r[3])/100))
    close=[dt.datetime.fromisoformat(m[8].replace("Z","+00:00")).timestamp() if m[8] else 9e9 for m in M]; names=[plain(m[1] or "") for m in M]
    for a,b in zip(x["p"],pz["p"]):
        l=a["l"] or a["q"]; r=json.loads(a["r"]) if isinstance(a["r"],str) else a["r"]; won=float(r[0]) if r else math.nan
        if won not in(0.,1.): won=math.nan
        if g in TICK:
            e=span(l,TICK[g]); 
            if not e: miss[g,"unread"]=miss.get((g,"unread"),0)+1; continue
            say=(lambda q:steps(M,q,*e,.1)) if g=="approval" else (lambda q:numbers(M,q,*e,TICK[g])); need=range(n)
        else:
            y=plain(l.split(",")[0]) if g=="rain" else plain(l.rsplit(" - ",1)[0]) if g=="billboard" else AI.get(plain(l),plain(l)) if g=="ai" else plain(l); i=[j for j in range(n) if names[j]==y or names[j]==plain(l)]
            if len(i)!=1: miss[g,"no partner"]=miss.get((g,"no partner"),0)+1; continue
            need=i; say=lambda q,i=i[0]:q[i] and ((q[i][0]+q[i][1])/2,*q[i],0,-1.); res.append((g,x["k"],l,won,M[i[0]][2],a["v"]))
        last=max(close[j] for j in need); cache={}
        for ts,y,s,yes,w in b["tr"]:
            idx=tuple(int(np.searchsorted(S[j][0],ts-D,side="right"))-1 for j in need)
            if idx not in cache:
                q=[None]*n
                for j,i in zip(need,idx):
                    if i>=0: q[j]=S[j][1][i]
                cache[idx]=say(q)
            f=cache[idx]
            if f: rows.append((g,x["k"],x["slug"],l,ts,y,s,yes,w,*f,won,x["end"],last))
T=pd.DataFrame(rows,columns="g k slug l ts y size yes w p low high near pnear won1 end close".split()); T["c"]=np.where(T.yes==1,T.y,1-T.y); T["won"]=np.where(T.yes==1,T.won1,1-T.won1); T["f"]=np.where(T.yes==1,T.p,1-T.p); T["fs"]=np.where(T.yes==1,T.low,1-T.high); T["fee"]=np.where(T.g=="gas",.05,.01)*T.c*(1-T.c); T["e"]=T.f-T.c-T.fee; T["pnl"]=T.won-T.c-T.fee
T.to_pickle("near3.pkl"); R=pd.DataFrame(res,columns="g k l won kres v".split()); print(len(T),"trades",round(time.time()-t0),"s",miss); print(T.groupby("g").agg(events=("slug","nunique"),trades=("ts","size"),first=("end",lambda z:time.strftime("%d %b",time.gmtime(z.min())))).to_string())

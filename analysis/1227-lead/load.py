"""minute table of the same contracts on both exchanges. table(DIR...) -> DataFrame M: g slug mk t (seconds) kb ka (Kalshi's bid/ask for the same outcome, 0..1) p (Polymarket's minute price) start end won; trades TR: g slug mk ts c (price of what the taker bought) yes (first outcome?) usd won"""
import json, gzip, numpy as np, pandas as pd, sys, re, warnings; warnings.filterwarnings("ignore")
sys.argv=[sys.argv[0]]+sys.argv[1:]
src=open("/home/user/lead/pair.py").read(); a=src.index("SYN="); b=src.index("KG="); import unicodedata; exec(src[a:b])
def lines(p):
    """also of a file that was cut off"""
    try:
        with gzip.open(p,"rt") as f:
            for l in f:
                try: yield json.loads(l)
                except ValueError: return
    except (EOFError,OSError): return
def side(x,m,k):
    """which Kalshi market is Polymarket market k's first outcome: (index, sign) list"""
    nm=[z[1] or "" for z in m["m"]]; two=len(x["names"])==2; res=[]
    kt=x["kt"].split(" vs "); 
    if x["p"][k]["o"] not in ('["Yes", "No"]',"['Yes', 'No']"):      # two teams
        A,B=(kt[0],kt[1]) if not x["swap"] else (kt[1],kt[0]) if len(kt)==2 else (None,None)
        sa=[like(A,n) for n in nm]; sb=[like(B,n) for n in nm]
        ia=[i for i in range(len(nm)) if sa[i]>=.9 and sa[i]>sb[i]]; ib=[i for i in range(len(nm)) if sb[i]>=.9 and sb[i]>sa[i]]
        if len(ia)==1: res.append((ia[0],1))
        if len(ib)==1 and len(nm)==2: res.append((ib[0],-1))
        return res
    l=(x["p"][k].get("l") or x["p"][k]["q"]); 
    if re.search("draw|tie",l,re.I): return [(i,1) for i,n in enumerate(nm) if re.search("tie|draw",n,re.I)]
    s=[like(l,n) for n in nm]; i=int(np.argmax(s)) if s else 0; return [(i,1)] if s and s[i]>=.9 and sorted(s)[-2:][0]<s[i] else []
def ffill(t,v,grid,age):
    i=np.searchsorted(t,grid,side="right")-1; ok=(i>=0); j=np.maximum(i,0); ok&=grid-t[j]<=age if len(t) else False; return np.where(ok,v[j],np.nan) if len(t) else np.full(len(grid),np.nan)
def table(pairs,dirs):
    X={x["slug"]:x for x in json.load(open(pairs) if pairs.endswith("json") else gzip.open(pairs,"rt"))}; KD={}; PD={}
    for d in dirs:
        for z in lines(f"{d}/kalshi.jsonl.gz"): KD[z["k"]]=z
        for z in lines(f"{d}/poly.jsonl.gz"): PD[z["slug"]]=z
    M=[]; TR=[]; miss=[0,0,0]
    for s,x in X.items():
        m=KD.get(x["k"]); q=PD.get(s)
        if not m or not q: miss[0]+=1; continue
        a=x["a"]-x["a"]%60; grid=np.arange(a,x["b"]+1,60); Q=np.array([[r[0],r[1],np.nan if r[2] is None else r[2],np.nan if r[3] is None else r[3]] for r in m["q"]],float) if m["q"] else np.zeros((0,4))
        for k,pm in enumerate(q["p"]):
            pr=x["p"][k]; sd=side(x,m,k)
            if not sd: miss[1]+=1; continue
            try: won=float(json.loads(pr["r"])[0]) if isinstance(pr["r"],str) else float(pr["r"][0])
            except Exception: won=np.nan
            b=[];o=[]
            for i,sg in sd:
                z=Q[Q[:,1]==i]; tt=m["t0"]+z[:,0]*60; B=ffill(tt,z[:,2]/100,grid,10**7); A=ffill(tt,z[:,3]/100,grid,10**7); b.append(B if sg>0 else 1-A); o.append(A if sg>0 else 1-B)
            kb=np.nanmax(np.stack(b),0) if len(b)>1 else b[0]; ka=np.nanmin(np.stack(o),0) if len(o)>1 else o[0]
            h=np.array(pm["h"],float) if pm["h"] else np.zeros((0,2)); p=ffill(h[:,0],h[:,1],grid,3600); n=len(grid); kr=[m["m"][i][2] for i,sg in sd]
            M.append(pd.DataFrame(dict(g=x["g"],slug=s,mk=k,t=grid,kb=kb,ka=ka,p=p,start=x["start"],end=x["end"],won=won)))
            if pm["tr"]: T=pd.DataFrame(pm["tr"],columns=["ts","y","size","yes","w"]); T["g"]=x["g"]; T["slug"]=s; T["mk"]=k; T["won1"]=won; T["start"]=x["start"]; T["end"]=x["end"]; TR.append(T)
            miss[2]+=1
    print("pairs",len(X),"without data",miss[0],"| markets without a partner",miss[1],"| markets",miss[2]); M=pd.concat(M,ignore_index=True); TR=pd.concat(TR,ignore_index=True); TR["c"]=np.where(TR.yes==1,TR.y,1-TR.y); TR["won"]=np.where(TR.yes==1,TR.won1,1-TR.won1); return M,TR
if __name__=="__main__":
    M,TR=table(sys.argv[1],sys.argv[3:]); M.to_pickle(sys.argv[2]+"_M.pkl"); TR.to_pickle(sys.argv[2]+"_T.pkl"); print(len(M),"minutes",len(TR),"trades"); print(M.groupby("g").agg(games=("slug","nunique"),minutes=("t","size"),kalshi=("kb",lambda z:round(z.notna().mean(),2)),poly=("p",lambda z:round(z.notna().mean(),2)),won=("won","mean")).to_string())

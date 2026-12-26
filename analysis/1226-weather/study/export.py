"""fit the day model on everything and write the bot's numbers (temps.json) and the models' errors to start from (errors.json).  export.py OUTDIR [POOL.json]"""
from day import *
out=sys.argv[1]; pool=json.load(open(sys.argv[2])) if len(sys.argv)>2 else {"high":[[0,.33,.75],[6,.25,.8],[99,.2,.9]],"low":[[0,.5,.6],[6,.4,.7],[99,.3,.8]]}
def main():
    tr=np.ones(len(R),bool); pred,o=step(tr,tr,verbose=True); W=o["W"]; f=o["f"]
    num={"weights":{n:[{SHORT[m]:round(float(W[r,l,m]),3) for m in range(len(SHORT)) if W[r,l,m]>0 or (m in G8)} for l in range(4)] for r,n in ((0,"world"),(1,"us"))},
         "echo":[round(float(x),3) for x in f],"rest":{n:{a:[round(float(x),3) for x in o[k][i]] for i,a in enumerate(("shift","sd","spread"))} for k,n in (("high","high"),("lowe","low"))},"pool":pool}
    json.dump(num,open(out+"/temps.json","w"),indent=1)
    # the errors as the bot keeps them
    O=hourly(); half,n0=15.,4.; q=.5**(1/half); off={}; last={}
    for m,n in enumerate(SHORT):
        S={s:[[0.,0.] for _ in range(24)] for s in st if s in G and (n!="nbm" or s[0]=="K")}; T=0
        for i in np.argsort(rt):
            r=int(rt[i])
            if r+24.5*3600>rt.max()+12*3600: continue
            for si,s in enumerate(st):
                if s not in S: continue
                for k in range(12,24):
                    j=(r-T00)//3600+k; c=S[s][(r//3600+k)%24]; c[0]*=q; c[1]*=q; y=O[si,j] if j<NT else np.nan; x=A[i,m,si,k]
                    if np.isfinite(y) and np.isfinite(x): c[0]+=float(y-x); c[1]+=1
            T=r
        off[n]={s:[[round(a,3),round(b,3)] for a,b in t] for s,t in S.items()}; last[n]=T
    import gzip
    d=json.loads(gzip.open(RAW+"wn3/past.json.gz").read()); t0=int(dt.datetime.fromisoformat(d["t0"]).replace(tzinfo=dt.timezone.utc).timestamp()); S={}
    for si,s in enumerate(st):
        if s not in d["st"] or s not in G: continue
        x=d["st"][s]["temperature_2m"]; c=[[0.,0.] for _ in range(24)]
        for i,v in enumerate(x):
            j=(t0-T00)//3600+i
            if not 0<=j<NT: continue
            y=O[si,j]; k=c[(t0//3600+i)%24]; k[0]*=q; k[1]*=q
            if v is not None and np.isfinite(y): k[0]+=float(y-v); k[1]+=1
        S[s]=c
    off["google"]={s:[[round(a,3),round(b,3)] for a,b in t] for s,t in S.items()}; last["google"]=0; print("Google's errors:",len(S),"airports, mean size",round(float(np.mean([abs(a/(b+n0)) for t in S.values() for a,b in t])),2))
    json.dump({"learned":last,"off":off},open(out+"/errors.json","w"),separators=(",",":")); print("written; learned up to",{k:str(dt.datetime.fromtimestamp(v,dt.timezone.utc)) for k,v in last.items()})
main()

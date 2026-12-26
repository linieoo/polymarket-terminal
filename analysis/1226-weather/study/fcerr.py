from base import *
import pickle
MODS,F=pickle.load(open("fc.pkl","rb")); O=pd.read_pickle("obsday.pkl"); O=O[O.n>=16]
rows=[]
for s,f in F.items():
    if s not in TZ: continue
    u0=int(dt.datetime.fromisoformat(f["t0"]).replace(tzinfo=dt.timezone.utc).timestamp())-f["off"]   # utc of the first hour
    tt=pd.to_datetime(u0+3600*np.arange(f["n"]),unit="s",utc=True).tz_convert(TZ[s]); d=np.array(tt.date); 
    for day in np.unique(d):
        i=np.where(d==day)[0]
        if len(i)<23: continue
        A=f["A"][:,:,i]; rows.append((s,day,*np.nanmax(A,2).ravel(),*np.nanmin(A,2).ravel()))
c=["st","d"]+[f"{k}_{m}_{l}" for k in ("mx","mn") for m in range(6) for l in range(4)]
D=pd.DataFrame(rows,columns=c); 
D=D.merge(O[["st","d","mx","mn","n"]],on=["st","d"]); D["mx"]/=10; D["mn"]/=10; D=D.sort_values(["st","d"]).reset_index(drop=True); D.to_pickle("fcday.pkl"); print(len(D),"station days")
for k in ("mx","mn"):
    print("\n",k,"mean abs error, raw | after the station's running bias (mean of the last 30 errors, shrunk)")
    out=[]
    for m in range(6):
        r=[MODS[m]]
        for l in range(4):
            e=D[k]-D[f"{k}_{m}_{l}"]; b=e.groupby(D.st).transform(lambda x:x.shift(1+ (l>0)).rolling(30,min_periods=5).sum()/(x.shift(1+(l>0)).rolling(30,min_periods=5).count()+3)); r+= [e.abs().mean(), (e-b)[b.notna()].abs().mean()]
        out.append(r)
    print(pd.DataFrame(out,columns=["model"]+[f"{a}{l}" for l in range(4) for a in ("raw","bc")]).round(3).to_string())

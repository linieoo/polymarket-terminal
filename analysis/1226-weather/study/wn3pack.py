"""all runs in a folder of polysim-weathernext -> one file: T[run, statistic, airport, hour] in hundredths of a degree C (-32768 = none).  wn3pack.py FOLDER OUT.npz [mean,p10,p50,p90]"""
import sys, glob, gzip, json, datetime as dt, numpy as np
src,out=sys.argv[1:3]; stats=(sys.argv[3] if len(sys.argv)>3 else "mean,p10,p50,p90").split(",")
fs=sorted(glob.glob(src+"/wn3-*.json.gz")); st=sorted(json.loads(gzip.open(fs[0]).read())); T=np.full((len(fs),len(stats),len(st),84),-32768,"int16"); t=np.zeros(len(fs),"int64")
for i,f in enumerate(fs):
    r=f.rsplit("wn3-",1)[1][:10]; t[i]=int(dt.datetime.strptime(r,"%Y%m%d%H").replace(tzinfo=dt.timezone.utc).timestamp())
    for k,s in enumerate(stats):
        d=json.loads(gzip.open(f"{src}/wn3{'' if s=='mean' else '_'+s}-{r}.json.gz").read())
        for j,x in enumerate(st): v=d[x]; T[i,k,j,:len(v)]=[-32768 if q is None else round(q*100) for q in v]
# neighbouring hours are alike: differences pack far better
D=T.copy(); D[...,1:]=T[...,1:]-T[...,:-1]; np.savez_compressed(out,D=D,t=t,st=np.array(st),stats=np.array(stats)); print(len(fs),"runs",dt.datetime.fromtimestamp(t.min(),dt.timezone.utc),"to",dt.datetime.fromtimestamp(t.max(),dt.timezone.utc),"| hours missing",round(float((T[:,0]==-32768)[:,:,1:49].mean()),4))

from base import *
import pickle
MOD={"_best_match":0,"_gfs_seamless":1,"_ecmwf_ifs025":2,"_icon_seamless":3,"_gem_seamless":4,"_jma_seamless":5}
L=collections.defaultdict(list)
for l in Z("wx-fc-live.jsonl.zst").splitlines():
    ts,st,m,first,off,h,d0,mx,mn=json.loads(l); u0=int(dt.datetime.fromisoformat(first).replace(tzinfo=dt.timezone.utc).timestamp())-off; L[st,MOD[m]].append((ts,u0,np.array([np.nan if x is None else x/10 for x in h],"float32")))
for k in L: L[k].sort(key=lambda x:x[0])
pickle.dump(dict(L),open("live.pkl","wb")); print(len(L), {k:len(v) for k,v in list(L.items())[:6]})

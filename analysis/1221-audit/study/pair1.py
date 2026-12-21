import sys; sys.path.insert(0,"/home/user/audit/work")
from pxlib import zread,D
import glob, pandas as pd, numpy as np
X=[]
use=["ts","exch_ts","start","series","secs_left","k","k_src","k_official","p_model","mean","sd","spot_lead","b1p","b1s","a1p","a1s"]
for p in sorted(glob.glob(D+"/audit2/feat-*.csv.zst")):
    x=zread(p,usecols=use,low_memory=False); x["series"]=x.series.astype(str).str.replace("m",""); X.append(x)
X=pd.concat(X); print(X.series.value_counts().to_dict())
for s,g in X.groupby("series"): print(s, g.secs_left.describe().round(1).to_dict(), g.start.nunique())
X=X.drop_duplicates(["start","series","ts"]); X.to_pickle("/tmp/feat_all.pkl")

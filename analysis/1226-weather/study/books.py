from base import *
import glob
L=[]
for f in sorted(glob.glob(RAW+"wx-books-*.csv.zst")):
    d=pd.read_csv(io.BytesIO(Z(f.split("/")[-1])),dtype=dict(t="int64",ev="int32",mk="int8",bid="float32",ask="float32",vol="int64")); L.append(d)
B=pd.concat(L,ignore_index=True); B["bid"]=(B.bid/1000).fillna(0); B["ask"]=(B.ask/1000).fillna(1); B=B.sort_values(["ev","mk","t"],kind="stable").reset_index(drop=True); B.to_pickle("booksq.pkl"); print(len(B),B.ev.nunique(),"events", time.strftime("%F %T",time.gmtime(B.t.min())),time.strftime("%F %T",time.gmtime(B.t.max()))); print(B.head(3)); 
sp=(B.ask-B.bid); print("spread percentiles",np.percentile(sp,[10,25,50,75,90]).round(3))

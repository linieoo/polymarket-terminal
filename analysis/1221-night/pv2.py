import numpy as np, pandas as pd
T=pd.read_pickle("/tmp/pv_T.pkl"); print(T.columns.tolist()); print(pd.to_datetime(T.start.min(),unit="s"),pd.to_datetime(T.start.max(),unit="s"),T.start.nunique(),len(T)); print(T[["pb","win","up","fee"]].describe().round(3).to_string())
for f in ("/home/user/audit/work/T5.pkl",):
    D=pd.read_pickle(f); print(f,D.columns.tolist(),len(D)); 
    if "start" in D: print(pd.to_datetime(D.start.min(),unit="s"),pd.to_datetime(D.start.max(),unit="s"),D.start.nunique())
    print(D.head(3).to_string())

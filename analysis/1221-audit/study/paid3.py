import sys; sys.path.insert(0,"/home/user/audit/work")
import numpy as np, pandas as pd
F=pd.read_pickle("/home/user/audit/work/F7.pkl"); print(F.columns.tolist(), len(F)); print(F.iloc[1000:1003].T.to_string())

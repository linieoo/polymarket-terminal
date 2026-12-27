import pandas as pd
for a in ("ga","go"):
    D=pd.read_pickle(f"gv_{a}.pkl"); print(a,"station shift sd",round(float(D.sh.std()),3),"width factor",D.fa.describe().round(2).to_dict()); D["sh"]=0.; D["fa"]=1.; D.to_pickle(f"gv_{a}n.pkl")

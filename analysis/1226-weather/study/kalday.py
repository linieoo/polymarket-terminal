"""Kalshi's opinion as rows for the money tests (day_kal.pkl): mean less the station difference of earlier days, spread + the scatter of that difference"""
import pandas as pd,numpy as np
D=pd.read_pickle("kalcmp.pkl"); D=D[D.kc.notna()&D.off.notna()].copy(); osd=np.where(D.kind=="high",.4,.45); osd=np.where(D.st=="KLGA",.8,np.where(D.st=="KORD",1.0,np.where(D.st=="KDAL",.6,osd)))
D["mu"]=D.kc-D.off; D["sh"]=0.; D["fa"]=1.; D["sd"]=np.sqrt(D.ksd**2+osd**2); D=D.drop(columns=["ev","w"],errors="ignore"); D.to_pickle("day_kal.pkl"); print(len(D),D.groupby("kind").st.unique().to_dict(),D.d.min(),D.d.max())

"""the hourly runs from Google's store against the free copy (4 a day, 9.65 h late): the same rule"""
from gstress import *
for new,old,nm in (("gv_ga.pkl","gv_go.pkl","hourly, from Google"),("gv_om.pkl","gv_omo.pkl","free copy, 4 a day")):
    D,PM,Q,q,P,W=fair(new,old,3); s=max(x for _,_,x in W); print(nm,{k[1]:x.round(2).tolist() for k,x in W.items() if k[0]=="high" and k[2]==s}); say(rule(D,P,q,.06,.06),nm+", 6c"); say(rule(D,P,q,.05,.05),nm+", 5c"); a=score(D,PM,Q,P); print(a.loc["high",["market","gain","t","gain since 14 Dec"]].T.to_string())

"""LightGBM models as plain lists, and their value without any library: [feature, threshold, left, right, where a missing value goes] or a leaf's number"""
import json, math
def plain(booster):
    out=[]
    for t in booster.dump_model()["tree_info"]:
        N=[]
        def add(n):
            i=len(N)
            if "leaf_value" in n and "split_feature" not in n: N.append(round(n["leaf_value"],5)); return i
            N.append(None); thr=n["threshold"]; cat=n["decision_type"]=="=="
            l=add(n["left_child"]); r=add(n["right_child"]); N[i]=[n["split_feature"],sorted(int(x) for x in thr.split("||")) if cat else round(thr,4),l,r,(r if cat else l if n["default_left"] else r)]; return i
        add(t["tree_structure"]); out.append(N)
    return out
def value(trees,x):
    s=0.
    for N in trees:
        n=N[0]
        while type(n) is list:
            v=x[n[0]]
            if v is None or v!=v: n=N[n[4]]
            elif type(n[1]) is list: n=N[n[2] if int(v) in n[1] else n[3]]
            else: n=N[n[2] if v<=n[1] else n[3]]
        s+=n
    return s
if __name__=="__main__":
    import numpy as np, lightgbm as lgb, time
    r=np.random.default_rng(1); X=r.normal(size=(4000,8)); X[:,0]=r.integers(0,48,4000); X[r.random(X.shape)<.05]=np.nan; X[:,0]=np.nan_to_num(X[:,0]); y=np.sin(X[:,0])+np.nan_to_num(X[:,1])*.5+r.normal(size=4000)
    b=lgb.train(dict(objective="huber",num_leaves=15,verbose=-1,categorical_feature=[0]),lgb.Dataset(X,y),200); T=plain(b); t=time.time(); p=[value(T,list(x)) for x in X[:500]]; t=time.time()-t; q=b.predict(X[:500]); print("largest difference",np.abs(np.array(p)-q).max(),"| size",len(json.dumps(T,separators=(",",":")))//1000,"KB |",round(t/500*1e6),"us a forecast")

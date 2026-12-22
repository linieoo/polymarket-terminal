"""The calm rule's past-trade tests with the fee that was really charged: 7 % before 21 Nov 2026 00:00 UTC, 1 % since then (calm2/oppreal charged 1 % on all days)."""
import re, pickle, json, sys, time, numpy as np, pandas as pd
src=open('/home/user/audit/slow/calm2.py').read()
def r(a,b,n=1):
    global src
    assert src.count(a)==n,(src.count(a),a); src=src.replace(a,b)
r('fee=.01*q*(1-q)','rt=np.where(A["T"].values<CUT,R0,.01); fee=rt*q*(1-q)'); r('feo=.01*qo*(1-qo)','feo=rt*qo*(1-qo)'); r('-.01*B.q*(1-B.q)','-np.where(B["T"].values<CUT,R0,.01)*B.q*(1-B.q)')
r('fe=.01*qq[i]*(1-qq[i])','fe=(R0 if T[i]<CUT else .01)*qq[i]*(1-qq[i])'); r("""pickle.load(open(f"seqtabm{o.get('lag',1)}-{c}.pkl","rb"))""",'DATA'); src=src.split('def run(o)')[0]
CUT=1795219200
R='"new":1,"q0":0.15,"q1":0.95'
S={"v17":'"lam":0,"quiet":0.04,"busy":0.04,"yt":-0.01',"v19":'"lam":0.5,"quiet":0.03,"busy":0.03,"yt":-0.01',"v22":'"lam":0.5,"quiet":0.02,"busy":0.02,"yt":-0.01',"v25":'"lam":1,"quiet":0.02,"busy":0.02,"yt":0',"v28":'"lam":0,"quiet":0.02,"busy":0.02,"yt":0'}
SPR={"hourly windows":dict(btc=.01,eth=.02,sol=.04,xrp=.03),"4-hour windows":dict(btc=.03,eth=.01,sol=.05,xrp=.03),"noon":dict(btc=.02,eth=.02,sol=.05,xrp=.05),"daily windows":dict(btc=.02,eth=.02,sol=.04,xrp=.03),"hourly strikes":dict(btc=.08,eth=.08,sol=.1,xrp=.1)}
def job(a):
    c,k=a; g={'R0':.01,'CUT':CUT}; exec(src,g); t=time.time(); D=[x for x in pickle.load(open(f'/home/user/audit/slow/seqtabm1-{c}.pkl','rb')) if k in x[0]]; g['DATA']=D; out={}
    for n in S:
        for test in ('first','late','against','hardest'):
            o=json.loads('{%s,%s}'%(R,S[n])); o['only']=k; o['late']=int(test in('late','hardest'))
            if test in ('against','hardest'): o['opp']=SPR[k][c]
            for r0 in (.01,.07):
                g['R0']=r0; s,put,nb,_,rec=g['one']((c,o)); out[n,test,r0]=(s,nb,sum(x[12] for x in rec if x[4]>=CUT),sum(x[12] for x in rec))
    return a,out,round(time.time()-t)
if __name__=="__main__":
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J=[(c,k) for c in ("btc","eth","sol","xrp") for k in SPR]; Z={}
    with ProcessPoolExecutor(4) as ex:
        for f in as_completed([ex.submit(job,j) for j in J]):
            a,o,t=f.result(); Z[a]=o; print(a,t,"s",flush=True); pickle.dump(Z,open("/home/user/audit/slow/calmfee.pkl","wb"))

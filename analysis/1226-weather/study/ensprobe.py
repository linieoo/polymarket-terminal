"""two airports (LaGuardia, Haneda): is the mean of the European ensemble, one day old, better than the single runs of the same age?"""
import io,contextlib,gzip
from curve import *
O=hourly(); t0=T00; D=lambda n: json.load(gzip.open(f"/home/user/audit/d/weather1226/probe/probe-{n}.json.gz"))
def ser(d,name):
    x=np.full(NT,np.nan); t=[int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp()) for s in d["hourly"]["time"]]; v=d["hourly"][name]
    for a,b in zip(t,v):
        j=(a-T00)//3600
        if 0<=j<NT and b is not None: x[j]=b
    return x
def corrected(x,o,lag=2):
    """hour-of-day correction from days that are over (as for the runs)"""
    e=(o-x).reshape(-1,24); q=.5**(1/15); s=np.zeros(24); w=np.zeros(24); out=np.full((NT//24,24),np.nan); b=x.reshape(-1,24)
    for d in range(NT//24):
        k=d-lag
        if k>=0: f=np.isfinite(e[k]); s=q*s+np.where(f,e[k],0); w=q*w+f
        out[d]=b[d]+s/(w+4)
    return out.ravel()
for i,s in enumerate(("KLGA","RJTT")):
    o=O[st.index(s)]; S={"IFS ensemble mean, 1 day old":corrected(ser(D(17)[i],"temperature_2m_previous_day1"),o)}
    for m,n in enumerate(SHORT):
        x=np.full(NT,np.nan)
        for ri,r in enumerate(rt):
            j=(r-T00)//3600
            for k in range(24,36):
                if j+k<NT: x[j+k]=A[ri,m,st.index(s),k]
        S[n+" 24-35 h"]=corrected(x,o)
    S["IFS ensemble newest"]=corrected(ser(D(16)[i],"temperature_2m"),o); S["WeatherNext 2 newest"]=corrected(ser(D(18)[i],"temperature_2m"),o)
    for n in ("ifs","aifs","icon"):
        x=np.full(NT,np.nan)
        for ri,r in enumerate(rt):
            j=(r-T00)//3600
            for k in range(0,12):
                if j+k<NT: x[j+k]=A[ri,SHORT.index(n),st.index(s),k]
        S[n+" 0-11 h"]=corrected(x,o)
    ok=np.all([np.isfinite(v) for v in S.values() if np.isfinite(v).mean()>.4],0)&np.isfinite(o); ok[:24*45]=False; print(s,ok.sum(),"hours"); print("  "+", ".join(f"{k} {np.abs(v-o)[ok].mean():.2f}" for k,v in S.items()))

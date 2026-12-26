"""load the single runs: A[run, model, station, hour] in degrees C, hour 0 = the run's hour"""
from base import *
import gzip, glob
MOD="ecmwf_ifs ecmwf_aifs025_single gfs_seamless icon_seamless gem_global ukmo_global_deterministic_10km meteofrance_arpege_world025 jma_gsm ncep_nbm_conus".split(); SHORT="ifs aifs gfs icon gem ukmo arpege jma nbm".split()
# hours after the run's start until it can be read at Open-Meteo (measured on 26 December)
AVAIL=np.array([6.6,5.7,5.5,5.5,5.1,7.3,4.8,9.6,1.0])
def load():
    fs=sorted(glob.glob(RAW+"runs/run-*.json.gz")); st=sorted(s for s in TZ if s!="ZSJN"); si={s:i for i,s in enumerate(st)}; A=np.full((len(fs),len(MOD),len(st),84),np.nan,"float32"); t=np.zeros(len(fs),"int64")
    for i,f in enumerate(fs):
        d=json.loads(gzip.open(f).read()); r=dt.datetime.strptime(f.split("run-")[1][:10],"%Y%m%d%H").replace(tzinfo=dt.timezone.utc); t[i]=int(r.timestamp()); off=int((t[i]-dt.datetime.fromisoformat(d["t0"]).replace(tzinfo=dt.timezone.utc).timestamp())//3600)
        for m,v in d["models"].items():
            if m not in MOD: continue
            for s,x in v.items():
                if s in si: x=np.array([np.nan if q is None else q/10 for q in x],"float32")[off:off+84]; A[i,MOD.index(m),si[s],:len(x)]=x
    return A,t,st
if __name__=="__main__":
    A,t,st=load(); np.savez_compressed("runs.npz",A=A,t=t,st=np.array(st)); print(A.shape,"runs",dt.datetime.fromtimestamp(t.min(),dt.timezone.utc),dt.datetime.fromtimestamp(t.max(),dt.timezone.utc)); print("share of values there by model:",{m:round(float(np.isfinite(A[:,i]).mean()),2) for i,m in enumerate(SHORT)}); print("last hour with data by model:",{m:int(np.where(np.isfinite(A[:,i]).any((0,1)))[0].max()) if np.isfinite(A[:,i]).any() else None for i,m in enumerate(SHORT)})

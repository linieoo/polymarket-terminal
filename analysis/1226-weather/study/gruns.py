"""Google's runs: load("wn3.npz") -> T[run, statistic, airport of runs.npz, hour] in degrees C, start times, names. standin(): made-up runs of the same shape, to test the scripts"""
from base import *
def load(fn="wn3.npz"):
    z=np.load(fn); D=z["D"]; T=np.cumsum(D,-1,dtype="int16") if D.dtype=="int16" else D; T=np.where(T==-32768,np.nan,T/100).astype("float32"); names=[str(s) for s in z["st"]]; st=[str(s) for s in np.load("runs.npz")["st"]]; U=np.full(T.shape[:2]+(len(st),84),np.nan,"float32"); k=[i for i,s in enumerate(st) if s in names]; U[:,:,k]=T[:,:,[names.index(st[i]) for i in k]]; return U,z["t"],[str(s) for s in z["stats"]],st
def standin(fn="wn3_fake.npz",seed=1,base=.55,grow=.02):
    """what the airports reported plus errors that grow with the hours ahead and are alike from run to run"""
    from curve import hourly, st, T00, NT
    O=hourly(); r0=T00+16*86400; t=np.arange(r0,T00+86*86400,3600); g=np.random.default_rng(seed); n=len(st); lead=np.arange(84); T=np.full((len(t),4,n,84),np.nan,"float32")
    # error of the forecast for hour u made by run r: a part that belongs to the hour (weather nobody foresees) times how far ahead, and an own small part
    u=g.normal(size=(n,NT+90)); 
    for i in range(1,u.shape[1]): u[:,i]=.9*u[:,i-1]+np.sqrt(1-.81)*u[:,i]
    off=g.normal(size=(n,24))*.7
    for i,r in enumerate(t):
        j=(r-T00)//3600+lead; y=np.where(j<NT,O[:,np.minimum(j,NT-1)],np.nan); s=base+grow*lead; m=y+u[:,j]*s+off[:,(r//3600+lead)%24]; m[:,0]=np.nan
        if r%21600: m[:,49:]=np.nan
        T[i,0]=m; T[i,1]=m-1.28*s; T[i,2]=m; T[i,3]=m+1.28*s
    np.savez(fn,D=np.where(np.isfinite(T),np.round(T*100),-32768).astype("int32"),t=t,st=np.array(st),stats=np.array("mean p10 p50 p90".split())); print("made up",T.shape)
if __name__=="__main__": standin()

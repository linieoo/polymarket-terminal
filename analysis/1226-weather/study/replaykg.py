"""Kalshi's bots with Google's news on top: their real code on 17 to 26 December (as replaykal.py), the news file written from the study's views (a grid of 15 minutes).  replaykg.py OUTDIR ARGSFILE [step s]"""
import sys; _a=sys.argv; sys.argv=["x"]
from replaykal import *
sys.argv=_a
def lg(p): return np.log(np.clip(p,.004,.996))
def load(f):
    D,PM,_,_=pd.read_pickle(f); k=((D.kind=="high")&D.st.str.startswith("K")&(D.tau>=u(2026,12,17))).values; return D[k][["ev","tau"]].reset_index(drop=True),PM[k]
u=lambda *a:int(dt.datetime(*a,tzinfo=dt.timezone.utc).timestamp())
A,PA=load("gb_ga.pkl"); B,PB=load("gb_go.pkl"); m=A.reset_index().merge(B.reset_index(),on=["ev","tau"],suffixes=("a","b")); N=lg(PA[m.indexa])-lg(PB[m.indexb]); BY={t:(g.ev.values,g.index.values) for t,g in m.groupby("tau")}
if __name__=="__main__":
    out=temps.Path(sys.argv[1])/"paper-kalshi"; step=int(sys.argv[3]) if len(sys.argv)>3 else 120; out.mkdir(parents=True); (out.parent/"paper-temps").mkdir()
    bots=temps.read_args(shlex.split(open(sys.argv[2]).read()),"","",TempBot.make)[1]; (out/"kalshi.json").write_text(json.dumps(known("2026-12-17"))); w=KWorld(u(2026,12,17,19),20); slug={i:e["slug"] for i,(t,e) in w.ev.items()}
    def every(p,t):
        g=(t-180)//900*900   # views of a grid time are used three minutes later at the earliest
        if g in BY: ev,i=BY[g]; p.news_file.write_text(json.dumps({"ts":t+step,"news":{slug[e]:[round(float(x),3) for x in N[j]] for e,j in zip(ev,i) if e in slug and np.isfinite(N[j]).all()}}))
    p,w,_=play(bots,u(2026,12,17,19),u(2026,12,26,22),step=step,numbers={},keep=str(out),w=w,every=every); print("done",len(bots),"bots")

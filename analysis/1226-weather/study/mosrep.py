import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from mosdata import *
import gzip; R=reps(); rows=[]
for s in st:
    t,v=R[s]; cut=int(dt.datetime(2026,10,1,3,tzinfo=dt.timezone.utc).timestamp())
    if len(t)==0: rows.append((s,0,0,"","")); continue
    f=MOSDIR+f"rep-{s}.json.gz"; raw=json.load(gzip.open(f)) if os.path.exists(f) else []; mr=pd.Series([(x[0]//60)%60 for x in raw]).value_counts(normalize=True).head(4).round(2).to_dict() if raw else {}
    g=G[s][0]; m2=pd.Series((g//60)%60).value_counts(normalize=True).head(3).round(2).to_dict(); rows.append((s,round((t<cut).sum()/365,1),round((t>=cut).sum()/87,1),str(mr),str(m2)))
print(pd.DataFrame(rows,columns=["st","a day before Oct","a day since","minutes in the archive","minutes in the study"]).to_string())

"""which other repeating questions of Polymarket have a twin on Kalshi?  text likeness of the titles, repeating patterns only"""
import json,gzip,re,collections as C,numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
P=[json.loads(l) for l in gzip.open("poly-events.jsonl.gz","rt")]; K=[json.loads(l) for l in gzip.open("kalshi-events.jsonl.gz","rt")]; S={s["ticker"]:s for s in json.load(gzip.open("kalshi-series.json.gz","rt"))}
N=[e for e in P if not {"sports","esports","games"}&set(e["tags"])]; one={}; 
for k in K:
    s=S.get(k[1],{}); 
    if s.get("category")=="Sports" or k[1].endswith("15M"): continue
    one.setdefault(k[1],[]).append(k)
ser=list(one); txt=[(S.get(s,{}).get("title") or "")+" "+re.sub(r"\d+"," ",(one[s][0][2] or "")) for s in ser]
mon=r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b"; norm=lambda s:re.sub(mon," ",re.sub(r"[\d,.$%#]+"," ",s.lower()))
pat=C.defaultdict(list)
for e in N: pat[re.sub(r"\s+"," ",norm(e["title"]))].append(e)
V=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,stop_words="english"); A=V.fit_transform([norm(t) for t in txt]); q=list(pat); B=V.transform(q); D=(B@A.T).tocsr(); out=[]
for i,p in enumerate(q):
    r=D[i].toarray().ravel(); j=np.argsort(-r)[:2]; out.append((len(pat[p]),sum(e["volume"] or 0 for e in pat[p]),pat[p][0]["title"][:70],[(ser[x],round(float(r[x]),2),(S.get(ser[x],{}).get("title") or "")[:36],len(one[ser[x]]),round(float(S.get(ser[x],{}).get("volume_fp") or 0)/1e6,1)) for x in j]))
print("patterns",len(out)); 
for n,v,t,m in sorted((o for o in out if o[0]>=2 and o[3][0][1]>=.33),key=lambda o:-o[0]*min(o[1],2e5))[:100]: print(f"{n:3d} ${v/1000:7.0f}k {t:70s} | {m[0][0]} {m[0][1]} {m[0][2]} ev{m[0][3]} {m[0][4]}m | {m[1][0]} {m[1][1]}")

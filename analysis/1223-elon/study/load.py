"""Elon post-count markets: events, posts, prices of the past ones (hist), minute books of the live ones."""
import bisect, glob, gzip, json, os, re
from datetime import datetime, timezone
import numpy as np
WHO=os.environ.get('WHO','elon'); D='/home/user/audit/d/elon1223/' if WHO=='elon' else '/none/'; H=f'/home/user/audit/d/{WHO}-history/'
ts=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
def rng(name):
    name=name.replace(',','')
    if name.startswith('<'): return 0,int(name[1:])-1
    m=re.match(r'(\d+)\+$',name)
    if m: return int(m[1]),10**6
    m=re.match(r'(\d+)\s*[-–]\s*(\d+)$',name); return (int(m[1]),int(m[2])) if m else None
def posts():
    seen={}
    for f in (H+'posts.jsonl.gz',D+'posts.jsonl.gz'):
        if not os.path.exists(f): continue
        for l in gzip.open(f,'rt'):
            r=json.loads(l)
            for p in (r['posts'] if 'posts' in r else [r]):
                k=p['platformId']; q=seen.get(k)
                t=(ts(p['createdAt']),ts(p['importedAt']),p.get('rt'),p.get('at'),p.get('len'),r.get('ts') if 'posts' in r else None)
                if q is None: seen[k]=t
    return sorted(seen.values())
import ssl
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York')
MON={m:i+1 for i,m in enumerate('january february march april may june july august september october november december'.split())}
def slug_window(slug,end=None):
    """...-december-24-december-26-2026 or ...-september-2-september-4: noon to noon in New York"""
    m=re.search(r'(january|february|march|april|may|june|july|august|september|october|november|december)-(\d+)-(january|february|march|april|may|june|july|august|september|october|november|december)-(\d+)(?:-(20\d\d))?$',slug)
    if not m:
        m=re.search(r'(january|february|march|april|may|june|july|august|september|october|november|december)-(20\d\d)$',slug)
        if not m: return None,end
        k=MON[m[1]]; y=int(m[2]); return datetime(y,k,1,tzinfo=NY).timestamp(),datetime(y+k//12,k%12+1,1,tzinfo=NY).timestamp()
    y=int(m[5]) if m[5] else datetime.fromtimestamp(end,timezone.utc).year
    y0=y-(MON[m[1]]>MON[m[3]])
    return datetime(y0,MON[m[1]],int(m[2]),12,tzinfo=NY).timestamp(),datetime(y,MON[m[3]],int(m[4]),12,tzinfo=NY).timestamp()
def window(e):
    """start of the count from the rules' text: '... from December 14 12:00 PM ET to December 16, 2026 12:00 PM ET'"""
    d=e.get('description') or ''
    m=re.search(r'(?:from|between)\s+(\w+) (\d+),?\s*(?:(\d{4}),?\s*)?(\d+):(\d+)\s*(AM|PM)\s*ET\s*(?:to|and|through)\s+(\w+) (\d+),?\s*(?:(\d{4}),?\s*)?(\d+):(\d+)\s*(AM|PM)\s*ET',d)
    end=ts(e['endDate'])
    if not m: return slug_window(e['slug'],end)
    y=int(m[9] or m[3] or datetime.fromtimestamp(end,timezone.utc).year); h=lambda a,b,c:(int(a)%12+(12 if c=='PM' else 0),int(b))
    t1=datetime(y,MON[m[7].lower()],int(m[8]),*h(m[10],m[11],m[12]),tzinfo=NY)
    y0=int(m[3]) if m[3] else y-(MON[m[1].lower()]>MON[m[7].lower()])
    t0=datetime(y0,MON[m[1].lower()],int(m[2]),*h(m[4],m[5],m[6]),tzinfo=NY)
    return t0.timestamp(),t1.timestamp()
def events(past=True):
    out={}
    for f in (H+'events.jsonl.gz',D+'events.jsonl.gz'):
        if not os.path.exists(f): continue
        for l in gzip.open(f,'rt'):
            e=json.loads(l); a,b=window(e); ms=[]
            for m in e['markets']:
                r=rng(m['groupItemTitle'] or ''); p=json.loads(m['outcomePrices']) if m.get('outcomePrices') else None
                if r: ms.append((r,m['groupItemTitle'],float(p[0]) if p else None))
            e.update(a=a,b=b,bins=sorted(ms)); out[e['slug']]=e
    return out
def prices(slug):
    for f in (D+'prices/',H+'prices/'):
        if os.path.exists(f+slug+'.json.gz'): return json.load(gzip.open(f+slug+'.json.gz','rt'))

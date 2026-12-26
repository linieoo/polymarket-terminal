"""The airports' own forecasts (TAF) of the last 30 days, many of them name the highest and lowest temperature: "TX14/2706Z TNM02/2622Z". (on the server, in ~/polymarket-terminal)
wxtaf.py OUT [DAYS]   asks aviationweather.gov for the forecasts in force at every third hour -> OUT/taf.jsonl.gz: {"st", "issued", "from", "to", "t": [["TX", 14, time], ...], "raw"}, each forecast once"""
import gzip, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); DAYS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
def say(*a): print(f"{datetime.now(timezone.utc):%H:%M:%S}", *a, flush=True)
def get(url, params, timeout=60):
    r = urllib.request.Request(url + "?" + urllib.parse.urlencode(params, safe=",:"), headers={"User-Agent": "polysim-side/1", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(r, timeout=timeout) as q:
        b = q.read(); b = gzip.decompress(b) if q.headers.get("Content-Encoding") == "gzip" else b; return json.loads(b) if b.strip() else []
S = sorted(s.get("icaoId") or s.get("id") for s in json.loads(Path("data/side/hist/stationinfo.json").read_text())); seen, n = {}, 0
def when(day, hour, near):
    """day of the month and hour (24 = midnight) next to a time"""
    for k in range(-2, 4):
        d = datetime.fromtimestamp(near, timezone.utc) + timedelta(days=k)
        if d.day == day: return int(d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()) + hour * 3600
now = datetime.now(timezone.utc).replace(minute=30, second=0, microsecond=0); t = now - timedelta(days=DAYS)
while t <= now:
    for i in range(0, len(S), 25):
        for k in range(3):
            try: rows = get("https://aviationweather.gov/api/data/taf", {"ids": ",".join(S[i:i + 25]), "format": "json", "date": f"{t:%Y%m%d_%H%M}"}); break
            except Exception as e: rows = []; say(t, repr(e)[:150]); time.sleep(5)
        for r in rows or []:
            raw = r.get("rawTAF") or ""; key = (r.get("icaoId"), r.get("validTimeFrom"), raw)
            if key in seen: continue
            v = r.get("validTimeFrom") or 0; seen[key] = {"st": r.get("icaoId"), "issued": r.get("issueTime"), "from": v, "to": r.get("validTimeTo"), "t": [[a, (-1 if m else 1) * int(x), when(int(d), int(h), v)] for a, m, x, d, h in re.findall(r"\b(TX|TN)(M?)(\d\d)/(\d\d)(\d\d)Z", raw)], "raw": raw}
        time.sleep(.7)
    n += 1
    if n % 40 == 1: say(t, len(seen), "forecasts so far, with temperatures:", sorted({v["st"] for v in seen.values() if v["t"]}))
    t += timedelta(hours=3)
with gzip.open(OUT / "taf.jsonl.gz", "wt") as f:
    for v in seen.values(): f.write(json.dumps(v, separators=(",", ":")) + "\n")
say("done", len(seen), "forecasts from", min((v["issued"] or "" for v in seen.values()), default=""), "| with temperatures:", {s: sum(v["st"] == s and bool(v["t"]) for v in seen.values()) for s in S})

"""Google's WeatherNext 3 from Open-Meteo (on the server, in ~/polymarket-terminal): wxwn3.py OUT
Once: its newest-run temperatures of every hour since 16 November at all stations (OUT/past.json.gz), for the stations' own errors.
Then for ever: every new run of it and of a few others, four days ahead with percentiles, as soon as Open-Meteo has it (OUT/MODEL-YYYYMMDDHH.json.gz).
Asks for the news file every 5 minutes; about 4 x 48 calls a day for each model."""
import gzip, json, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
def say(*a): print(f"{datetime.now(timezone.utc):%d %H:%M:%S}", *a, flush=True)
def get(url, params=None, timeout=90):
    if params: url += "?" + urllib.parse.urlencode(params, safe=",:")
    r = urllib.request.Request(url, headers={"User-Agent": "polysim-side/1", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(r, timeout=timeout) as q:
        b = q.read(); return json.loads(gzip.decompress(b) if q.headers.get("Content-Encoding") == "gzip" else b)
S = {s.get("icaoId") or s.get("id"): (round(float(s["lat"]), 4), round(float(s["lon"]), 4)) for s in json.loads(Path("data/side/hist/stationinfo.json").read_text()) if s.get("lat") is not None}
WHERE = {"latitude": ",".join(str(a) for a, _ in S.values()), "longitude": ",".join(str(b) for _, b in S.values()), "timezone": "GMT"}
ENS, API = "https://ensemble-api.open-meteo.com", "https://api.open-meteo.com"; Q = "temperature_2m,temperature_2m_p10,temperature_2m_p25,temperature_2m_p50,temperature_2m_p75,temperature_2m_p90"
FOLLOW = {"google_weathernext3_ensemble_mean": (ENS, Q), "ecmwf_ifs025_ensemble_mean": (ENS, "temperature_2m,temperature_2m_spread"), "ecmwf_ifs": (API, "temperature_2m")}
def save(name, d):
    d = d if isinstance(d, list) else [d]
    with gzip.open(OUT / f"{name}.json.gz", "wt") as f: json.dump({"got": round(time.time()), "t0": d[0]["hourly"]["time"][0], "st": {s: {k: v for k, v in x["hourly"].items() if k != "time"} for s, x in zip(S, d)}}, f, separators=(",", ":"))
    n = sum(any(q is not None for q in x["hourly"]["temperature_2m"]) for x in d); say(name, "stations with data", n, "of", len(S)); return n
if not (OUT / "past.json.gz").exists():
    save("past", get("https://historical-forecast-api.open-meteo.com/v1/forecast", {**WHERE, "hourly": "temperature_2m", "models": "google_weathernext3_ensemble_mean", "start_date": "2026-11-16", "end_date": f"{datetime.now(timezone.utc):%Y-%m-%d}"}))
have = {}
while True:
    for m, (host, q) in FOLLOW.items():
        try:
            x = get(f"{host}/data/{m}/static/meta.json", timeout=20); run, there = x["last_run_initialisation_time"], x["last_run_availability_time"]
            if have.get(m) == run or time.time() - there < 660: continue          # some ten minutes pass until all its servers hand out the new run
            url = f"{host}/v1/ensemble" if host == ENS else f"{host}/v1/forecast"
            if save(f"{m}-{datetime.fromtimestamp(run, timezone.utc):%Y%m%d%H}", get(url, {**WHERE, "hourly": q, "models": m, "forecast_days": 4})): have[m] = run; say("   run", datetime.fromtimestamp(run, timezone.utc), "there at", datetime.fromtimestamp(there, timezone.utc))
        except Exception as e: say(m, repr(e)[:160])
        time.sleep(1)
    time.sleep(300 - time.time() % 300)

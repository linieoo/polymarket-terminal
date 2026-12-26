"""Is the newest run already in Open-Meteo's archive of single runs, and is it the same as in the ordinary forecast? (on the server, in ~/polymarket-terminal)
wxlive.py OUT          once: every model's newest run from both places, three airports, compared
wxlive.py OUT log N    for N hours: when each new run shows up in the news file and when in the archive, one line each in OUT/live.jsonl"""
import gzip, json, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
LAT, LON = "40.7792,52.315,35.5533", "-73.88,4.79,139.78"   # New York LaGuardia, Amsterdam, Tokyo Haneda
NEWS = {"ecmwf_ifs": ["ecmwf_ifs"], "ecmwf_aifs025_single": ["ecmwf_aifs025_single"], "gfs_seamless": ["ncep_gfs013", "ncep_gfs025", "ncep_hrrr_conus"], "icon_seamless": ["dwd_icon", "dwd_icon_eu", "dwd_icon_d2"], "gem_global": ["cmc_gem_gdps"],
        "ukmo_global_deterministic_10km": ["ukmo_global_deterministic_10km"], "meteofrance_arpege_world025": ["meteofrance_arpege_world025"], "jma_gsm": ["jma_gsm"], "ncep_nbm_conus": ["ncep_nbm_conus"]}
def say(*a): print(f"{datetime.now(timezone.utc):%d %H:%M:%S}", *a, flush=True)
def get(url, params=None, timeout=40):
    if params: url += "?" + urllib.parse.urlencode(params, safe=",:")
    r = urllib.request.Request(url, headers={"User-Agent": "polysim-side/1", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(r, timeout=timeout) as q:
        b = q.read(); return json.loads(gzip.decompress(b) if q.headers.get("Content-Encoding") == "gzip" else b)
def why(e):
    if isinstance(e, urllib.error.HTTPError):
        b = e.read()
        try: b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except OSError: pass
        return f"HTTP {e.code} {b[:120]!r}"
    return repr(e)[:120]
def news(n): x = get(f"https://api.open-meteo.com/data/{n}/static/meta.json", timeout=20); return x["last_run_initialisation_time"], x["last_run_availability_time"]
def hours(d): return [dict(zip(x["hourly"]["time"], x["hourly"]["temperature_2m"])) for x in (d if isinstance(d, list) else [d])]
def one(m, run, lat=LAT, lon=LON): return hours(get("https://single-runs-api.open-meteo.com/v1/forecast", {"latitude": lat, "longitude": lon, "hourly": "temperature_2m", "models": m, "run": f"{datetime.fromtimestamp(run, timezone.utc):%Y-%m-%dT%H:%M}", "forecast_hours": 84, "timezone": "GMT"}))
if "log" not in sys.argv:
    for m, L in NEWS.items():
        for n in L:
            try: run, there = news(n)
            except Exception as e: say(m, n, "news:", why(e)); continue
            try:
                a = one(m, run); b = hours(get("https://api.open-meteo.com/v1/forecast", {"latitude": LAT, "longitude": LON, "hourly": "temperature_2m", "models": m, "past_days": 1, "forecast_days": 5, "timezone": "GMT"})); r = []
                for x, y in zip(a, b):
                    k = [t for t in x if x[t] is not None and y.get(t) is not None]; d = [abs(x[t] - y[t]) for t in k]; r.append(f"{sum(v is not None for v in x.values())}/{len(x)} there, {sum(q < .051 for q in d)} of {len(d)} equal, most {max(d, default=0):.1f}")
                say(m, "| newest", n, f"{datetime.fromtimestamp(run, timezone.utc):%d %H}z, in the news for {(time.time()-there)/3600:.1f} h |", " | ".join(r))
            except Exception as e: say(m, "| newest", n, f"{datetime.fromtimestamp(run, timezone.utc):%d %H}z, in the news for {(time.time()-there)/3600:.1f} h |", why(e))
            time.sleep(.5)
else:
    end = time.time() + 3600 * float(sys.argv[3]); seen = {}; wait = {}
    while time.time() < end:
        t = time.time()
        for m, L in NEWS.items():
            try:
                run, there = news(L[0])
                if m in seen and run != seen[m]: wait[m, run] = (time.time(), there)
                seen[m] = run
            except Exception: pass
            time.sleep(.2)
        for (m, run), (first, there) in list(wait.items()):
            try:
                x = one(m, run, "40.7792", "-73.88")[0]; n = sum(v is not None for v in x.values())
                if n > 20:
                    with open(OUT / "live.jsonl", "a") as f: f.write(json.dumps({"model": m, "run": run, "news": there, "seen": round(first), "archive": round(time.time()), "hours": n}) + "\n")
                    del wait[m, run]
            except Exception: pass
        time.sleep(max(1, 60 - (time.time() - t)))

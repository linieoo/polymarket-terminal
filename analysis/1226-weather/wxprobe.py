"""Can past runs of Google's WeatherNext 3 (and of the ensembles) be had from Open-Meteo, and when do new runs come in? (on the server, in ~/polymarket-terminal)
wxprobe.py OUT          one line per question; answers with data are kept in OUT/probe-N.json.gz
wxprobe.py OUT log      every 15 minutes the time of the newest run of every model, one line per change in OUT/meta.jsonl (never ends)"""
import gzip, json, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
LAT, LON = "40.7792,35.5533", "-73.88,139.78"   # New York LaGuardia, Tokyo Haneda
NOW = datetime.now(timezone.utc); D = lambda n: f"{NOW - timedelta(days=n):%Y-%m-%d}"
def say(*a): print(*a, flush=True)
def get(url, params=None, timeout=60):
    if params: url += "?" + urllib.parse.urlencode(params, safe=",:")
    r = urllib.request.Request(url, headers={"User-Agent": "polysim-side/1", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(r, timeout=timeout) as q:
        b = q.read(); return json.loads(gzip.decompress(b) if q.headers.get("Content-Encoding") == "gzip" else b)
def why(e):
    if isinstance(e, urllib.error.HTTPError):
        b = e.read()
        try: b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except OSError: pass
        return f"HTTP {e.code} {b[:170]!r}"
    return repr(e)[:170]
HOST = dict(ens="https://ensemble-api.open-meteo.com/v1/ensemble", one="https://single-runs-api.open-meteo.com/v1/forecast", one_ens="https://single-runs-api.open-meteo.com/v1/ensemble",
            prev="https://previous-runs-api.open-meteo.com/v1/forecast", prev_ens="https://previous-runs-api.open-meteo.com/v1/ensemble", hist="https://historical-forecast-api.open-meteo.com/v1/forecast",
            hist_ens="https://historical-forecast-api.open-meteo.com/v1/ensemble", plain="https://api.open-meteo.com/v1/forecast")
W3, P = "google_weathernext3_ensemble_mean", "temperature_2m,temperature_2m_p10,temperature_2m_p25,temperature_2m_p50,temperature_2m_p75,temperature_2m_p90"
RUN = {"run": D(6) + "T00:00", "forecast_hours": 84}; OLD = {"run": "2026-10-10T00:00", "forecast_hours": 84}
ASK = [("ens", W3, P, {"past_days": 3, "forecast_days": 3}), ("ens", W3, P, {"start_date": "2026-09-20", "end_date": D(-2)}), ("ens", W3, "temperature_2m_previous_day1,temperature_2m_previous_day2", {"start_date": D(20), "end_date": D(0)}),
       ("ens", W3, P, RUN), ("one", W3, "temperature_2m", RUN), ("one_ens", W3, P, RUN), ("one_ens", W3, P, OLD), ("one", W3, "temperature_2m", OLD), ("prev", W3, "temperature_2m_previous_day1,temperature_2m_previous_day2", {"start_date": "2026-10-01", "end_date": D(0)}),
       ("prev_ens", W3, "temperature_2m_previous_day1,temperature_2m_previous_day2", {"start_date": "2026-10-01", "end_date": D(0)}), ("hist", W3, "temperature_2m", {"start_date": "2026-10-01", "end_date": D(0)}),
       ("hist_ens", W3, P, {"start_date": "2026-10-01", "end_date": D(0)}), ("plain", W3, "temperature_2m", {"past_days": 2, "forecast_days": 3}),
       ("one_ens", "ecmwf_ifs025", "temperature_2m", RUN), ("one_ens", "ecmwf_ifs025_ensemble_mean", "temperature_2m,temperature_2m_spread", RUN), ("one", "ecmwf_ifs025_ensemble_mean", "temperature_2m", RUN),
       ("ens", "ecmwf_ifs025_ensemble_mean", "temperature_2m,temperature_2m_spread", {"start_date": "2026-10-01", "end_date": D(-2)}), ("prev", "ecmwf_ifs025_ensemble_mean", "temperature_2m_previous_day1", {"start_date": "2026-10-01", "end_date": D(0)}),
       ("ens", "google_weathernext2_ensemble_mean", "temperature_2m,temperature_2m_spread", {"start_date": "2026-10-01", "end_date": D(-2)})]
MODELS = """ecmwf_ifs ecmwf_ifs025 ecmwf_aifs025_single ncep_gfs013 ncep_gfs025 ncep_hrrr_conus ncep_nbm_conus dwd_icon dwd_icon_eu dwd_icon_d2 cmc_gem_gdps cmc_gem_hrdps ukmo_global_deterministic_10km
ukmo_uk_deterministic_2km meteofrance_arpege_world025 meteofrance_arpege_europe meteofrance_arome_france_hd jma_gsm jma_msm kma_ldps kma_gdps cma_grapes_global""".split()
ENS = "google_weathernext3 google_weathernext3_ensemble_mean google_weathernext3_ensemble google_weathernext2 google_weathernext2_ensemble google_weathernext2_ensemble_mean ecmwf_ifs025_ensemble ecmwf_ifs025_ensemble_mean ecmwf_aifs025_ensemble ecmwf_ifs_europe_ensemble ukmo_global_ensemble_20km ncep_gefs025".split()
def news(first):
    out = {}
    for host, L in (("api", MODELS), ("ensemble-api", ENS)):
        for m in L:
            if not first and (host, m) not in KNOWN: continue
            try: x = get(f"https://{host}.open-meteo.com/data/{m}/static/meta.json", timeout=20); out[host, m] = (x.get("last_run_initialisation_time"), x.get("last_run_availability_time"), x.get("last_run_modification_time"), x.get("update_interval_seconds"))
            except Exception as e:
                if first: say("  no news file:", host, m, why(e)[:60])
            time.sleep(.15)
    return out
T = lambda s: f"{datetime.fromtimestamp(s, timezone.utc):%d %H:%M}" if s else None
if "log" in sys.argv:
    KNOWN = news(True); old = {}; say("following", len(KNOWN), "models")
    while True:
        t = time.time(); new = news(False)
        with open(OUT / "meta.jsonl", "a") as f:
            for k, v in new.items():
                if old.get(k) != v: f.write(json.dumps({"seen": round(time.time()), "model": k[1], "run": v[0], "there": v[1], "modified": v[2]}) + "\n")
        old |= new; time.sleep(max(1, 900 - (time.time() - t)))
for i, (h, m, v, q) in enumerate(ASK):
    try:
        d = get(HOST[h], {"latitude": LAT, "longitude": LON, "hourly": v, "models": m, "timezone": "GMT", **q}); d = d if isinstance(d, list) else [d]; H = d[0]["hourly"]; r = []
        for k, x in H.items():
            if k == "time": continue
            g = [j for j, y in enumerate(x) if y is not None]; r.append(f"{k}: {len(g)}/{len(x)}" + (f" {H['time'][g[0]]}..{H['time'][g[-1]]} e.g. {x[g[len(g)//2]]}" if g else ""))
        with gzip.open(OUT / f"probe-{i}.json.gz", "wt") as f: json.dump(d, f)
        say(i, h, m, q, "|", len(d), "places |", " | ".join(r)[:420])
    except Exception as e: say(i, h, m, q, "|", why(e))
    time.sleep(.6)
say("newest runs (UTC):", {m: (T(v[0]), T(v[1])) for (_, m), v in news(True).items()})

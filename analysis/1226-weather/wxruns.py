"""Single model runs of the temperature forecast for every station with a temperature market (on the server, in ~/polymarket-terminal):
wxruns.py OUT FIRST LAST CALLS_PER_HOUR [probe]
Open-Meteo's archive of single runs, 00 and 12 UTC, newest first, all stations in one request (one call a station).
OUT/run-YYYYMMDDHH.json.gz: {model: {station: [hourly 2 m temperature x10, from the run's hour on, 84 hours]}}; OUT/meta.json: when each model's newest run came in.
Resumes: files that exist are skipped. Stops for the hour on 429."""
import gzip, json, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); T0 = time.time()
API = "https://single-runs-api.open-meteo.com/v1/forecast"; HOURS = 84
WANT = ("ecmwf_ifs ecmwf_aifs025_single gfs_seamless gfs_global icon_seamless icon_global gem_global ukmo_global_deterministic_10km "
        "meteofrance_arpege_world025 jma_gsm cma_grapes_global kma_gdps ncep_nbm_conus gfs_graphcast025 google_weathernext2").split()
def say(*a): print(f"{datetime.now(timezone.utc):%H:%M:%S}", *a, flush=True)
def get(url, params=None, timeout=60):
    if params: url += "?" + urllib.parse.urlencode(params, safe=",:")
    r = urllib.request.Request(url, headers={"User-Agent": "polysim-side/1", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(r, timeout=timeout) as q:
        b = q.read(); return json.loads(gzip.decompress(b) if q.headers.get("Content-Encoding") == "gzip" else b)
def stations():
    p = Path("data/side/hist/stationinfo.json"); L = json.loads(p.read_text()); S = {}
    for s in L:
        i = s.get("icaoId") or s.get("id")
        if i and s.get("lat") is not None: S[i] = (round(float(s["lat"]), 4), round(float(s["lon"]), 4))
    return S
def ask(run, models, S):
    ids = list(S); d = get(API, {"latitude": ",".join(str(S[i][0]) for i in ids), "longitude": ",".join(str(S[i][1]) for i in ids), "hourly": "temperature_2m",
                                 "models": ",".join(models), "run": f"{run:%Y-%m-%dT%H:%M}", "forecast_hours": HOURS, "timezone": "GMT"}, 120)
    d = d if isinstance(d, list) else [d]; out = {m: {} for m in models}
    for i, x in zip(ids, d):
        h = x["hourly"]
        for m in models:
            v = h.get(f"temperature_2m_{m}") or (h.get("temperature_2m") if len(models) == 1 else None)
            if v and any(q is not None for q in v): out[m][i] = [None if q is None else round(q * 10) for q in v]
    return {"t0": d[0]["hourly"]["time"][0], "models": {m: v for m, v in out.items() if v}}
def why(e):
    if isinstance(e, urllib.error.HTTPError):
        b = e.read()
        try: b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except OSError: pass
        return f"HTTP {e.code} {b[:160]!r}"
    return repr(e)[:160]
def main():
    S = stations(); a, b = (datetime.strptime(x, "%Y-%m-%d").replace(tzinfo=timezone.utc) for x in sys.argv[2:4]); rate = float(sys.argv[4]); say(len(S), "stations", a.date(), "to", b.date())
    good = OUT / "models.json"
    if good.exists(): M = json.loads(good.read_text())
    else:
        M = []; one = dict(list(S.items())[:1]) | ({"KLGA": S["KLGA"]} if "KLGA" in S else {}); meta = {}
        for m in WANT:
            ok = []
            for r in (b - timedelta(days=2), a):
                try: q = ask(r, [m], one)["models"]; ok.append(len(q.get(m, {})))
                except Exception as e: ok.append(why(e))
                time.sleep(.4)
            try: x = get(f"https://api.open-meteo.com/data/{m}/static/meta.json"); meta[m] = {k: x.get(k) for k in ("last_run_initialisation_time", "last_run_availability_time", "update_interval_seconds", "temporal_resolution_seconds")}
            except Exception as e: meta[m] = why(e)[:40]
            say(m, "stations of 2 with data, new run | old run:", *ok, "| newest run:", meta[m])
            if all(isinstance(o, int) and o for o in ok): M.append(m)
        good.write_text(json.dumps(M)); (OUT / "meta.json").write_text(json.dumps(meta)); say("models used:", M)
    if "probe" in sys.argv: return
    runs = [b + timedelta(hours=12) - timedelta(hours=12 * i) for i in range(2 * ((b - a).days + 1))]; wait = 3600 * len(S) / rate; n = 0
    for r in runs:
        f = OUT / f"run-{r:%Y%m%d%H}.json.gz"
        if f.exists() or r > datetime.now(timezone.utc) - timedelta(hours=9): continue
        t = time.time()
        for k in range(4):
            try: d = ask(r, M, S); break
            except Exception as e:
                w = why(e); say(f.name, w)
                if "429" in w: time.sleep(3660 - time.time() % 3600)   # the quota of the hour or the day is used up
                else: time.sleep(20 * (k + 1))
        else: continue
        with gzip.open(f, "wt") as o: json.dump(d, o, separators=(",", ":"))
        n += 1
        if n % 10 == 1: say(f.name, {m: len(v) for m, v in d["models"].items()}, f"{f.stat().st_size/1e3:.0f} KB,", n, "runs so far")
        time.sleep(max(0, wait - (time.time() - t)))
    say("done:", n, "runs")
main()

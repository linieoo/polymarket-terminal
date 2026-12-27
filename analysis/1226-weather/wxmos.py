"""Fifteen months of day-old forecasts with clouds, wind and moisture, and the airports' reports of the same time: to learn on which kind of day the models are wrong, and where.
(on the server, in ~/polymarket-terminal)
wxmos.py OUT reports              all reports from Iowa's archive (outside the US it files half of the routine ones as special: tell them apart by their minute): OUT/rep-ICAO.json.gz = [[time, temperature (tenths C), dew point (C), wind from, wind (kt), clouds (0..8)], ...]
wxmos.py OUT probe                which models and variables the archive of earlier runs has, one airport, ten days
wxmos.py OUT forecasts MODEL...   OUT/MODEL-ICAO-FIRSTDAY.json.gz = {"t0": first hour, "v": {variable: [every hour]}}; waits so that no more than RATE calls an hour are used; resumes"""
import csv, gzip, io, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); RATE = 4400.0
A, B = "2025-10-01", "2026-12-26"
PREV = "https://previous-runs-api.open-meteo.com/v1/forecast"; IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
VARS = [f"{v}_previous_day1" for v in ("temperature_2m", "dew_point_2m", "cloud_cover", "wind_speed_10m", "wind_direction_10m", "pressure_msl", "precipitation", "shortwave_radiation")] + ["temperature_2m_previous_day2", "temperature_2m"]
def say(*a): print(f"{datetime.now(timezone.utc):%H:%M:%S}", *a, flush=True)
def get(url, params, timeout=240, raw=False):
    r = urllib.request.Request(url + "?" + urllib.parse.urlencode(params, safe=",:", doseq=True), headers={"User-Agent": "polysim-side/1", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(r, timeout=timeout) as q:
        b = q.read(); b = gzip.decompress(b) if q.headers.get("Content-Encoding") == "gzip" else b
        return b.decode("utf-8", "replace") if raw else json.loads(b)
def why(e):
    if isinstance(e, urllib.error.HTTPError):
        b = e.read()
        try: b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except OSError: pass
        return f"HTTP {e.code} {b[:160]!r}"
    return repr(e)[:160]
S = {}
for s in json.loads(Path("data/side/hist/stationinfo.json").read_text()):
    i = s.get("icaoId") or s.get("id")
    if i and s.get("lat") is not None: S[i] = (round(float(s["lat"]), 4), round(float(s["lon"]), 4))
def parse(raw):
    body, _, rmk = raw.partition(" RMK"); t = None
    if x := re.search(r"\bT([01])(\d{3})[01]\d{3}\b", rmk): t = (-1 if x[1] == "1" else 1) * int(x[2])
    y = re.search(r"\s(M?)(\d\d)/(?:(M?)(\d\d)|//)?(?=\s|$)", body)
    if t is None and y: t = (-1 if y[1] else 1) * int(y[2]) * 10
    td = (-1 if y[3] else 1) * int(y[4]) if y and y[4] else None
    w = re.search(r"\s(\d{3}|VRB)(\d\d\d?)(?:G\d\d\d?)?(KT|MPS)\b", body); f = None if not w else int(w[2]) * (1 if w[3] == "KT" else 2)
    c = [{"FEW": 2, "SCT": 4, "BKN": 6, "OVC": 8, "VV": 8}[k] for k in re.findall(r"\s(FEW|SCT|BKN|OVC|VV)(?:\d{3}|///)", body)]
    return t, td, None if not w or w[1] == "VRB" else int(w[1]), f, max(c) if c else (0 if re.search(r"\b(CLR|SKC|CAVOK|NSC|NCD)\b", body) else None)
def reports():
    for s in S:
        p = OUT / f"rep-{s}.json.gz"
        if p.exists(): continue
        try:
            (y1, m1, d1), (y2, m2, d2) = A.split("-"), "2026-10-02".split("-")
            b = get(IEM, {"station": s[1:] if s[0] == "K" else s, "data": "metar", "year1": y1, "month1": m1, "day1": d1, "year2": y2, "month2": m2, "day2": d2, "tz": "Etc/UTC", "format": "onlycomma", "latlon": "no", "report_type": [3, 4]}, raw=True)
            rows = []
            for r in csv.DictReader(io.StringIO(b)):
                try: t = int(datetime.strptime(r["valid"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp())
                except (KeyError, TypeError, ValueError): continue
                x = parse(r.get("metar") or "")
                if x[0] is not None: rows.append([t, *x])
            p.write_bytes(gzip.compress(json.dumps(rows, separators=(",", ":")).encode())); say(s, len(rows), "reports", rows[0] if rows else "", b[:80] if not rows else "")
        except Exception as e: say(s, why(e))
        time.sleep(3)
def fetch(m, s, a=A, b=B, vars=VARS):
    d = get(PREV, {"latitude": S[s][0], "longitude": S[s][1], "hourly": ",".join(vars), "models": m, "start_date": a, "end_date": b, "timezone": "GMT"}); return d["hourly"]
if sys.argv[2] == "reports": reports()
elif sys.argv[2] == "probe":
    for m in "icon_seamless ecmwf_ifs ecmwf_ifs025 ecmwf_aifs025_single ukmo_global_deterministic_10km gfs_seamless ncep_nbm_conus".split():
        for a, b in (("2025-10-02", "2025-10-06"), ("2026-11-02", "2026-11-06")):
            try: h = fetch(m, "KLGA", a, b); say(m, a, {k.replace("_previous_day", "~"): sum(x is not None for x in v) for k, v in h.items() if k != "time"})
            except Exception as e: say(m, a, why(e))
            time.sleep(.5)
else:
    # short pieces, the winter first: one long request takes minutes and then blocks the next ("too many concurrent requests")
    few = [f"{v}_previous_day1" for v in ("temperature_2m", "dew_point_2m", "cloud_cover", "wind_speed_10m", "wind_direction_10m")] + VARS[-2:]
    for a, b in (("2026-09-01", B), ("2025-10-01", "2025-12-31"), ("2026-01-01", "2026-03-31"), ("2026-04-01", "2026-08-31")):
        cost = ((datetime.fromisoformat(b) - datetime.fromisoformat(a)).days + 1) / 14; wait = 3600 * cost / RATE; say(a, b, "costs", round(cost, 1), "calls an airport: at most one every", round(wait), "s")
        for m in sys.argv[3:]:
            t0, n = time.time(), 0
            for s in S:
                p = OUT / f"{m}-{s}-{a}.json.gz"
                if p.exists(): continue
                for k in range(12):
                    t = time.time()
                    try:
                        h = fetch(m, s, a, b, VARS if m == "icon_seamless" else few); v = {n_: [None if x is None else round(x, 1) for x in q] for n_, q in h.items() if n_ != "time" and any(x is not None for x in q)}
                        p.write_bytes(gzip.compress(json.dumps({"t0": h["time"][0], "v": v}, separators=(",", ":")).encode())); n += 1; time.sleep(max(.5, wait - (time.time() - t))); break
                    except urllib.error.HTTPError as e:
                        x = why(e); say(m, s, a, x)
                        if e.code == 400: break
                        time.sleep(3600 - time.time() % 3600 + 5 if "ourly" in x else 7200 if "aily" in x else 65 if "inutely" in x else 25)
                    except Exception as e: say(m, s, a, why(e)); time.sleep(20)
            say(m, a, n, "airports in", round(time.time() - t0), "s")
say("done")

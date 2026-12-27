#!/usr/bin/env python3
"""Thermometers that show the temperature before the airport's official report does: what is there, how early, and past days for a test.

  wxtherm.py kalshi OUTDIR [FIRST_DAY] [LAST_DAY]   Kalshi's weather index: one-minute readings of the US airports with the moment they were received
  wxtherm.py past OUTDIR                            past readings of Haneda (JMA), Helsinki (FMI), Changi (data.gov.sg) and Munich (DWD)
  wxtherm.py probe OUTDIR MINUTES                   asks every live source again and again: its newest reading and how old that was

Public pages only, no keys, nothing is sent but the question.
"""
import csv, datetime as dt, gzip, io, json, os, re, sys, time, urllib.error, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

UTC = dt.timezone.utc
AGENT = {"User-Agent": "polysim-research/1.0", "Accept-Encoding": "gzip"}
OURS = {"KLGA", "KORD", "KHOU", "KSFO", "KDAL", "KLAX", "KMIA", "KATL", "KAUS", "KDEN", "KSEA"}
INDEX = "https://external-api.kalshi.com/trade-api/v2/live_data/weather/"
CITIES = """miami nyc new_york new-york newyork chicago chi chicago_metro austin denver houston dallas dfw dallas_fort_worth los_angeles los-angeles losangeles la
coastal_la coastal_los_angeles lax san_francisco san-francisco sanfrancisco sf sfo bay_area seattle atlanta philadelphia boston phoenix las_vegas las-vegas lasvegas
minneapolis washington_dc washington-dc washington dc kansas_city kansas-city kansascity kc san_antonio san-antonio new_orleans detroit oklahoma_city""".split()


def get(url, timeout=30):
    """(status, body); never raises"""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=timeout) as r:
            b = r.read()
            return r.status, gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300]
    except Exception as e:  # noqa: BLE001  a source that doesn't answer is a finding, not a failure
        return 0, repr(e)[:300].encode()


def stamp(t):
    return dt.datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- Kalshi's index
def readings(body):
    for p in json.loads(body).get("timeseries") or []:
        for s in p.get("stations") or []:
            yield p["t"] // 1000, p.get("status"), s


def kalshi(out, first, last):
    good, seen = {}, set()
    for c in CITIES:
        st, b = get(f"{INDEX}{c}?last_sec=900&detailed=true")
        time.sleep(0.3)
        if st != 200:
            continue
        r = list(readings(b))
        ids = tuple(sorted({s["station_id"] for _, _, s in r}))
        if not ids or ids in seen:
            continue
        seen.add(ids)
        good[c] = ids
        late = sorted((s["received_at_ms"] - s["obs_time_ms"]) / 60000 for _, _, s in r if s.get("received_at_ms") and s.get("obs_time_ms"))
        print(c, "stations", *ids, "| received after, minutes:", [round(late[int(len(late) * q)], 1) for q in (.1, .5, .9)] if late else "-", flush=True)
        if c == "miami" or c.startswith("n"):
            open(f"{out}/index-{c}.json", "wb").write(b[-20000:])
    want = [c for c, ids in good.items() if any(i[:4] in OURS for i in ids)]
    days = [first + dt.timedelta(days=i) for i in range((last - first).days + 1)]
    print("cities with our airports:", want, "days", days[0], days[-1], flush=True)
    with gzip.open(f"{out}/kalshi-minutes.csv.gz", "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow("station t temp_f obs_ms received_ms source code status".split())
        for c in want:
            n = miss = 0
            for d in days:
                a = int(dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() * 1000)
                parts = [(a, a + 86400000 - 1)]
                while parts:
                    x, y = parts.pop(0)
                    st, b = get(f"{INDEX}{c}?from={x}&to={y}&detailed=true", 60)
                    time.sleep(1.0)
                    if st != 200:
                        if y - x > 4 * 3600000:
                            m = (x + y) // 2
                            parts = [(x, m), (m + 1, y)] + parts
                        else:
                            miss += 1
                            if miss == 1:
                                print("  ", c, d, st, b[:200], flush=True)
                        continue
                    for t, status, s in readings(b):
                        if s["station_id"][:4] in OURS:
                            w.writerow([s["station_id"], t, s.get("temp_f"), s.get("obs_time_ms"), s.get("received_at_ms"), s.get("source"), s.get("primary_code"), status])
                            n += 1
            print(c, n, "readings of our airports,", miss, "windows without an answer", flush=True)


# ---------------------------------------------------------------- past days elsewhere
def fmi(a, b, step):
    st, x = get("https://opendata.fmi.fi/wfs?service=WFS&version=2.0.0&request=getFeature&storedquery_id=fmi::observations::weather::simple&fmisid=100968&parameters=t2m"
                f"&timestep={step}&starttime={a:%Y-%m-%dT%H:%M:%SZ}&endtime={b:%Y-%m-%dT%H:%M:%SZ}", 60)
    x = x.decode("utf8", "replace")
    r = re.findall(r"<BsWfs:Time>(.*?)</BsWfs:Time>.*?<BsWfs:ParameterValue>(.*?)</BsWfs:ParameterValue>", x, re.S)
    return st, [(dt.datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp(), float(v)) for t, v in r], x[:300]


def jma(day, block):
    st, b = get(f"https://www.jma.go.jp/bosai/amedas/data/point/44166/{day:%Y%m%d}_{block:02d}.json")
    if st != 200:
        return st, []
    z = dt.timezone(dt.timedelta(hours=9))
    return st, [(dt.datetime.strptime(k, "%Y%m%d%H%M%S").replace(tzinfo=z).timestamp(), v["temp"][0]) for k, v in json.loads(b).items() if v.get("temp")]


def changi(query=""):
    """one page of readings, newest interface first"""
    st, b = get("https://api-open.data.gov.sg/v2/real-time/api/air-temperature" + query)
    if st == 200:
        d = json.loads(b)["data"]
        return st, [(dt.datetime.fromisoformat(r["timestamp"]).timestamp(), x["value"]) for r in d["readings"] for x in r["data"] if x["stationId"] == "S24"], d.get("paginationToken")
    return st, [], b[:200]


def munich(kind):
    st, b = get(f"https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/10_minutes/air_temperature/{'now' if kind == 'now' else 'recent'}/10minutenwerte_TU_01262_{kind}.zip", 60)
    if st != 200:
        return st, []
    z = zipfile.ZipFile(io.BytesIO(b))
    out = []
    for line in z.read(next(n for n in z.namelist() if n.startswith("produkt"))).decode().splitlines()[1:]:
        c = line.split(";")
        t = dt.datetime.strptime(c[1].strip(), "%Y%m%d%H%M").replace(tzinfo=UTC).timestamp()
        if float(c[4]) > -90:
            out.append((t, float(c[4])))
    return st, out


def past(out):
    today = dt.datetime.now(UTC).date()
    since = dt.date(2026, 12, 16)
    days = [since + dt.timedelta(days=i) for i in range((today - since).days + 2)]
    rows = []
    n = 0
    for d in days:
        for h in range(0, 24, 3):
            st, r = jma(d, h)
            n += st != 200
            rows += [("RJTT", t, v) for t, v in r]
            time.sleep(0.15)
    print("JMA Haneda:", len(rows), "readings,", n, "blocks without an answer", flush=True)
    for step in (1, 10):
        k = len(rows)
        for d in days:
            a = dt.datetime(d.year, d.month, d.day, tzinfo=UTC)
            st, r, x = fmi(a, a + dt.timedelta(hours=23, minutes=59), step)
            if not r and d == days[0]:
                print("  FMI", step, st, x)
            rows += [(f"EFHK/{step}", t, v) for t, v in r]
            time.sleep(0.3)
        print("FMI Helsinki-Vantaa, step", step, ":", len(rows) - k, flush=True)
    k = len(rows)
    for d in days[:-1]:
        token = None
        for _ in range(60):
            st, r, token = changi(f"?date={d}" + (f"&paginationToken={token}" if token else ""))
            rows += [("WSSS", t, v) for t, v in r]
            time.sleep(0.6 if st == 200 else 3)
            if st != 200 or not token:
                if st != 200:
                    print("  Changi", d, st, token)
                break
    print("data.gov.sg Changi:", len(rows) - k, flush=True)
    k = len(rows)
    for kind in ("akt", "now"):
        st, r = munich(kind)
        rows += [("EDDM", t, v) for t, v in r if t >= dt.datetime(2026, 10, 20, tzinfo=UTC).timestamp()]
        print("DWD Munich airport", kind, st, len(r), "newest", stamp(r[-1][0]) if r else "-", flush=True)
    with gzip.open(f"{out}/past.csv.gz", "wt", newline="") as f:
        csv.writer(f).writerows(sorted(set(rows)))


# ---------------------------------------------------------------- how early is each source?
def probe(out, minutes):
    now = lambda: dt.datetime.now(UTC)  # noqa: E731

    def s_jma():
        n = now() + dt.timedelta(hours=9)
        st, r = jma(n.date(), n.hour // 3 * 3)
        return st, r

    def s_fmi():
        st, r, _ = fmi(now() - dt.timedelta(minutes=40), now(), 1)
        return st, r

    def s_sg():
        st, r, _ = changi()
        return st, r

    def s_munich():
        return munich("now")

    def s_israel():
        st, b = get("https://ims.gov.il/sites/default/files/ims_data/xml_files/imslasthour.xml")
        x = b.decode("utf8", "replace")
        raw.setdefault("israel", x[:30000])
        r = []
        for o in re.findall(r"<Observation>(.*?)</Observation>", x, re.S):
            name = re.search(r"<stn_name>(.*?)</stn_name>", o)
            t, v = re.search(r"<time_obs>(.*?)</time_obs>", o), re.search(r"<TD>(.*?)</TD>", o)
            if name and t and v and v[1].strip() and re.search("LOD|BEN GURION|BET DAGAN", name[1].upper()):
                r.append((dt.datetime.fromisoformat(t[1].strip()).replace(tzinfo=UTC).timestamp(), float(v[1]), name[1]))
        names["israel"] = sorted({m for m in re.findall(r"<stn_name>(.*?)</stn_name>", x)})
        return st, r

    def s_poland():
        st, b = get("https://danepubliczne.imgw.pl/api/data/meteo", 60)
        if st != 200:
            return st, []
        d = json.loads(b)
        names["poland"] = sorted({x.get("nazwa_stacji", "") for x in d if "WARSZ" in x.get("nazwa_stacji", "").upper() or "OK" in x.get("nazwa_stacji", "").upper()})
        raw.setdefault("poland", json.dumps([x for x in d if "WARSZ" in x.get("nazwa_stacji", "").upper()], ensure_ascii=False)[:20000])
        r = []
        for x in d:
            if "WARSZ" in x.get("nazwa_stacji", "").upper() and x.get("temperatura_powietrza") and x.get("temperatura_powietrza_data"):
                r.append((dt.datetime.fromisoformat(x["temperatura_powietrza_data"]).replace(tzinfo=UTC).timestamp(), float(x["temperatura_powietrza"]), x["nazwa_stacji"]))
        return st, r

    def s_nws():
        st, b = get("https://api.weather.gov/stations/KLGA/observations?limit=8")
        if st != 200:
            return st, []
        return st, [(dt.datetime.fromisoformat(f["properties"]["timestamp"]).timestamp(), f["properties"]["temperature"]["value"]) for f in json.loads(b)["features"] if f["properties"]["temperature"]["value"] is not None]

    def s_index(c):
        def f():
            st, b = get(f"{INDEX}{c}?last_sec=900&detailed=true")
            if st != 200:
                return st, []
            return st, [(t, s["temp_f"], s["station_id"]) for t, _, s in readings(b) if s["station_id"][:4] in OURS and s.get("temp_f") is not None and s.get("source") == "hf_asos"]
        return f

    raw, names = {}, {}
    src = {"japan": (s_jma, 1), "finland": (s_fmi, 1), "singapore": (s_sg, 1), "munich": (s_munich, 3), "israel": (s_israel, 2), "poland": (s_poland, 3), "nws": (s_nws, 2),
           "index-miami": (s_index("miami"), 1)}
    log = open(f"{out}/probe.csv", "a")
    seen = {}
    for k in range(minutes):
        t0 = time.time()

        def one(it):
            n, (f, every) = it
            if k % every:
                return None
            try:
                st, r = f()
            except Exception as e:  # noqa: BLE001
                return n, -1, repr(e)[:120], []
            return n, st, "", r

        with ThreadPoolExecutor(8) as ex:
            for x in ex.map(one, src.items()):
                if x is None:
                    continue
                n, st, err, r = x
                if st != 200 or not r:
                    print(f"{time.time():.0f},{n},{st},,,{err}", file=log)
                for q in r:
                    key = (n, q[2] if len(q) > 2 else "", q[0])
                    if key not in seen:
                        seen[key] = 1
                        print(f"{time.time():.0f},{n},{st},{q[0]:.0f},{q[1]},{key[1]}", file=log)
        log.flush()
        time.sleep(max(0, 60 - (time.time() - t0)))
    json.dump({"raw": raw, "names": names}, open(f"{out}/probe-raw.json", "w"), ensure_ascii=False)
    log.close()
    late = {}
    for line in open(f"{out}/probe.csv"):
        a, n, st, t, v, s = line.rstrip("\n").split(",", 5)
        if t:
            late.setdefault((n, s), []).append((float(t), float(a) - float(t)))
    for key, x in sorted(late.items()):
        first = min(a for a, _ in x)
        y = sorted(d / 60 for a, d in x if a > first + 1200) or sorted(d / 60 for _, d in x)
        print(*key, "| readings", len(x), "| seen for the first time after, minutes: least", round(y[0], 1), "median", round(y[len(y) // 2], 1), "most", round(y[-1], 1))


if __name__ == "__main__":
    what, out = sys.argv[1:3]
    os.makedirs(out, exist_ok=True)
    if what == "kalshi":
        day = lambda i, d: dt.date.fromisoformat(sys.argv[i]) if len(sys.argv) > i else d  # noqa: E731
        kalshi(out, day(3, dt.date(2026, 12, 17)), day(4, dt.datetime.now(UTC).date()))
    elif what == "past":
        past(out)
    else:
        probe(out, int(sys.argv[3]))
    print("done", what, stamp(time.time()))

"""Cuts what polysim-side has collected about the temperature markets into small files (on the server, read only, in ~/polymarket-terminal):   wxcut.py OUT PART [PART ...]
events   every temperature market since 1 October: ranges, rules, result (the newest closed ones are asked from Gamma)
books    best bid and offer of every range since 17 December, about every two minutes, only when something changed
prices   the backfill's price series since 1 October, only changes
obs      airport reports (Mesonet archive and the live ones)
fc       forecasts (archive with leads of 0 to 3 days, and the live ones of every hour)"""
import csv, gzip, io, json, re, sys, time, zlib
from pathlib import Path
import zstandard
try: import orjson; loads = orjson.loads
except ImportError: loads = json.loads
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); D = Path("data/side"); HI = D / "hist"; T0 = time.time()
def say(*a): print(f"{time.time() - T0:6.0f}s", *a, flush=True)
def put(name, data): b = zstandard.ZstdCompressor(level=10).compress(data); (OUT / name).write_bytes(b); say(name, f"{len(b)/1e6:.1f} MB")
def lines(p):
    try:
        with gzip.open(p, "rb") as fh:
            for l in fh:
                try: yield loads(l)
                except ValueError: continue
    except (EOFError, OSError, zlib.error) as e: say(p.name, "ends early:", e)  # the file of today is still being written
J = lambda x: json.loads(x) if isinstance(x, str) else (x or [])
wx = lambda s: s.startswith(("highest-temperature-in-", "lowest-temperature-in-"))
def events():
    sys.path.insert(0, "src"); from polysim.side import compact_event, find_events
    E = {}
    for e in lines(HI / "events.jsonl.gz"):
        if wx(e["slug"]): E[e["slug"]] = e
    n = len(E); new = find_events(closed=True, limit_pages=200, since="2026-12-14"); k = 0
    for s, e in new.items():
        if wx(s): E[s] = compact_event(e, with_rules=True); k += 1
    for p in sorted(D.glob("events-*.jsonl.gz")):
        for r in lines(p):
            for e in r["data"].get("new", []):
                if wx(e["slug"]) and e["slug"] not in E: E[e["slug"]] = e
    say(n, "from the backfill,", k, "closed since 14 December,", len(E), "in all")
    put("wx-events.jsonl.zst", b"".join(json.dumps(e, separators=(",", ":")).encode() + b"\n" for e in E.values()))
def index():
    b = zstandard.ZstdDecompressor().decompress((OUT / "wx-events.jsonl.zst").read_bytes(), max_output_size=1 << 31); return {json.loads(l)["slug"]: i for i, l in enumerate(b.splitlines())}
def books():
    ix = index(); f = lambda x: "" if x is None else f"{float(x)*1000:.4g}"
    for p in sorted(D.glob("markets-*.jsonl.gz")):
        o = io.StringIO(); w = csv.writer(o, lineterminator="\n"); last = {}; n = looks = 0; name = f"wx-books-{p.name[8:16]}.csv.zst"
        if (OUT / name).exists() and p != sorted(D.glob("markets-*.jsonl.gz"))[-1]: continue
        for r in lines(p):
            d = r["data"]; i = ix.get(d["slug"])
            if i is None: continue
            looks += 1; t = r["ts"] // 1000; ch = []
            for j, m in enumerate(d.get("markets") or []):
                v = (f(m.get("bestBid")), f(m.get("bestAsk")), int(float(m.get("volumeNum") or m.get("volume") or 0)))
                if last.get((i, j)) != v: last[i, j] = v; ch.append((j, *v))
            for c in ch: w.writerow((t, i, *c)); n += 1
        say(p.name, looks, "looks", n, "changes"); put(name, ("t,ev,mk,bid,ask,vol\n" + o.getvalue()).encode())
def prices():
    ix = index(); P = [p for p in sorted((HI / "prices").glob("*.json.gz")) if p.name[:-8] in ix]
    for q in range(0, len(P), 900):
        o = io.StringIO(); o.write("ev,mk,min,p\n")
        for p in P[q:q + 900]:
            try: d = loads(gzip.decompress(p.read_bytes()))
            except (OSError, ValueError): continue
            i = ix[p.name[:-8]]
            for j, x in enumerate(d.values()):
                last = None
                for t, v in x.get("points") or []:
                    v = round(float(v) * 1000)
                    if v != last: o.write(f"{i},{j},{int(t)//60},{v}\n"); last = v
        put(f"wx-prices-{q // 900}.csv.zst", o.getvalue().encode())
def obs():
    b = io.StringIO()
    for p in sorted(HI.glob("asos-*.csv")):
        for l in p.read_text().splitlines()[1:]:
            c = l.split(",", 3)
            if len(c) >= 4: b.write(f"{p.stem[5:]},{c[1]},{c[2]},{c[3].strip()}\n")
    put("wx-asos.csv.zst", b.getvalue().encode()); seen = set(); o = io.StringIO(); keys = None
    for p in sorted(D.glob("metar-*.jsonl.gz")):
        for r in lines(p):
            for x in r["data"] if isinstance(r["data"], list) else []:
                k = (x.get("icaoId"), x.get("obsTime"), x.get("rawOb"))
                if k in seen: continue
                if keys is None: keys = sorted(x); say("fields of a live report:", keys)
                seen.add(k); o.write(json.dumps([k[0], k[1], x.get("receiptTime"), r["ts"] // 1000, x.get("temp"), x.get("metarType"), k[2]]) + "\n")
    put("wx-metar.jsonl.zst", o.getvalue().encode()); (OUT / "wx-stationinfo.json").write_bytes((HI / "stationinfo.json").read_bytes())
def fc():
    a = {}
    for p in sorted(HI.glob("forecast-*.json.gz")):
        try: a[p.name[9:-8]] = loads(gzip.decompress(p.read_bytes()))
        except (OSError, ValueError): continue
    put("wx-fc-archive.json.zst", json.dumps(a, separators=(",", ":")).encode()); o = io.StringIO(); last = {}
    for p in sorted(D.glob("forecast-*.jsonl.gz")):
        for r in lines(p):
            d = r["data"]; h = d["fc"].get("hourly") or {}; y = d["fc"].get("daily") or {}; s = d["station"]
            v = {k[14:]: x for k, x in h.items() if k != "time"}; m = {k: x for k, x in y.items() if k != "time"}
            for k, x in v.items():  # one line for each model when its forecast changed
                if last.get((s, k)) == (h["time"][0], x): continue
                last[s, k] = (h["time"][0], x); o.write(json.dumps([r["ts"] // 1000, s, k, h["time"][0], d["fc"].get("utc_offset_seconds"), [None if z is None else round(z * 10) for z in x], y.get("time", [None])[0],
                    next((q for n, q in m.items() if n.startswith("temperature_2m_max") and n.endswith(k)), None), next((q for n, q in m.items() if n.startswith("temperature_2m_min") and n.endswith(k)), None)], separators=(",", ":")) + "\n")
        say(p.name)
    put("wx-fc-live.jsonl.zst", o.getvalue().encode())
for part in sys.argv[2:]:
    try: globals()[part]()
    except Exception as e: import traceback; traceback.print_exc(); say(part, "failed:", e)
say("done")

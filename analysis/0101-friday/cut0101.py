"""On the server: every trade of every bot since 30 December, 12:00 UTC, small enough to copy.   cut0101.py OUTDIR   (in ~/polymarket-terminal, read only there)
Finished parts are skipped, so it can be started again."""
import base64, gzip, json, re, subprocess, sys, time, urllib.request
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); HERE = Path(__file__).resolve().parent; D = Path("data"); t0 = time.time(); SINCE = "20261230-12"; T = 1798632000000  # 30 Dec 12:00 UTC
say = lambda *a: print(f"{time.time() - t0:5.0f}s", *a, flush=True)
def part(name):
    def deco(f):
        mark = OUT / f".{name}.done"
        if mark.exists(): say(name, "already there"); return f
        try: f(); mark.write_text("ok"); say(name, "done")
        except Exception as e: say(name, "FAILED", type(e).__name__, str(e)[:300])
        return f
    return deco
def pack(src, dst, start=0):
    n = 0
    with open(src, "rb") as fh, gzip.open(OUT / dst, "wb", 6) as out:
        for l in fh:
            if start and (not (m := re.search(rb'"ts":\s?(\d{13})', l[:400])) or int(m[1]) < start): continue
            out.write(l); n += 1
    say("  ", dst, n, "rows", round((OUT / dst).stat().st_size / 1e6, 2), "MB")
@part("page")
def _():
    env = dict(x.replace("export ", "").strip().split("=", 1) for x in open("/root/.polysim-dash.env") if "=" in x and not x.startswith("#")); login = ":".join(env[k].strip("'\"") for k in ("POLYSIM_DASH_USER", "POLYSIM_DASH_PASS"))
    d = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8787/data", headers={"Authorization": "Basic " + base64.b64encode(login.encode()).decode()}), timeout=120)); say("   keys of the answer", list(d)[:40])
    json.dump({"running": d["running"], "refills": d.get("refills"), "broke": d.get("broke"), "runs": d.get("runs"), "bots": [{k: v for k, v in b.items() if not isinstance(v, (list, dict)) and k != "desc"} for b in d["bots"]]}, gzip.open(OUT / "page.json.gz", "wt"))
@part("rows")
def _():
    for r in sorted(p for p in (D / "paper").iterdir() if p.name >= SINCE and (p / "dashboard-rows.jsonl").exists()): pack(r / "dashboard-rows.jsonl", f"rows-{r.name}.jsonl.gz")
    for s in ("slow", "far", "rewards", "tweets", "kalshi", "temps", "twins", "experts"):
        if (D / f"paper-{s}/dashboard-rows.jsonl").exists(): pack(D / f"paper-{s}/dashboard-rows.jsonl", f"rows-{s}.jsonl.gz")
        else: say("   no dashboard-rows for", s)
@part("tele")
def _():
    for s in ("slow", "far"): pack(D / f"paper-{s}/telemetry.jsonl", f"tele-{s}.jsonl.gz", T)
    for s in ("tweets", "kalshi", "temps", "twins", "experts"): pack(D / f"paper-{s}/telemetry.jsonl", f"tele-{s}.jsonl.gz", T)
@part("health")
def _():
    with gzip.open(OUT / "health.jsonl.gz", "wb", 6) as out:
        for r in sorted(p for p in (D / "paper").iterdir() if p.name >= SINCE and (p / "health.jsonl").exists()):
            for l in open(r / "health.jsonl", "rb"): out.write(b'{"run":"%s",' % r.name.encode() + l.lstrip()[1:])
@part("minutes")
def _():
    a, b = 1798588800000, int(time.time() * 1000) // 60000 * 60000
    for coin in ("BTC", "ETH", "SOL", "XRP"):
        t, rows = a, []
        while t < b:
            k = None
            for host in ("api.binance.com", "data-api.binance.vision"):
                try: k = json.load(urllib.request.urlopen(f"https://{host}/api/v3/klines?symbol={coin}USDT&interval=1m&startTime={t}&limit=1000", timeout=20)); break
                except OSError as e: say("  ", host, e)
            if not k: break
            rows += [[x[0] // 1000, *map(float, x[1:6])] for x in k]; t = k[-1][0] + 60000; time.sleep(.15)
        with gzip.open(OUT / f"min-{coin}.csv.gz", "wt") as out: out.writelines(",".join(f"{v:g}" if i else str(v) for i, v in enumerate(x)) + "\n" for x in rows)
        say("  ", coin, len(rows), "minutes")
@part("fast")
def _(): subprocess.run([sys.executable, str(HERE / "batch2.py"), "telemetry", "--out", str(OUT), "--since", SINCE, "--feat-bots", "h2:"], check=True)
say("ALL DONE", round(sum(f.stat().st_size for f in OUT.iterdir() if f.is_file()) / 1e6, 1), "MB in", len(list(OUT.iterdir())), "files")

"""On the server, read only: what the bots did since a moment, small enough to copy.
   cutnow.py OUTDIR FROM_MS OLD_RUN NEW_RUN      (in ~/polymarket-terminal; page.py and batch2.py of analysis/1230-review lie next to it)
FROM_MS: rows of runs since OLD_RUN from this moment on; NEW_RUN: the run whose telemetry (orders, h2's looks) is cut as well. Finished parts are skipped."""
import gzip, json, re, subprocess, sys, time, urllib.request
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); FROM, OLD, NEW = int(sys.argv[2]), sys.argv[3], sys.argv[4]
HERE, D, t0 = Path(__file__).resolve().parent, Path("data"), time.time(); say = lambda *a: print(f"{time.time() - t0:5.0f}s", *a, flush=True)
def part(name):
    def deco(f):
        mark = OUT / f".{name}.done"
        if mark.exists(): say(name, "already there"); return f
        try: f(); mark.write_text("ok"); say(name, "done")
        except Exception as e: say(name, "FAILED", type(e).__name__, str(e)[:300])
        return f
    return deco
def pack(src, dst):
    n = 0
    with open(src, "rb") as fh, gzip.open(OUT / dst, "wb", 6) as out:
        for l in fh:
            m = re.search(rb'"ts":\s?(\d{13})', l[:600])
            if b'"type":"bot_run"' not in l[:40] and (not m or int(m[1]) < FROM): continue
            out.write(l); n += 1
    say("  ", dst, n, "rows", round((OUT / dst).stat().st_size / 1e6, 2), "MB")
@part("page")
def _(): subprocess.run([sys.executable, str(HERE / "page.py"), str(OUT / "page.json.gz")], check=True)
@part("rows")
def _():
    for r in sorted(p for p in (D / "paper").iterdir() if p.name >= OLD and (p / "dashboard-rows.jsonl").exists()): pack(r / "dashboard-rows.jsonl", f"rows-{r.name}.jsonl.gz")
    for s in ("slow", "far", "rewards", "kalshi", "twins", "tweets", "temps", "experts"):
        if (D / f"paper-{s}/dashboard-rows.jsonl").exists(): pack(D / f"paper-{s}/dashboard-rows.jsonl", f"rows-{s}.jsonl.gz")
@part("minutes")
def _():
    t, b, rows = FROM - 86400000, int(time.time() * 1000) // 60000 * 60000, []
    while t < b:
        k = None
        for host in ("api.binance.com", "data-api.binance.vision"):
            try: k = json.load(urllib.request.urlopen(f"https://{host}/api/v3/klines?symbol=BTCUSDT&interval=1m&startTime={t}&limit=1000", timeout=20)); break
            except OSError as e: say("  ", host, e)
        if not k: break
        rows += [[x[0] // 1000, *map(float, x[1:6])] for x in k]; t = k[-1][0] + 60000; time.sleep(.15)
    with gzip.open(OUT / "min-BTC.csv.gz", "wt") as out: out.writelines(",".join(f"{v:g}" if i else str(v) for i, v in enumerate(x)) + "\n" for x in rows)
    say("   BTC", len(rows), "minutes")
@part("health")
def _(): pack(D / "paper" / NEW / "health.jsonl", "health.jsonl.gz")
@part("fast")
def _(): subprocess.run([sys.executable, str(HERE / "batch2.py"), "telemetry", "--out", str(OUT), "--since", NEW, "--feat-bots", "h2:"], check=True)
say("ALL DONE", round(sum(f.stat().st_size for f in OUT.iterdir() if f.is_file()) / 1e6, 1), "MB in", len(list(OUT.iterdir())), "files")

"""On the server: everything needed to go through every trade of every bot, small enough to copy.

  nice -n 19 ionice -c3 ~/polysim-venv/bin/python cutall.py OUTDIR        (in the repo, about 5 minutes of one core)
Reads only, writes only to OUTDIR. Parts that are done are skipped, so it can be started again. Addresses and the names
of the tunnel are blanked in what is taken from logs."""
import collections, gzip, json, os, re, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); HERE = Path(__file__).resolve().parent; D = Path("data"); t0 = time.time()
SINCE = "20261217-161250"; NEW = "20261221-202234"  # the first run of the dashboard; the first one after the audit's cut
say = lambda *a: print(f"{time.time() - t0:5.0f}s", *a, flush=True)
ms = lambda s: int(time.mktime(time.strptime(s, "%Y-%m-%d %H:%M")) * 1000)  # the server runs on UTC
def part(name):
    """run a part once; an error in one doesn't stop the others"""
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
            if start:
                m = re.search(rb'"ts":(\d{13})', l[:400])
                if not m or int(m[1]) < start: continue
            out.write(l); n += 1
    say("  ", dst, n, "rows", round((OUT / dst).stat().st_size / 1e6, 2), "MB")
@part("rows")
def _():
    for r in sorted(p for p in (D / "paper").iterdir() if p.name >= SINCE and (p / "dashboard-rows.jsonl").exists()): pack(r / "dashboard-rows.jsonl", f"rows-{r.name}.jsonl.gz")
    for s in ("slow", "far", "rewards", "tweets"): pack(D / f"paper-{s}/dashboard-rows.jsonl", f"rows-{s}.jsonl.gz")
    if (D / "paper/marks-before.json").exists(): shutil.copy(D / "paper/marks-before.json", OUT)
@part("health")
def _():
    with gzip.open(OUT / "health.jsonl.gz", "wb", 6) as out:
        for r in sorted(p for p in (D / "paper").iterdir() if p.name >= SINCE and (p / "health.jsonl").exists()):
            for l in open(r / "health.jsonl", "rb"): out.write(b'{"run":"%s",' % r.name.encode() + l.lstrip()[1:])
@part("own-record")
def _():
    pack(D / "paper-slow/telemetry.jsonl", "tele-slow.jsonl.gz", ms("2026-12-25 18:20")); pack(D / "paper-far/telemetry.jsonl", "tele-far.jsonl.gz", ms("2026-12-24 08:40"))
    pack(D / "paper-rewards/telemetry.jsonl", "tele-rewards.jsonl.gz", ms("2026-12-25 18:20")); pack(D / "paper-tweets/telemetry.jsonl", "tele-tweets.jsonl.gz")
    if (D / "paper-rewards/middles.jsonl").exists(): pack(D / "paper-rewards/middles.jsonl", "middles-rewards.jsonl.gz", ms("2026-12-25 18:20"))
@part("books")
def _():
    for d in ("20261225", "20261226"): shutil.copy(D / f"paper-slow/books-{d}.jsonl.gz", OUT / f"books-slow-{d}.jsonl.gz")
    for d in ("20261224", "20261225", "20261226"):
        f = D / f"paper-far/books-{d}.jsonl.gz"
        if f.exists(): shutil.copy(f, OUT / f"books-far-{d}.jsonl.gz")
@part("fast")
def _():
    subprocess.run([sys.executable, str(HERE / "batch2.py"), "telemetry", "--out", str(OUT), "--since", NEW, "--feat-bots", "a1:5m,c3r:15m,h1:"], check=True)
HIDE = [(re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "<ip>"), (re.compile(r"\b[0-9a-f]{1,4}(?::[0-9a-f]{0,4}){3,7}\b"), "<ip6>"), (re.compile(r"[\w.-]+\.trycloudflare\.com\S*"), "<tunnel>"), (re.compile(r"[\w.+-]+@[\w-]+\.\w+"), "<mail>"),
        (re.compile(r"(?i)(key|token|pass\w*|secret|authorization)([\"']?\s*[=:]\s*[\"']?)[^\s\"',;]+"), r"\1\2<hidden>"), (re.compile(r"/[A-Za-z0-9_-]{20,}/"), "/<path>/")]
BAD = re.compile(r"WARN|ERR|CRIT|Traceback|exception|ended|disconnect|reconnect|closed|timed? ?out|refused|reset|\b(?:429|403|50[0-4]|52\d|530)\b", re.I)
def clean(s):
    for a, b in HIDE: s = a.sub(b, s)
    return s
@part("logs")
def _():
    first = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 9 * 86400)); sums = collections.Counter(); shape = lambda s: re.sub(r"\d+", "#", re.sub(r"[\w-]*updown[\w-]*|0x[0-9a-f]+", "<m>", s))[:150]
    with gzip.open(OUT / "logs.jsonl.gz", "wt") as out:
        for n in ("paper", "slow", "far", "rewards", "tweets", "prices", "recorder", "side", "wallets"):
            f = D / f"{n}.log"; k = 0
            if not f.exists(): say("  no log", n); continue
            for l in open(f, errors="replace"):
                if l[:10] < first or not l[:4].isdigit(): continue
                bad = bool(BAD.search(l)) and "lag | cause" not in l; sums[n, l[:13], "lines"] += 1
                if not bad: continue
                l = clean(l.rstrip()); sums[n, l[:13], shape(l[24:])] += 1; k += 1
                if sums[n, l[:13], shape(l[24:])] <= 12: out.write(json.dumps([n, l[:600]]) + "\n")
            say("  ", n, "log,", k, "lines kept or counted")
        for u in ("polysim-dashboard", "polysim-dash-tunnel"):
            p = subprocess.run(["journalctl", "-u", u, "--since", "2026-12-17", "-o", "short-iso", "--no-pager"], capture_output=True, text=True, errors="replace").stdout.splitlines()
            for l in p: out.write(json.dumps([u, clean(l)[:600]]) + "\n")
            say("  ", u, len(p), "journal lines")
        for a in (["journalctl", "-k", "-p", "warning", "--since", "2026-12-17", "-o", "short-iso", "--no-pager"], ["journalctl", "_PID=1", "--since", "2026-12-17", "-o", "short-iso", "--no-pager"]):
            p = [x for x in subprocess.run(a, capture_output=True, text=True, errors="replace").stdout.splitlines() if "UFW" not in x and (a[1] == "-k" or "polysim" in x)]
            for l in p[-6000:]: out.write(json.dumps([" ".join(a[1:3]), clean(l)[:400]]) + "\n")
            say("  ", a[1], len(p), "lines")
    json.dump([[*k, v] for k, v in sums.items()], gzip.open(OUT / "logs-count.json.gz", "wt"))
@part("server")
def _():
    run = lambda c: clean(subprocess.run(c, shell=True, capture_output=True, text=True).stdout)
    info = {c: run(c) for c in ("uptime", "free -m", "df -h /", "cat /proc/pressure/cpu /proc/pressure/io /proc/pressure/memory", "systemctl list-units 'polysim*' --no-pager --no-legend", "ps -eo ni,pcpu,pmem,rss,etime,args --sort=-pcpu | head -25",
            "systemctl show 'polysim*' -p Id -p NRestarts -p ActiveEnterTimestamp -p MemoryCurrent -p CPUUsageNSec -p Result --no-pager", "ls -la data data/paper | head -80", "nstat -az TcpRetransSegs TcpOutSegs TcpExtTCPTimeouts UdpRcvbufErrors", "chronyc tracking || timedatectl")}
    for host, path in (("gamma-api.polymarket.com", "/markets?limit=1"), ("clob.polymarket.com", "/time"), ("data-api.polymarket.com", "/trades?limit=1"), ("api.binance.com", "/api/v3/time"), ("data-api.binance.vision", "/api/v3/time")):
        rows = []
        for _ in range(12):
            p = subprocess.run(["curl", "-s", "-o", "/dev/null", "-D", "-", "-m", "15", "-w", "\nTIMES %{http_code} %{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total}", f"https://{host}{path}"], capture_output=True, text=True).stdout
            h = dict(re.findall(r"(?im)^(cf-ray|cf-cache-status|server|age|retry-after|ratelimit[\w-]*):\s*(.+?)\s*$", p)); rows.append([p.rsplit("TIMES", 1)[-1].split(), {a.lower(): (b.split("-")[-1] if a.lower() == "cf-ray" else b) for a, b in h.items()}]); time.sleep(.7)
        info["curl " + host] = rows
    json.dump(info, open(OUT / "server.json", "w"), indent=1)
@part("minutes")
def _():
    a, b = ms("2026-12-01 00:00"), int(time.time() * 1000) // 60000 * 60000
    for coin in ("BTC", "ETH", "SOL", "XRP"):
        t, rows = a, []
        while t < b:
            for host in ("api.binance.com", "data-api.binance.vision"):
                try: k = json.load(urllib.request.urlopen(f"https://{host}/api/v3/klines?symbol={coin}USDT&interval=1m&startTime={t}&limit=1000", timeout=20)); break
                except OSError as e: say("  ", host, e); k = None
            if not k: break
            rows += [[x[0] // 1000, *map(float, x[1:6])] for x in k]; t = k[-1][0] + 60000; time.sleep(.15)
        with gzip.open(OUT / f"min-{coin}.csv.gz", "wt") as out: out.writelines(",".join(f"{v:g}" if i else str(v) for i, v in enumerate(x)) + "\n" for x in rows)
        say("  ", coin, len(rows), "minutes")
@part("page")
def _():
    f = HERE / "check_numbers.py"
    p = subprocess.run([sys.executable, str(f), ".", "60"], capture_output=True, text=True); (OUT / "page-against-record.txt").write_text(clean(p.stdout[-6000:] + p.stderr[-1500:]))
say("ALL DONE", round(sum(f.stat().st_size for f in OUT.iterdir() if f.is_file()) / 1e6, 1), "MB in", len(list(OUT.iterdir())), "files")

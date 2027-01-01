"""On the server, read only: when did Polymarket stand still, and what did our bots do meanwhile?
   stops.py OUTDIR FROM_UTC (2026-12-31T23:15)      in ~/polymarket-terminal, with the venv's python
1. data/recorder.log, one line a minute: minutes with (nearly) no trades or changes, late minutes, warnings, lost connections.
2. Warnings and errors of every service's log, counted. 3. The lag catcher's rows.
4. For the longest stop: trades, changes and books per second from the recording, the raw frames from 10 minutes before to 10 after (a pack), and every record the bots wrote
   from 30 minutes before to 60 after. Finished parts are skipped, so it can be started again."""
import calendar, glob, gzip, json, re, statistics, sys, time
from collections import Counter, defaultdict
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); FROM = calendar.timegm(time.strptime(sys.argv[2], "%Y-%m-%dT%H:%M")); D = Path("data"); t0 = time.time()
utc = lambda t: time.strftime("%d %H:%M:%S", time.gmtime(t)); say = lambda *a: print(*a, flush=True)
def stamp(l):
    try: return time.mktime(time.strptime(l[:19], "%Y-%m-%d %H:%M:%S"))
    except ValueError: return None
say("== 1. minutes of the recorder (UTC)")
rows, warn = [], []
for l in open(D / "recorder.log", errors="replace"):
    t = stamp(l)
    if t is None or t < FROM: continue
    m = re.search(r"last (\d+)s: (\d+) frames, (\d+) books, (\d+) level changes, (\d+) trades, (\d+) resyncs \| feed lag .*? median (-?\d+|n/a)", l)
    if m: rows.append((t, *map(int, m.groups()[:-1]), None if m[7] == "n/a" else int(m[7])))
    elif " WARNING " in l or " ERROR " in l or "connected" in l: warn.append((t, l[24:].strip()))
with open(OUT / "minutes.csv", "w") as f: f.writelines(",".join("" if v is None else f"{v:.0f}" for v in r) + "\n" for r in rows)
say(len(rows), "minutes; usual minute:", [statistics.median(r[i] for r in rows) for i in (2, 3, 4, 5)], "frames, books, changes, trades; lag", statistics.median(r[7] for r in rows if r[7] is not None))
odd = []
for i, r in enumerate(rows):
    ref = [x[5] for x in rows[max(0, i - 30):i]] or [r[5]]; chg = [x[4] for x in rows[max(0, i - 30):i]] or [r[4]]
    if r[5] < .1 * statistics.median(ref) or r[4] < .1 * statistics.median(chg) or (r[7] is not None and r[7] > 1000): odd.append(r)
for r in odd[:80]: say("  ", utc(r[0]), "frames", r[2], "books", r[3], "changes", r[4], "trades", r[5], "resyncs", r[6], "lag", r[7])
say(len(odd), "odd minutes; recorder's own warnings:")
for t, l in warn[:60]: say("  ", utc(t), l[:200])
say("== 2. other logs")
for p in sorted(D.glob("*.log")):
    if p.name == "recorder.log": continue
    C, first, last, keep = Counter(), {}, {}, t0
    with open(p, "rb") as fh:
        fh.seek(max(0, p.stat().st_size - 30_000_000)); t = None
        for b in fh:
            l = b.decode(errors="replace"); s = stamp(l); t = s if s is not None else t
            if t is None or t < FROM: continue
            if " WARNING " in l or " ERROR " in l or re.match(r"\w*(Error|Exception)\b", l):
                k = re.sub(r"0x[0-9a-f]+|\d+", "#", l[24:] if s is not None else l)[:130].strip(); C[k] += 1; first.setdefault(k, t); last[k] = t
    for k, n in C.most_common(12): say(f"  {p.name:16} {n:5}x {utc(first[k])} .. {utc(last[k])} | {k}")
say("== 3. lag catcher")
run = sorted(p for p in (D / "paper").iterdir() if (p / "health.jsonl").exists())[-1]; H = []
with gzip.open(OUT / "health.jsonl.gz", "wb") as out:
    for l in open(run / "health.jsonl", "rb"):
        try: r = json.loads(l)
        except ValueError: continue
        if r.get("ts", r.get("start", 0)) / 1000 >= FROM: out.write(l); H.append(r)
for r in H:
    if r.get("type") == "spike": say("  ", json.dumps(r)[:330])
say("   rows without a frame:", [utc(r["ts"] / 1000) for r in H if r.get("frames") == 0][:40])
if not odd: say("no stop found"); sys.exit()
groups = []
for r in odd:
    if groups and r[0] - groups[-1][-1] <= 300: groups[-1].append(r[0])
    else: groups.append([r[0]])
say("== groups of odd minutes:", [(utc(g[0] - 60), utc(g[-1]), len(g)) for g in groups])
g = max(groups, key=len); A, B = g[0] - 60, g[-1]; say("   taken:", utc(A), "to", utc(B)); (OUT / "stop.json").write_text(json.dumps({"from": A, "to": B, "groups": groups}))
if not (OUT / ".raw.done").exists():
    from polysim.feed import frame_data, is_frame, read_records
    from polysim.pack import write_pack
    say("== 4. the recording"); S, ctl = defaultdict(Counter), []; a, b = A - 600, B + 600
    def cut():
        for h in range(int(a // 3600), int(b // 3600) + 1):
            name = time.strftime("%Y%m%d-%H", time.gmtime(h * 3600)); f = [p for e in (".pack.zst", ".jsonl.gz") for p in glob.glob(f"data/raw/market-{name}{e}")][:1]
            if not f: say("   missing", name); continue
            for rec in read_records([Path(f[0])]):
                t = rec["recv_ns"] / 1e9 if "recv_ns" in rec else None
                if t is not None and t > b: break
                if t is not None and t < a and not rec.get("ctl") == "market": continue
                if "ctl" in rec: ctl.append((t, {k: v for k, v in rec.items() if k != "market"}))
                if is_frame(rec):
                    d = frame_data(rec)
                    for m in d if isinstance(d, list) else [d]:
                        if isinstance(m, dict):
                            c = S[int(t)]; e = m.get("event_type", "?"); c[e] += 1; ts = m.get("timestamp")
                            if ts and e in ("price_change", "last_trade_price"): c["late"] = max(c["late"], int(t * 1000 - int(ts)))
                            if e not in ("book", "price_change", "last_trade_price", "tick_size_change", "best_bid_ask"): ctl.append((t, {"odd message": str(m)[:400]}))
                        else: S[int(t)]["text"] += 1
                yield rec
    n = write_pack(cut(), OUT / "market-cut.pack.zst"); say("  ", n, "frames,", round((OUT / "market-cut.pack.zst").stat().st_size / 1e6, 1), "MB")
    keys = sorted({k for c in S.values() for k in c}); 
    with open(OUT / "seconds.csv", "w") as f:
        f.write("t," + ",".join(keys) + "\n"); f.writelines(f"{t}," + ",".join(str(S[t][k]) for k in keys) + "\n" for t in range(int(a), int(b) + 1))
    with open(OUT / "ctl.jsonl", "w") as f: f.writelines(json.dumps(x) + "\n" for x in ctl)
    say("   silent seconds in a row (no trade, change or book):"); q = None
    for t in range(int(a), int(b) + 2):
        if t <= b and not sum(v for k, v in S[t].items() if k not in ("late", "text")): q = q or t
        elif q:
            if t - q >= 5: say("     ", utc(q), "to", utc(t), t - q, "s")
            q = None
    (OUT / ".raw.done").write_text("ok")
say("== 5. the bots' records"); a, b = (A - 1800) * 1000, (B + 3600) * 1000
for p in [run / "telemetry.jsonl", *sorted(D.glob("paper-*/telemetry.jsonl"))]:
    name = "fast" if p.parent == run else p.parent.name.replace("paper-", ""); n = 0; C = Counter()
    with open(p, "rb") as fh, gzip.open(OUT / f"tele-{name}.jsonl.gz", "wb", 6) as out:
        size = p.stat().st_size; lo, hi = 0, size  # the rows are in time order: look for the start by halving
        while hi - lo > 2_000_000:
            mid = (lo + hi) // 2; fh.seek(mid); fh.readline(); ts = None
            for _ in range(200):
                l = fh.readline(); m = re.search(rb'"ts":\s?(\d{13})', l[:3000])
                if m: ts = int(m[1]); break
                if not l: break
            if ts is None or ts >= a: hi = mid
            else: lo = mid
        fh.seek(lo); lo and fh.readline()
        for l in fh:
            m = re.search(rb'"ts":\s?(\d{13})', l[:3000])
            if not m or int(m[1]) < a: continue
            if int(m[1]) > b: break
            ty = re.search(rb'"type":\s?"(\w+)"', l[:200]); C[ty[1].decode() if ty else "?"] += 1
            out.write(l); n += 1
    say("  ", name, n, "rows", round((OUT / f"tele-{name}.jsonl.gz").stat().st_size / 1e6, 2), "MB", dict(C.most_common(9)))
for p in (D / "paper-slow", D / "paper-far"):
    for f in {time.strftime("books-%Y%m%d.jsonl.gz", time.gmtime(x)) for x in (A, B)}:
        if (p / f).exists():
            with gzip.open(p / f, "rb") as fh, gzip.open(OUT / f"{p.name}-{f}", "wb", 6) as out:
                try:
                    for l in fh:
                        m = re.match(rb'\[(\d{10})', l)
                        if m and A - 900 <= int(m[1]) <= B + 1800: out.write(l)
                except EOFError: pass
say("DONE", round(time.time() - t0), "s,", round(sum(f.stat().st_size for f in OUT.iterdir()) / 1e6, 1), "MB")

"""On the server, read only: how long does nobody trade in any Bitcoin window while Polymarket runs normally?   tradegaps.py OUT.json [HOW MANY HOURS]
Reads packed hours quickly: each line starts with the nanoseconds since the one before, trades are kept whole. The quietest hours by data/recorder.log first, then a mix."""
import io, json, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import zstandard
N = int(sys.argv[2]) if len(sys.argv) > 2 else 24; t0 = time.time(); per = defaultdict(list)
for l in open("data/recorder.log", errors="replace"):
    m = re.search(r"level changes, (\d+) trades", l)
    if m:
        try: per[time.strftime("%Y%m%d-%H", time.gmtime(time.mktime(time.strptime(l[:19], "%Y-%m-%d %H:%M:%S"))))].append(int(m[1]))
        except ValueError: pass
have = {p.name[7:18]: p for p in Path("data/raw").glob("market-*.pack.zst")}; hours = sorted((sum(v) / len(v), h) for h, v in per.items() if h in have and len(v) >= 58 and min(v) > 0 and h >= "20261219")
pick = [h for _, h in hours[:N * 2 // 3]]; pick += [h for _, h in hours[N * 2 // 3::max(1, len(hours) // max(1, N // 3))]][:N - len(pick)]
gaps, calm, out = Counter(), Counter(), {}
for h in pick:
    d = zstandard.ZstdDecompressor(max_window_size=1 << 27); ns = last = msg = 0; k = 0
    with open(have[h], "rb") as fh:
        for l in io.BufferedReader(d.stream_reader(fh, read_across_frames=True), 1 << 20):
            if l[:1] != b"[": continue
            ns += int(l[1:l.index(b",", 1)]); k += 1
            if msg and ns - msg > 2e9: calm[round((ns - msg) / 1e9)] += 1
            msg = ns
            if b'"event_type":"last_trade_price"' in l:
                if last: gaps[int((ns - last) / 1e9)] += 1
                last = ns
    out[h] = k; print(h, k, "messages", round(time.time() - t0), "s", flush=True)
s = sum(k * 1.0 for k in [3600] * len(pick)); print("hours", len(pick), "| seconds without a trade -> how often:", {g: gaps[g] for g in sorted(gaps) if g >= 3})
for lim in (3, 4, 5, 6, 8, 10, 12, 15, 20): print(f"   a bot that waits once nobody has traded for {lim:2} s waits {100 * sum((g + .5 - lim) * n for g, n in gaps.items() if g >= lim) / s:.3f}% of the time, {sum(n for g, n in gaps.items() if g >= lim) / len(pick):.2f} times an hour")
print("   silent for over 2 s (no message at all):", dict(sorted(calm.items()))); Path(sys.argv[1]).write_text(json.dumps({"gaps": gaps, "calm": calm, "hours": out}))

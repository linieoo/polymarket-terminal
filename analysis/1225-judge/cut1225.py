"""On the server: the record since 23 December for the judgement of 25 December, small enough to copy.   nice -n 19 python cut1225.py OUTDIR
The 15-second books of rewardtape15 are thinned to one a minute and market; everything else is copied whole from the given time on."""
import calendar, gzip, os, re, shutil, sys, time, zlib
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); HOME = Path(os.environ.get("P", "/root/polymarket-terminal/data")); TAPE = Path(os.environ.get("TAPE", "/root/rewardtape15"))
at = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M")); t0 = time.time()
def since(src, dst, start, key=b'"ts":'):  # rows of a telemetry file from a time on
    n = 0
    with (gzip.open if str(src).endswith("gz") else open)(src, "rb") as fh, gzip.open(OUT / dst, "wb", 6) as out:
        for l in fh:
            i = l.find(key)
            if i >= 0 and float(l[i + len(key): i + len(key) + 13].split(b",")[0].split(b"}")[0]) >= start * 1000: out.write(l); n += 1
    print(dst, n, "rows", round((OUT / dst).stat().st_size / 1e6, 1), "MB", round(time.time() - t0), "s", flush=True)
def lines(f):  # a file whose end or some blocks are broken (a restart while it was written): skip to the next gzip part
    raw = f.read_bytes(); pos, rest = 0, b""
    while pos < len(raw):
        d = zlib.decompressobj(31)
        try:
            i = pos
            while i < len(raw) and not d.eof:
                x = rest + d.decompress(raw[i:i + 65536]); i += 65536; *full, rest = x.split(b"\n")
                yield from full
            pos = len(raw) - len(d.unused_data) if d.eof else len(raw)
        except zlib.error:
            rest = b""; pos = raw.find(b"\x1f\x8b\x08", pos + 1)
            if pos < 0: return
def thin(start):  # one book a minute and market
    held, rounds, keep, n, m = {}, 0., re.compile(rb'^\{"t":([0-9.]+),"(c|n)":"?([0-9a-fx]+)'), 0, 0
    for f in sorted(TAPE.glob("books-*.jsonl.gz")):
        with gzip.open(OUT / "tape" / f.name, "wb", 6) as out:
            for l in lines(f):
                x = keep.match(l)
                if not x or l[-1:] != b"}": continue
                t = float(x[1]); n += 1
                if x[2] == b"c": held[x[3]] = l
                elif t >= start and t >= rounds + 57:  # a round: write what has changed since the last one
                    rounds = t; m += len(held); out.writelines(r + b"\n" for r in held.values()); held = {}; out.write(l + b"\n")
        print(f.name, n, "books read,", m, "kept", round((OUT / "tape" / f.name).stat().st_size / 1e6, 1), "MB", round(time.time() - t0), "s", flush=True)
if __name__ == "__main__":
    since(HOME / "paper-rewards/telemetry.jsonl", "rewards-telemetry.jsonl.gz", 0); since(HOME / "paper-rewards/middles.jsonl", "rewards-middles.jsonl.gz", 0)
    if (HOME / "paper-slow").exists():
        since(HOME / "paper-slow/telemetry.jsonl", "slow-telemetry.jsonl.gz", at("2026-12-24 08:45"))
        for d in ("20261224", "20261225"):
            f = HOME / f"paper-slow/books-{d}.jsonl.gz"
            if f.exists(): shutil.copy(f, OUT / f"slow-books-{d}.jsonl.gz")
    (OUT / "tape").mkdir(exist_ok=True); start = at(os.environ.get("START", "2026-12-23 11:30"))
    for f in [*TAPE.glob("terms*.gz"), *TAPE.glob("trades-*.gz")]: shutil.copy(f, OUT / "tape" / f.name)
    thin(start); print("total", round(sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 1e6, 1), "MB;", round(time.time() - t0), "s; ALL DONE", flush=True)

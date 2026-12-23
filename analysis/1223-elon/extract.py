"""The Elon Musk post-count part of what polysim-side has collected, small enough to study elsewhere.

  python extract.py ~/polymarket-terminal/data/side OUT      (reads only; low priority please)
OUT: events.jsonl.gz, prices/ (past markets), trackings.json.gz, posts.jsonl.gz (without the texts), books.jsonl.gz (live
markets, a line whenever a best price changed), counter.jsonl.gz (the official counter, a line whenever it changed)."""
import gzip
import json
import shutil
import sys
import zlib
from pathlib import Path

side, out = Path(sys.argv[1]).expanduser(), Path(sys.argv[2]).expanduser()
(out / "prices").mkdir(parents=True, exist_ok=True)


def lines(path):
    try:
        with gzip.open(path, "rb") as fh:
            yield from fh
    except (EOFError, OSError, zlib.error):  # the file that is still being written
        pass


def bare(p):
    """A post without its text: how long it is and how it begins."""
    text = next((p[k] for k in ("content", "text", "fullText") if isinstance(p.get(k), str)), "")
    return {k: v for k, v in p.items() if k not in ("content", "text", "fullText")} | {
        "len": len(text), "rt": text.startswith("RT @"), "at": text.startswith("@"), "link": "https://t.co" in text}


hist, n = side / "hist", {}
with gzip.open(out / "events.jsonl.gz", "wt") as fh:
    for line in lines(hist / "events.jsonl.gz"):
        if b"elon-musk-of-tweets" in line and json.loads(line).get("kind") == "elon":
            fh.write(line.decode())
            n["past events"] = n.get("past events", 0) + 1
for p in (hist / "prices").glob("elon-musk-of-tweets*.json.gz"):
    shutil.copy(p, out / "prices" / p.name)
    n["price files"] = n.get("price files", 0) + 1
if (hist / "xtracker-trackings.json").exists():
    ts = [t for t in json.loads((hist / "xtracker-trackings.json").read_text()) if "elon" in json.dumps(t).lower()]
    n["trackings"] = len(ts)
    with gzip.open(out / "trackings.json.gz", "wt") as fh:
        json.dump(ts, fh)
with gzip.open(out / "posts.jsonl.gz", "wt") as fh:
    p = hist / "xtracker-posts-elonmusk.json.gz"
    if p.exists():
        r = json.loads(gzip.open(p).read())
        ps = r.get("data", r) if isinstance(r, dict) else r
        ps = ps.get("posts", ps) if isinstance(ps, dict) else ps
        fh.write(json.dumps({"ts": None, "posts": [bare(x) for x in ps]}) + "\n")
        n["past posts"] = len(ps)
        print("a post:", json.dumps(bare(ps[0]))[:600])
    for f in sorted(side.glob("posts-*.jsonl.gz")):
        for line in lines(f):
            r = json.loads(line)
            ps = r["data"]["posts"]
            fh.write(json.dumps({"ts": r["ts"], "posts": [bare(x) for x in ps]}) + "\n")
            n["live posts"] = n.get("live posts", 0) + len(ps)
last = {}
with gzip.open(out / "counter.jsonl.gz", "wt") as fh:
    for f in sorted(side.glob("xtracker-*.jsonl.gz")):
        for line in lines(f):
            if b"lon" not in line:
                continue
            r = json.loads(line)
            for s in r["data"].get("stats") or []:
                if not isinstance(s, dict) or "elon" not in json.dumps({k: v for k, v in s.items() if k != "stats"}).lower():
                    continue
                st = s.get("stats") if isinstance(s.get("stats"), dict) else s
                small = {k: v for k, v in st.items() if not isinstance(v, (list, dict))}
                key = s.get("id")
                if key not in last:
                    print("a tracking:", json.dumps(s)[:700])
                    fh.write(json.dumps({"ts": r["ts"], "new": s}) + "\n")
                if last.get(key) != small.get("total", small):
                    last[key] = small.get("total", small)
                    fh.write(json.dumps({"ts": r["ts"], "id": key, "s": small}) + "\n")
                    n["counter lines"] = n.get("counter lines", 0) + 1
last = {}
with gzip.open(out / "books.jsonl.gz", "wt") as fh:
    for f in sorted(side.glob("events-*.jsonl.gz")):
        for line in lines(f):
            if b"elon-musk-of-tweets" in line:
                r = json.loads(line)
                for ev in r["data"].get("new") or []:
                    if "elon-musk-of-tweets" in ev["slug"]:
                        fh.write(json.dumps({"ts": r["ts"], "event": ev}) + "\n")
    for f in sorted(side.glob("markets-*.jsonl.gz")):
        for line in lines(f):
            if b"elon-musk-of-tweets" not in line:
                continue
            r = json.loads(line)
            ev = r["data"]
            now = {m.get("groupItemTitle") or m["slug"]: [m.get("bestBid"), m.get("bestAsk"), m.get("lastTradePrice"), m.get("closed"), m.get("outcomePrices")]
                   for m in ev["markets"]}
            old = last.get(ev["slug"], {})
            diff = {k: v for k, v in now.items() if old.get(k) != v}
            if diff:
                last[ev["slug"]] = now
                liq = {m.get("groupItemTitle") or m["slug"]: [round(m.get("liquidityNum") or 0), round(m.get("volumeNum") or 0)] for m in ev["markets"]} if not old or r["ts"] % 3_600_000 < 60_000 else None
                fh.write(json.dumps({"ts": r["ts"], "slug": ev["slug"], "b": diff} | ({"liq": liq} if liq else {})) + "\n")
                n["book lines"] = n.get("book lines", 0) + 1
print(n, {p.name: p.stat().st_size for p in out.glob("*.gz")}, "prices", sum(p.stat().st_size for p in (out / "prices").glob("*")))

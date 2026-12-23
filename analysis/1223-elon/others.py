"""Everybody else whose posts Polymarket's counter has followed: who they are, their past markets, posts and prices. A third test for the rule of
docs/tweets.md, and perhaps more markets for it.

  PYTHONPATH=~/polymarket-terminal/src python others.py OUT list        who, how many markets, how much was traded, what is open now
  PYTHONPATH=~/polymarket-terminal/src python others.py OUT all [MIN]   then posts and prices of everybody with more than MIN dollars traded (default 300000)
Polymarket's own public addresses only, three requests at a time; goes on where it stopped."""
import collections
import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from polysim import side

out = Path(sys.argv[1]).expanduser()
out.mkdir(parents=True, exist_ok=True)
least = float(sys.argv[3]) if len(sys.argv) > 3 else 300_000
t0 = time.time()
say = lambda *a: print(f"{time.time() - t0:5.0f} s", *a, flush=True)


def ask(url, q=None, tries=3):
    for i in range(tries):
        try:
            return side.get(url, q or {}, timeout=60)
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(1 + 2 * i)
    say("no answer", url[-60:], q, str(err)[:100])
    return None


def keep(path, make):
    """The rows of a file, made once."""
    if not path.exists():
        rows = make()
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path.with_suffix(".tmp"), "wt") as fh:
            fh.writelines(json.dumps(r) + "\n" for r in rows)
        path.with_suffix(".tmp").rename(path)
    return [json.loads(x) for x in gzip.open(path, "rt")]


def trackings():
    r = ask(f"{side.XTRACKER}/trackings", {"activeOnly": "false"})
    r = r.get("data", r) if isinstance(r, dict) else r
    return [{k: t.get(k) for k in ("id", "title", "startDate", "endDate", "marketLink", "isActive")} | {"handle": (t.get("user") or {}).get("handle"), "net": (t.get("user") or {}).get("platform")} for t in r or []]


T = keep(out / "trackings.jsonl.gz", trackings)
who = collections.defaultdict(list)
for t in T:
    who[t["handle"], t["net"]].append(t)
say(len(T), "counts of", len(who), "accounts")
other = {k: v for k, v in who.items() if k[0] not in ("elonmusk", "realDonaldTrump")}
slug = lambda t: (t.get("marketLink") or "").split("?")[0].rstrip("/").rsplit("/", 1)[-1]


def event(s):
    r = ask(f"{side.GAMMA}/events", {"slug": s})
    return side.compact_event(r[0], with_rules=True) if r else None


def events():
    links = sorted({slug(t) for v in other.values() for t in v if t.get("marketLink")})
    with ThreadPoolExecutor(3) as ex:
        return [e for e in ex.map(event, links) if e]


E = {e["slug"]: e for e in keep(out / "events.jsonl.gz", events)}
vol = lambda e: float(e.get("volume") or sum(float(m.get("volume") or m.get("volumeNum") or 0) for m in e["markets"]))
rows = []
for k, v in who.items():
    es = [E[slug(t)] for t in v if slug(t) in E]
    rows.append((sum(map(vol, es)), k, len(v), len(es), min(t["endDate"][:10] for t in v), max(t["endDate"][:10] for t in v), sum(bool(t["isActive"]) for t in v), v[-1].get("title")))
for r in sorted(rows, key=lambda r: (-r[0], -r[2])):
    print(f"  {str(r[1][0]):22s} {str(r[1][1]):13s} {r[2]:4d} counts, {r[3]:4d} markets found, traded ${r[0]:12,.0f}, {r[4]} to {r[5]}, open {r[6]}, e.g. {r[7]}")
if sys.argv[2] == "list":
    sys.exit()

good = [r[1] for r in rows if r[0] >= least]
for handle, net in good:
    def posts(handle=handle, net=net):
        r = ask(f"{side.XTRACKER}/users/{handle}/posts", {"platform": net, "startDate": "2025-06-01"})
        ps = r.get("data", r) if isinstance(r, dict) else r
        ps = ps.get("posts", ps) if isinstance(ps, dict) else ps
        return [{k: p.get(k) for k in ("id", "platformId", "createdAt", "importedAt")} for p in ps or []]
    say(handle, len(keep(out / "posts" / f"{handle}.jsonl.gz", posts)), "posts")


def prices(ev):
    dest = out / "prices" / f"{ev['slug']}.json.gz"
    if dest.exists():
        return
    series = {}
    for m in ev["markets"]:
        toks = m.get("clobTokenIds")
        toks = json.loads(toks) if isinstance(toks, str) else toks
        if toks:
            try:
                series[m.get("groupItemTitle") or m.get("slug")] = side.price_history(toks[0], ev)
            except Exception as e:  # noqa: BLE001
                series[m.get("groupItemTitle") or m.get("slug")] = {"error": str(e)[:200]}
    dest.parent.mkdir(exist_ok=True)
    with gzip.open(dest.with_suffix(".tmp"), "wt") as fh:
        json.dump(series, fh)
    dest.with_suffix(".tmp").rename(dest)


todo = [E[slug(t)] | {"handle": k[0]} for k in good for t in who[k] if slug(t) in E]
with ThreadPoolExecutor(3) as ex:
    for i, _ in enumerate(ex.map(prices, sorted(todo, key=vol, reverse=True))):
        if i % 20 == 19:
            say("prices of", i + 1, "of", len(todo), "events")
say("done", sum(p.stat().st_size for p in out.rglob("*.gz")) // 1000, "kB")

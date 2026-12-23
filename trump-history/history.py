"""Past "Elon Musk # of tweets" markets further back than polysim-side's backfill (which starts on 1 October 2026):
events with their results, bucket prices (3-hour steps when older than 90 days) and the official counter's posts.

  PYTHONPATH=~/polymarket-terminal/src python history.py OUT [SINCE] [UNTIL] [trump]     (default 2025-07-01 to 2026-10-01)
"trump" as the fourth word: Donald Trump's posts on Truth Social instead (the same kind of market, the same counter).
Polymarket's own public addresses only, three requests at a time; goes on where it stopped."""
import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

from polysim import side

out = Path(sys.argv[1]).expanduser()
since, until = (sys.argv[2:4] + ["2025-07-01", "2026-10-01"][len(sys.argv) - 2:])[:2]
trump = "trump" in sys.argv[4:]
OURS, USER, NET = ("donald-trump-of-truth-social-posts", "realDonaldTrump", "TRUTH_SOCIAL") if trump else ("elon-musk-of-tweets", "elonmusk", "X")
TAGS = ("tweets-markets", "trump") if trump else ("tweets-markets", "elon-musk")
(out / "prices").mkdir(parents=True, exist_ok=True)
t0 = time.time()
say = lambda *a: print(f"{time.time() - t0:5.0f} s", *a, flush=True)


def ask(q):
    for _ in range(3):
        try:
            return side.get(f"{side.GAMMA}/events", q)
        except Exception as e:  # noqa: BLE001 - told in the count below
            err = e
            time.sleep(2)
    say("no answer", q, str(err)[:100])
    return []


path = out / "events.jsonl.gz"
if not path.exists():
    qs, d, end = [], datetime.fromisoformat(since), datetime.fromisoformat(until)
    while d < end:
        for tag in TAGS:
            qs.append({"tag_slug": tag, "closed": "true", "limit": 100, "end_date_min": f"{d:%Y-%m-%d}", "end_date_max": f"{d + timedelta(days=5):%Y-%m-%d}"})
        d += timedelta(days=5)
    with ThreadPoolExecutor(3) as ex:
        found = {ev["slug"]: ev for evs in ex.map(ask, qs) for ev in evs if ev.get("slug", "").startswith(OURS)}
    with gzip.open(out / "events.tmp", "wt") as fh:
        for ev in found.values():
            fh.write(json.dumps(side.compact_event(ev, with_rules=True)) + "\n")
    (out / "events.tmp").rename(path)
events = [json.loads(x) for x in gzip.open(path, "rt")]
say(len(events), "events", sorted(e["endDate"][:10] for e in events)[:1], "to", sorted(e["endDate"][:10] for e in events)[-1:])

# the official counter's posts, half a month at a time
posts = out / "posts.jsonl.gz"
if not posts.exists():
    d, end, all_, empty = datetime.fromisoformat(since), datetime.fromisoformat(until), {}, []
    while d < end:
        e = min(end, d + timedelta(days=15))
        try:
            r = side.get(f"{side.XTRACKER}/users/{USER}/posts", {"platform": NET, "startDate": f"{d:%Y-%m-%d}", "endDate": f"{e:%Y-%m-%d}"}, timeout=120)
            ps = r.get("data", r) if isinstance(r, dict) else r
            ps = ps.get("posts", ps) if isinstance(ps, dict) else ps
            for p in ps or []:
                all_[str(p.get("id"))] = {k: v for k, v in p.items() if k not in ("content", "text", "fullText")} | {
                    "len": len(p.get("content") or p.get("text") or ""), "rt": (p.get("content") or p.get("text") or "").startswith("RT @")}
            if not ps:
                empty.append(f"{d:%Y-%m-%d}")
        except Exception as err:  # noqa: BLE001
            say("posts from", d, str(err)[:120])
        d = e
        time.sleep(0.3)
    with gzip.open(out / "posts.tmp", "wt") as fh:
        for p in all_.values():
            fh.write(json.dumps(p) + "\n")
    (out / "posts.tmp").rename(posts)
    say(len(all_), "posts; no posts from", empty)


def prices(ev):
    dest = out / "prices" / f"{ev['slug']}.json.gz"
    if dest.exists():
        return 0
    series = {}
    for m in ev["markets"]:
        toks = m.get("clobTokenIds")
        toks = json.loads(toks) if isinstance(toks, str) else toks
        if not toks:
            continue
        name = m.get("groupItemTitle") or m.get("slug")
        try:
            series[name] = side.price_history(toks[0], ev)
        except Exception as e:  # noqa: BLE001
            series[name] = {"error": str(e)[:200]}
    with gzip.open(dest.with_suffix(".tmp"), "wt") as fh:
        json.dump(series, fh)
    dest.with_suffix(".tmp").rename(dest)
    return 1


with ThreadPoolExecutor(3) as ex:
    for i, _ in enumerate(ex.map(prices, sorted(events, key=lambda e: e["endDate"], reverse=True))):
        if i % 20 == 19:
            say("prices of", i + 1, "events")
say("done", sum(p.stat().st_size for p in out.rglob("*.gz")) // 1000, "kB")

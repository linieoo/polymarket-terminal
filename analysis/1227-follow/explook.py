"""One look of the e bots without a bot, on the server (read only): how many experts the record knows, what they are buying right now.   explook.py RECORD.db [PAGES OF THE FEED]"""
import sys, time
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from polysim.experts import Feed, Record, SMALLEST_USD, kind_of, pages, read_event, wallet_of
from polysim.slow import GAMMA, fetch
t0 = time.time(); r = Record(Path(sys.argv[1])); X = r.experts(1.25, 5); two = {w for w, (s, n) in X.items() if s >= 2 and n >= 10}; print("record:", len(r.events()), "questions,", len(X), "wallets of 1.25+ (5+ questions),", len(two), "experts of 2+ (10+), read in", round(time.time() - t0, 2), "s")
rows = [x for p in pages(fetch, int(sys.argv[2]) if len(sys.argv) > 2 else 5, side="BUY", filter_type="CASH", filter_amount=SMALLEST_USD) for x in p]; span = rows[0]["timestamp"] - rows[-1]["timestamp"]; print(len(rows), "buys of $20+ in", round(span / 60, 1), "minutes, the newest", round(time.time() - rows[0]["timestamp"]), "s old;", len({x["transaction_hash"] for x in rows}), "different")
mine = [x for x in rows if wallet_of(x) in X and x.get("event_slug")]; slugs = sorted({x["event_slug"] for x in mine}); E = {}
for i in range(0, len(slugs), 20): E |= {e["slug"]: e for e in fetch(f"{GAMMA}/events?{urlencode([('slug', k) for k in slugs[i:i + 20]])}")}
kinds = Counter(kind_of(E[x["event_slug"]]) if x["event_slug"] in E else "not found" for x in mine); print("by our wallets:", len(mine), "in", len(slugs), "events:", dict(kinds.most_common()), "(None: sport, coins, weather ...)")
for x in [x for x in mine if x["event_slug"] in E and kind_of(E[x["event_slug"]])][:15]:
    q = next((q for q in read_event(E[x["event_slug"]]) if x["token_id"] in (q.yes, q.no)), None); s, n = X[wallet_of(x)]; print(f"  {round((time.time() - x['timestamp']) / 60):3d} min ago, skill {s:.1f} from {n:4d}: ${x['size'] * x['price']:6.0f} on {x['outcome'][:12]:12s} at {x['price']:.3f}, {q.kind if q else '-':9s} {x['event_slug'][:60]} | {q.name[:30] if q else 'closed'}")

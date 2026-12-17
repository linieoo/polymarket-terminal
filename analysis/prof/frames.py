"""Frames and messages per second in a recorder hour over one stretch, by
event type and by the market's role at that moment.
Usage: frames.py market-YYYYMMDD-HH.jsonl.gz START_UTC_S SECONDS"""
import collections as C, gzip, json, sys, urllib.request

path, t0, dur = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
slug_of, frames, fbytes = {}, 0, 0
msgs, per_role, per_role_type, changes = C.Counter(), C.Counter(), C.Counter(), C.Counter()
pending = []
for line in gzip.open(path, "rt"):
    r = json.loads(line)
    if r.get("ctl") == "market":
        slug_of[r["market"]["conditionId"]] = r["slug"]
        continue
    t = r["recv_ns"] / 1e9
    if t < t0 or "raw" not in r or r["raw"] == "PONG":
        continue
    if t >= t0 + dur:
        break
    frames += 1
    fbytes += len(r["raw"])
    m = json.loads(r["raw"])
    for x in (m if isinstance(m, list) else [m]):
        et = x.get("event_type") or ("price_change" if "price_changes" in x else "book" if "bids" in x else
                                     "/".join(sorted(x)[:3]))
        pending.append((t, x.get("market"), et, len(x.get("price_changes") or [])))


def role(slug, t):
    if not slug:
        return "unknown"
    ser, start = slug.split("-")[2], int(slug.rsplit("-", 1)[1])
    end = start + (300 if ser == "5m" else 900)
    return f"{'current' if start <= t < end else 'next' if t < start else 'ended'} {ser}"


missing = {mk for _, mk, _, _ in pending if mk and mk not in slug_of}
for mk in missing:  # markets discovered before this hour: ask Gamma
    try:
        with urllib.request.urlopen(f"https://gamma-api.polymarket.com/markets?condition_ids={mk}&closed=true",
                                    timeout=20) as fh:
            js = json.load(fh)
        if js:
            slug_of[mk] = js[0]["slug"]
    except Exception:  # noqa: BLE001
        pass
for t, mk, et, n in pending:
    msgs[et] += 1
    ro = role(slug_of.get(mk), t)
    per_role[ro] += 1
    per_role_type[(ro, et)] += 1
    changes[ro] += n
n = sum(msgs.values())
print(f"stretch {t0}..{t0 + dur} UTC s ({dur} s), file {path.rsplit('/', 1)[-1]}")
print(f"frames {frames} ({frames / dur:.0f}/s), messages {n} ({n / dur:.0f}/s), msgs/frame {n / max(frames, 1):.2f}, "
      f"avg frame {fbytes / max(frames, 1):.0f} B, {fbytes / dur / 1e3:.0f} kB/s")
print("\nby event type (msg/s):")
for k, v in msgs.most_common():
    print(f"  {k:24} {v / dur:8.1f}")
print("\nby market role (msg/s, level changes/s):")
for k, v in per_role.most_common():
    print(f"  {k:12} {v / dur:8.1f} {changes[k] / dur:8.1f}  " +
          ", ".join(f"{et} {c / dur:.1f}" for (ro, et), c in per_role_type.most_common() if ro == k))

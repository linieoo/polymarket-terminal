"""Is every bot back after the restart?  check1222.py <old run> <new run>"""
import collections
import itertools
import json
import sys


def bots(run, most=None):
    out = {}
    with open(run + "/telemetry.jsonl") as fh:
        for line in itertools.islice(fh, most):
            if '"bot_run"' in line[:60]:
                r = json.loads(line)
                out[r["bot_id"]] = r["params"]
    return out


def differs(a, b):
    return {k: (a.get(k), b.get(k)) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)}


old, new = bots(sys.argv[1], 20_000), bots(sys.argv[2])
print(f"bots before {len(old)}, now {len(new)}; missing {sorted(set(old) - set(new))}; added {sorted(set(new) - set(old))}")
print("a1fav changed only in", differs(old.get("a1fav", {}), new.get("a1fav", {})))
print("f4g differs from f4e in", differs(new.get("f4e", {}), new.get("f4g", {})))
print("other bots with changed settings:", {b: d for b in old if b in new and b != "a1fav" and (d := {k: v for k, v in differs(old[b], new[b]).items() if k != "whole_cents"})})
kinds, errors = collections.Counter(), collections.Counter()
with open(sys.argv[2] + "/telemetry.jsonl") as fh:
    for line in fh:
        try:
            r = json.loads(line)
        except ValueError:  # the line being written right now
            continue
        kinds[r["type"]] += 1
        if r["type"] == "order_link" and r.get("error"):
            errors[(r["bot_id"], str(r["error"])[:90])] += 1
        if r["type"] == "bot_error":
            errors[(r.get("bot_id"), "BOT ERROR " + str(r.get("error") or r)[:200])] += 1
print("rows", dict(kinds))
print("refusals and errors", errors.most_common(12))

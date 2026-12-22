"""Who earns the liquidity rewards, and what is left after their trading?  Public data, read-only, about 4 requests a second, 10 to 15 minutes.

    nice -n 19 ~/polysim-venv/bin/python rewardwho.py /root/rewardtape /root/rewardwho

1. Wallets that trade in the markets of the reward tape (both sides of each trade). 2. What each of them was paid in rewards since --days ago. 3. For those who were paid: their profit curve and account figures.
wallets.jsonl.gz: one line a wallet: {"w", "markets", "trades", "rewards": [[seconds, dollars, condition or "", type]], "pnl": as served, "stats": as served}"""
import argparse
import collections
import gzip
import json
import time
from pathlib import Path

from polysim.side import get

DATA, PNL = "https://data-api.polymarket.com/v2", "https://user-pnl-api.polymarket.com/user-pnl"


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def ask(url, params, pause=0.22):
    time.sleep(pause)
    return get(url, params, tries=3)


def pages(url, params, most):
    cur = None
    for _ in range(most):
        r = ask(url, params | ({"cursor": cur} if cur else {}))
        yield from r.get("data") or []
        p = r.get("pagination") or {}
        cur = p.get("next_cursor")
        if not cur or not p.get("has_more"):
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tape", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--days", type=float, default=14)
    ap.add_argument("--wallets", type=int, default=700)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    conds, since = [], int(time.time() - a.days * 86400)
    with gzip.open(a.tape / "terms.jsonl.gz", "rt") as fh:
        try:
            for line in fh:
                c = json.loads(line)["c"]
                if c not in conds:
                    conds.append(c)
        except (EOFError, ValueError):
            pass
    where, count = collections.defaultdict(set), collections.Counter()
    for i in range(0, len(conds), 5):
        try:
            for x in pages(f"{DATA}/trades", {"condition": ",".join(conds[i:i + 5]), "limit": 1000, "taker_only": "false"}, 4):
                if int(x["timestamp"]) >= since:
                    where[x["proxy_wallet"]].add(x["condition_id"])
                    count[x["proxy_wallet"]] += 1
        except Exception as e:
            log("trades", i, repr(e)[:150])
    ranked = sorted(where, key=lambda w: (-len(where[w]), -count[w]))[:a.wallets]
    log(len(conds), "markets,", len(where), "wallets; asking", len(ranked), "| in most markets:", [(w[:10], len(where[w]), count[w]) for w in ranked[:5]])
    paid = asked = 0
    with gzip.open(a.out / "wallets.jsonl.gz", "wt") as fh:
        for w in ranked:
            row = {"w": w, "markets": len(where[w]), "trades": count[w]}
            asked += 1
            try:
                got = list(pages(f"{DATA}/activity", {"user": w, "type": "REWARD,MAKER_REBATE", "start": since, "limit": 1000}, 3))
                row["rewards"] = [[int(x["timestamp"]), round(float(x.get("usdc_size") or x.get("size") or 0), 4), x.get("condition_id") or "", x.get("type")] for x in got]
                if asked in (1, 2) or (got and not paid):
                    log("example", json.dumps(got[:2])[:900])
                if sum(x[1] for x in row["rewards"]) >= 5:
                    paid += 1
                    for name, url, params in (("pnl", PNL, {"user_address": w, "interval": "1m", "fidelity": "1d"}), ("stats", f"{DATA}/user-stats", {"user": w})):
                        try:
                            row[name] = ask(url, params)
                        except Exception as e:
                            row[name] = repr(e)[:120]
            except Exception as e:
                row["error"] = repr(e)[:150]
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")
            if asked % 100 == 0:
                fh.flush()
                log(asked, "wallets asked,", paid, "with rewards")
    log("DONE", asked, "wallets,", paid, "with rewards")


if __name__ == "__main__":
    main()

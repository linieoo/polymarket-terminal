"""How do the wallets that live on liquidity rewards trade?  Public data, read-only, about 4 requests a second, 15 to 20 minutes.

    nice -n 19 ~/polysim-venv/bin/python farmers.py /root/rewardwho/wallets.jsonl.gz /root/farmers

Takes from the output of rewardwho.py the wallets whose rewards are at least 1% of what they traded: the ones that keep most of them and the ones that lose. For each: all trades since --days ago (and which of them it made
as a taker), what it holds now. Then the prices of the markets they traded in, every 10 minutes, to see what each fill was worth later.
wallets.jsonl.gz: {"w", "group", "stats", "r14", "trades": [[sec, condition, first outcome?, bought?, price, shares, taker?]], "value", "open"}; prices.jsonl.gz: {"c", "token", "px": [[sec, price of the first outcome]]};
markets.json.gz: condition -> slug, title, event slug"""
import argparse
import collections
import gzip
import json
import time
from pathlib import Path

from polysim.side import get

DATA = "https://data-api.polymarket.com/v2"


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def ask(url, params, pause=0.2):
    time.sleep(pause)
    return get(url, params, tries=3)


def pages(url, params, most, since):
    cur = None
    for _ in range(most):
        r = ask(url, params | ({"cursor": cur} if cur else {}))
        rows = r.get("data") or []
        yield from (x for x in rows if int(x["timestamp"]) >= since)
        p = r.get("pagination") or {}
        cur = p.get("next_cursor")
        if not rows or int(rows[-1]["timestamp"]) < since or not cur or not p.get("has_more"):
            return


def choose(path, most):
    out = []
    with gzip.open(path, "rt") as fh:
        for r in map(json.loads, fh):
            a = ((r.get("stats") or {}).get("data") or {}).get("all_time_pnl") if isinstance(r.get("stats"), dict) else None
            r14 = sum(x[1] for x in r.get("rewards") or [] if x[3] == "REWARD")
            if a and r14 >= 100 and a["reward_income"] >= 300 and a["reward_income"] >= 0.01 * a["volume_usdc"]:
                out.append({"w": r["w"], "r14": round(r14, 2), "keep": a["economic_pnl"] / a["reward_income"], "stats": a})
    out.sort(key=lambda x: -x["keep"])
    good = [x | {"group": "keeps"} for x in out if 0.15 < x["keep"] < 1.5][:most * 2 // 3]
    bad = [x | {"group": "loses"} for x in reversed(out) if x["keep"] < 0][:most // 3]
    return good + bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wallets", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--days", type=float, default=14)
    ap.add_argument("--most", type=int, default=75)
    ap.add_argument("--tokens", type=int, default=2600)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    since, chosen = int(time.time() - a.days * 86400), choose(a.wallets, a.most)
    log(collections.Counter(x["group"] for x in chosen))
    names, first, money = {}, {}, collections.Counter()
    with gzip.open(a.out / "wallets.jsonl.gz", "wt") as fh:
        for i, x in enumerate(chosen):
            try:
                key = lambda t: (t.get("transaction_hash"), t.get("token_id"), t.get("side"), t.get("price"), t.get("size"))
                every = list(pages(f"{DATA}/trades", {"user": x["w"], "limit": 1000, "taker_only": "false"}, 5, since))
                taken = {key(t) for t in pages(f"{DATA}/trades", {"user": x["w"], "limit": 1000, "taker_only": "true"}, 5, since)}
                x["trades"] = []
                for t in every:
                    c, yes = t["condition_id"], int(t.get("outcome_index") or 0) == 0
                    names.setdefault(c, [t.get("slug"), t.get("title"), t.get("event_slug")])
                    first.setdefault(c, {})[yes] = str(t["token_id"])
                    money[c] += float(t["price"]) * float(t["size"])
                    x["trades"].append([int(t["timestamp"]), c, int(yes), int(t["side"] == "BUY"), round(float(t["price"]), 4), round(float(t["size"]), 2), int(key(t) in taken)])
                for name, params in (("value", {"user": x["w"]}), ("positions", {"user": x["w"], "limit": 500})):
                    try:
                        r = ask(f"{DATA}/{name}", params)
                        x[name] = r if name == "value" else [[p.get("condition_id"), p.get("outcome_index"), p.get("size"), p.get("avg_price"), p.get("current_value")] for p in (r.get("data") if isinstance(r, dict) else r) or []]
                    except Exception as e:
                        x[name] = repr(e)[:120]
            except Exception as e:
                x["error"] = repr(e)[:200]
            fh.write(json.dumps(x, separators=(",", ":")) + "\n")
            if i in (0, 1) or (i + 1) % 15 == 0:
                fh.flush()
                log(i + 1, "wallets |", x["w"][:10], x["group"], len(x.get("trades", [])), "trades,", sum(t[6] for t in x.get("trades", [])), "as taker | value", str(x.get("value"))[:160], "| open", str(x.get("positions"))[:160], x.get("error", ""))
    with gzip.open(a.out / "markets.json.gz", "wt") as fh:
        json.dump(names, fh)
    log(len(names), "markets traded; prices of the", min(a.tokens, len(names)), "with most money")
    now, got, bad = int(time.time()), 0, collections.Counter()
    with gzip.open(a.out / "prices.jsonl.gz", "wt") as fh:
        for i, (c, _) in enumerate(money.most_common(a.tokens)):
            yes = True in first[c]
            try:
                r = ask(f"{DATA}/prices-history", {"token_id": first[c][yes], "start": since, "end": now, "bucket_seconds": 600}, 0.15)
                px = [[int(p["timestamp"]), round(float(p["price"]), 4)] for p in r.get("data") or []]
                fh.write(json.dumps({"c": c, "yes": int(yes), "px": px}, separators=(",", ":")) + "\n")
                got += bool(px)
            except Exception as e:
                bad[repr(e)[:80]] += 1
            if (i + 1) % 500 == 0:
                log(i + 1, "price series,", got, "with prices", bad.most_common(2))
    log("DONE", got, "price series", bad.most_common(3))


if __name__ == "__main__":
    main()

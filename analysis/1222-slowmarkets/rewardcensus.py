"""Everybody who was paid liquidity rewards in the last nights, from the chain, and what is left to them after trading. Public data, read-only, 10 to 15 minutes.

    nice -n 19 ~/polysim-venv/bin/python rewardcensus.py /root/rewardcensus

The payment of one known wallet leads to the sender of the rewards, the sender to all payments of that night. Then the account figures of everybody paid $5 or more last night, and all trades of 14 days of those
who are paid most for the least trading.
paid.json.gz: night -> {wallet: dollars}; stats.jsonl.gz: {"w", "stats"}; thrifty.jsonl.gz: {"w", "night", "ratio", "cash", "value", "trades": [[sec, condition, first outcome?, bought?, price, shares, taker?]]};
names.json.gz: condition -> [slug, title, event]"""
import argparse
import collections
import concurrent.futures
import gzip
import json
import time
from pathlib import Path

from polysim.side import get
from polysim.slow import fetch

DATA = "https://data-api.polymarket.com/v2"
RPCS = ("https://polygon-bor-rpc.publicnode.com", "https://polygon.drpc.org", "https://polygon-rpc.com")
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
PUSD = "0xC011a7E12a19f7B1f670d46F03B03f3342E82DFB"
KNOWN = ("0x21ffd2b7a212a6f277ed3eca1a9f8efcbca90d71", "0xa815f590e64fa64d417df72c581a32f5ff449cbe", "0xebe3291881167f0282b0868717c9d0463fbe10d8")


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def rpc(method, params):
    last = None
    for k in range(3):
        for u in RPCS:
            try:
                r = fetch(u, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, 30)
                if "result" in r and r["result"] is not None:
                    return r["result"]
                last = str(r)[:200]
            except Exception as e:
                last = repr(e)[:200]
        time.sleep(1 + 2 * k)
    raise RuntimeError(f"{method}: {last}")


def wallet(topic):
    return "0x" + topic[-40:].lower()


def pages(url, params, most, since):
    cur = None
    for _ in range(most):
        r = get(url, params | ({"cursor": cur} if cur else {}))
        rows = r.get("data") or []
        yield from (x for x in rows if int(x["timestamp"]) >= since)
        p = r.get("pagination") or {}
        cur = p.get("next_cursor")
        if not rows or int(rows[-1]["timestamp"]) < since or not cur or not p.get("has_more"):
            return


def payments(nights):
    """Night (UTC day) -> wallet -> dollars."""
    since, hashes = int(time.time() - nights * 86400 - 3600), {}
    for w in KNOWN:
        for x in pages(f"{DATA}/activity", {"user": w, "type": "REWARD", "start": since, "limit": 200}, 2, since):
            hashes[x["transaction_hash"]] = int(x["timestamp"])
    log(len(hashes), "payments of known wallets", {h[:12]: time.strftime("%d %H:%M:%S", time.gmtime(t)) for h, t in hashes.items()})
    out, senders, blocks = collections.defaultdict(lambda: collections.defaultdict(float)), collections.Counter(), {}
    for h, t in hashes.items():
        r = rpc("eth_getTransactionReceipt", [h])
        logs = [x for x in r["logs"] if x["topics"][0] == TRANSFER and len(x["topics"]) == 3]
        for x in logs:
            senders[x["address"].lower(), wallet(x["topics"][1])] += 1
        blocks[int(r["blockNumber"], 16)] = t
        log(h[:12], "block", int(r["blockNumber"], 16), "transfers", len(logs), "of", collections.Counter((x["address"][:8], wallet(x["topics"][1])[:10]) for x in logs).most_common(3))
    (token, sender), _ = senders.most_common(1)[0]
    log("token", token, "sender", sender)
    done = set()
    for b, t in sorted(blocks.items()):
        night, step, miss, k = t // 86400, 200, 0, b - 200
        while k < b + 4000 and miss < 4:  # until nobody is paid for a while
            hi = k + step - 1
            if k not in done:
                done.add(k)
                got = rpc("eth_getLogs", [{"fromBlock": hex(k), "toBlock": hex(hi), "address": token, "topics": [TRANSFER, "0x" + sender[2:].rjust(64, "0")]}])
                for x in got:
                    key = (x["transactionHash"], x["logIndex"])
                    if key not in done:
                        done.add(key)
                        out[night][wallet(x["topics"][2])] += int(x["data"], 16) / 1e6
                miss = 0 if got else miss + 1
                time.sleep(0.1)
            k += step
    return {n: dict(x) for n, x in out.items()}


def figures(w):
    try:
        a = get(f"{DATA}/user-stats", {"user": w}).get("data") or {}
        return w, a
    except Exception as e:
        return w, {"error": repr(e)[:100]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--nights", type=float, default=3)
    ap.add_argument("--least", type=float, default=5.0)
    ap.add_argument("--most", type=int, default=1500)
    ap.add_argument("--thrifty", type=int, default=90)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    paid = payments(a.nights)
    with gzip.open(a.out / "paid.json.gz", "wt") as fh:
        json.dump(paid, fh)
    for n, x in sorted(paid.items()):
        v = sorted(x.values(), reverse=True)
        log(time.strftime("%d %b", time.gmtime(n * 86400)), len(x), "wallets,", round(sum(v)), "dollars; largest", [round(q) for q in v[:8]], "| $5 or more:", sum(q >= 5 for q in v), "with", round(sum(q for q in v if q >= 5)))
    last = paid[max(paid)]
    ask = sorted((w for w, usd in last.items() if usd >= a.least), key=lambda w: -last[w])[:a.most]
    pool, rows = concurrent.futures.ThreadPoolExecutor(3), []
    with gzip.open(a.out / "stats.jsonl.gz", "wt") as fh:
        for i, (w, s) in enumerate(pool.map(figures, ask)):
            fh.write(json.dumps({"w": w, "stats": s}, separators=(",", ":")) + "\n")
            p = s.get("all_time_pnl") or {}
            if p.get("reward_income", 0) >= 50:
                rows.append((p["reward_income"] / max(p.get("volume_usdc") or 0, 1.0), w))
            if (i + 1) % 300 == 0:
                log(i + 1, "account figures")
    rows.sort(reverse=True)
    log(len(rows), "with $50 or more of rewards in all; rewards as part of the volume, best first:", [round(r, 3) for r, _ in rows[:30]])
    since, names = int(time.time() - 14 * 86400), {}

    def look(x):
        ratio, w = x
        row = {"w": w, "night": round(last[w], 2), "ratio": round(ratio, 4), "trades": []}
        try:
            key = lambda t: (t.get("transaction_hash"), t.get("token_id"), t.get("side"), t.get("price"), t.get("size"))
            every = list(pages(f"{DATA}/trades", {"user": w, "limit": 1000, "taker_only": "false"}, 3, since))
            taken = {key(t) for t in pages(f"{DATA}/trades", {"user": w, "limit": 1000, "taker_only": "true"}, 3, since)}
            for t in every:
                names.setdefault(t["condition_id"], [t.get("slug"), t.get("title"), t.get("event_slug")])
                row["trades"].append([int(t["timestamp"]), t["condition_id"], int(int(t.get("outcome_index") or 0) == 0), int(t["side"] == "BUY"), round(float(t["price"]), 4), round(float(t["size"]), 2), int(key(t) in taken)])
            row["value"] = float(get(f"{DATA}/value", {"user": w})["data"]["value"])
            row["cash"] = int(rpc("eth_call", [{"to": PUSD, "data": "0x70a08231" + w[2:].rjust(64, "0")}, "latest"]), 16) / 1e6
        except Exception as e:
            row["error"] = repr(e)[:150]
        return row

    with gzip.open(a.out / "thrifty.jsonl.gz", "wt") as fh:
        for i, row in enumerate(pool.map(look, rows[:a.thrifty])):
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")
            if i < 25:
                log({k: v for k, v in row.items() if k != "trades"}, len(row["trades"]), "trades in 14 days")
    with gzip.open(a.out / "names.json.gz", "wt") as fh:
        json.dump(names, fh)
    log("DONE", len(rows), "wallets with figures")


if __name__ == "__main__":
    main()

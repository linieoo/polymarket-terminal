"""Are the jumps in the bots' charts real? Read-only, about two minutes.

    nice -n 19 ~/polysim-venv/bin/python spikecheck.py ~/polymarket-terminal/data --bots g,v --out /root/spikecheck.json.gz

Counts every position again from the raw records, takes the winner from Polymarket itself instead of from our own record, compares the sums with what the dashboard shows, and looks in the markets behind the largest jumps for
real trades at the prices our bots got."""
import argparse
import base64
import calendar
import collections
import gzip
import json
import time
import urllib.request
from pathlib import Path

GAMMA, TRADES = "https://gamma-api.polymarket.com/markets", "https://data-api.polymarket.com/v2/trades"
hm = lambda ms: time.strftime("%d %H:%M", time.gmtime(ms / 1000))


def rows(path):
    with open(path, "rb") as fh:
        for line in fh:
            if b'"fill"' in line[:90] or b'"settlement"' in line[:90]:
                try:
                    yield json.loads(line)
                except ValueError:
                    pass


def positions(data, bots, first):
    """(folder, bot, asset) -> its fills [ms, buy?, price, shares, fee, maker?], what we booked as the payout, names"""
    P, runs = {}, sorted(p.parent for p in (data / "paper").glob("*/telemetry.jsonl") if p.parent.name >= first)
    files = [(r / "dashboard-rows.jsonl" if r != runs[-1] and (r / "dashboard-rows.jsonl").exists() else r / "telemetry.jsonl", r.name) for r in runs]
    files += [(data / x / "telemetry.jsonl", x) for x in ("paper-slow", "paper-far") if (data / x / "telemetry.jsonl").exists()]
    for path, name in files:
        for r in rows(path):
            if r["bot_id"][0] not in bots:
                continue
            p = P.setdefault((name, r["bot_id"], str(r["asset"])), {"f": [], "paid": None, "won": None, "at": None, "slug": None, "market": None})
            p["slug"], p["market"] = r.get("slug") or p["slug"], r.get("market") or p["market"]
            if r["type"] == "fill":
                p["f"].append((r["ts"], r["side"] == "BUY", r["price_u"] / 1e6, r["size_u"] / 1e6, float(r.get("fee") or 0), r.get("liquidity") == "maker"))
            elif p["paid"] is None:
                p["paid"], p["won"], p["at"] = float(r.get("payout") or 0), bool(r.get("winner")), r["ts"]
    return {k: p for k, p in P.items() if p["f"]}


def ask(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def results(assets):
    """asset -> [slug, question, condition, outcome, 1.0 won / 0.0 lost / None open, closed at]"""
    out = {}
    for closed in ("true", "false"):
        todo = [a for a in assets if a not in out]
        for i in range(0, len(todo), 20):
            time.sleep(0.15)
            for m in ask(f"{GAMMA}?closed={closed}&limit=100&" + "&".join(f"clob_token_ids={a}" for a in todo[i:i + 20])) or []:
                ids, px, names = (json.loads(m[k]) if isinstance(m.get(k), str) else m.get(k) or [] for k in ("clobTokenIds", "outcomePrices", "outcomes"))
                px = [float(x) for x in px]
                for a, x, o in zip(ids, px, names):
                    out[str(a)] = [m.get("slug"), m.get("question"), m.get("conditionId"), o, x if m.get("closed") and sorted(px) == [0.0, 1.0] else None, m.get("closedTime")]
    return out


def money(p, won):
    """cash that came back less what was paid, with what was left at the end worth ``won`` a share"""
    left = sum(n if b else -n for _, b, _, n, _, _ in p["f"])
    return sum((-q if b else q) * n - fee for _, b, q, n, fee, _ in p["f"]) + (left * won if left > 0.01 else 0.0), left


def rounds(p):
    """what the finished rounds of a position brought that is open again: up to the last moment all of it was sold"""
    cash = done = left = 0.0
    for _, b, q, n, fee, _ in sorted(p["f"]):
        cash, left = cash + (-q if b else q) * n - fee, left + (n if b else -n)
        if left < 0.01:
            done = cash
    return done


def real(cond, asset, since, pages=12):
    """[ms, taker bought our side?, price of our side, shares] of the real trades, back to ``since``"""
    out, cur = [], ""
    for _ in range(pages):
        r = ask(f"{TRADES}?condition={cond}&limit=1000" + (f"&cursor={cur}" if cur else ""))
        got = (r or {}).get("data") or []
        for x in got:
            same = str(x.get("token_id")) == asset
            buy, q = x.get("side") == "BUY", float(x["price"])
            out.append((int(x["timestamp"]) * 1000, buy == same, q if same else 1 - q, float(x["size"])))
        page = (r or {}).get("pagination") or {}
        cur = page.get("next_cursor")
        if not got or not cur or not page.get("has_more") or out[-1][0] < since:
            break
    return out


def dashboard():
    env = dict(line.strip().split("=", 1) for line in open("/root/.polysim-dash.env") if "=" in line)
    strip = lambda s: s.strip("'\"")
    key = base64.b64encode(f"{strip(env['POLYSIM_DASH_USER'])}:{strip(env['POLYSIM_DASH_PASS'])}".encode()).decode()
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8787/data", headers={"Authorization": "Basic " + key}), timeout=60) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", type=Path)
    ap.add_argument("--bots", default="g,v")
    ap.add_argument("--first", default="20261221-21", help="first run of polysim-paper to read")
    ap.add_argument("--top", type=int, default=16)
    ap.add_argument("--window", type=float, default=60.0, help="seconds around our fill in which a real trade counts")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    P = positions(a.data, set(a.bots.split(",")), a.first)
    R = {} if a.offline else results(sorted({k[2] for k in P}))
    print(len(P), "positions,", sum(len(p["f"]) for p in P.values()), "fills,", len({k[2] for k in P}), "outcomes;", sum(x[4] is not None for x in R.values()), "of them have an official result")

    # 1. our record of the winner against Polymarket's
    checked = wrong = 0
    booked, official, J, still = collections.defaultdict(float), collections.defaultdict(float), {}, collections.Counter()
    for (src, bot, asset), p in P.items():
        o = R.get(asset)
        won = o[4] if o else None
        left = money(p, 0.0)[1]
        if p["won"] is not None and won is not None:
            checked += 1
            if bool(won) != p["won"]:
                wrong += 1
                print("  WRONG WINNER", bot, o[0], "we say", p["won"], "Polymarket says", won)
        if left > 0.01 and p["paid"] is None and won is None:
            still[bot] += 1
            booked[bot] += rounds(p)
            official[bot] += rounds(p)
            continue
        mine = money(p, (p["paid"] / left) if p["paid"] is not None and left > 0.01 else (won or 0.0))[0]
        theirs = money(p, won if won is not None else (p["paid"] / left if p["paid"] is not None and left > 0.01 else 0.0))[0]
        booked[bot] += mine
        official[bot] += theirs
        at = p["at"] or (calendar.timegm(time.strptime(o[5][:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")) * 1000 if o and o[5] and left > 0.01 else p["f"][-1][0])
        J.setdefault((o[2] if o else p["market"]) or asset, []).append((bot, asset, theirs, at, p))
    print(f"winners checked against Polymarket: {checked}, wrong: {wrong}")

    # 2. the sums: counted again / with Polymarket's winners / on the dashboard
    try:
        D = {} if a.offline else {b["bot"]: b for b in dashboard()["bots"]}
    except Exception as e:
        D = {}
        print("dashboard not read:", type(e).__name__)
    for b in sorted(booked, key=lambda x: -official[x]):
        d = D.get(b)
        print(f"{b:5s} counted again {official[b]:+8.2f} | our record {booked[b]:+8.2f} | dashboard " + (f"{d['pnl']:+8.2f} (closed), open {d.get('open_pnl')}" if d else "-") + f" | still open {still[b]}")

    # 3. where the charts jump: what a bot's positions brought that finished within ten minutes
    T = collections.defaultdict(list)
    for xs in J.values():
        for bot, asset, pnl, at, p in xs:
            T[bot, int(at // 600_000)].append((pnl, (R.get(asset) or [p["slug"] or asset[:12]])[0]))
    print("\njumps (UTC, ten minutes):")
    for (bot, t), xs in sorted(T.items(), key=lambda kv: -abs(sum(x[0] for x in kv[1])))[:24]:
        xs.sort(key=lambda x: -abs(x[0]))
        print(f"  {hm(t * 600_000)} {bot:5s} {sum(x[0] for x in xs):+7.0f} from {len(xs)} positions: " + ", ".join(f"{str(k)[:44]} {v:+.0f}" for v, k in xs[:3]))

    # 4. the largest jumps, with real trades around our fills
    top = sorted(J.items(), key=lambda kv: -max(abs(x[2]) for x in kv[1]))[:a.top]
    out = []
    for cond, xs in top:
        asset = xs[0][1]
        o = R.get(asset) or [xs[0][4]["slug"], None, cond, "?", None, None]
        t0 = min(f[0] for x in xs for f in x[4]["f"])
        tr = [] if a.offline else real(cond, asset, t0 - 120_000)
        n = seen = 0
        ours = near = 0.0
        for bot, who, _, _, p in xs:
            for ts, buy, q, sh, _, maker in p["f"]:
                n += 1
                side = who == asset
                # a taker of ours needs others who took the same side at our price or a worse one, a resting order of ours needs a taker of the other side who went as far as our price
                w = [(x if side else 1 - x, z) for t, b, x, z in tr if abs(t - ts) <= a.window * 1000 and (b == side) == (buy != maker)]
                hit = [z for x, z in w if (x <= q + 0.0051 if buy else x >= q - 0.0051)]
                seen += bool(hit)
                near += sum(hit)
                ours += sh
        bots = collections.defaultdict(float)
        for bot, _, pnl, _, _ in xs:
            bots[bot] += pnl
        big = max(xs, key=lambda x: abs(x[2]))
        f = big[4]["f"]
        b = [x for x in f if x[1]]
        name = (R.get(big[1]) or [None] * 6)
        print(f"\n{o[0]} | {name[3] or ''} {'WON' if name[4] else 'lost' if name[4] == 0 else 'sold/open'} | closed {hm(big[3])}")
        print("   " + ", ".join(f"{k} {v:+.0f}" for k, v in sorted(bots.items(), key=lambda kv: -kv[1])))
        print(f"   {big[0]}: {len(b)} buys {hm(f[0][0])} to {hm(f[-1][0])}, {sum(x[3] for x in b):.0f} shares at {100 * sum(x[2] * x[3] for x in b) / max(sum(x[3] for x in b), 1e-9):.1f}c, {sum(x[5] for x in f)} of {len(f)} fills by waiting orders, "
              f"{len(f) - len(b)} sales")
        print(f"   all bots: {n} fills, {seen} with a real trade at our price or better within {a.window:.0f} s; {ours:.0f} shares of ours, {near:.0f} real ones there; {len(tr)} real trades read")
        out.append({"slug": o[0], "question": o[1], "cond": cond, "asset": asset, "outcome": o[3], "won": o[4], "bots": dict(bots), "fills": [[x[0], x[1] == asset, *f] for x in xs for f in x[4]["f"]], "real": tr})
    if a.out:
        with gzip.open(a.out, "wt") as fh:
            json.dump({"jumps": out, "all": [[k[0], k[1], (R.get(k[2]) or [p["slug"]])[0], (R.get(k[2]) or [None] * 6)[3], (R.get(k[2]) or [None] * 6)[4], p["at"], p["f"]] for k, p in P.items()]}, fh, separators=(",", ":"))


if __name__ == "__main__":
    main()

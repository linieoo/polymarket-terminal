"""Numbers every report computes (plan, section 7), from one run's telemetry.

    polysim-report data/replays/run.jsonl [--json out.json]

Per bot:

- P&L: settled payouts minus cost and fees, split per fill into the entry
  edge against the bot's own model, fees, and settlement luck (outcome minus
  the model's probability), also by seconds to close at the fill. Positions
  still open at the end are listed apart.
- Mark-outs: what the token is worth 1, 5, 30 and 60 s after each fill
  against the price paid (the bot's own book view, from its features rows:
  the mid, or the one side left on a one-sided book; the payout once the
  window has closed).
- Forecast quality: Brier score and log loss of the model's P(Up) and of the
  Up mid on the same rows, by seconds to close.
- Execution: decisions by action and reason, order answers, race outcomes,
  answer waits, maker fill ratio.
- Risk: P&L per settlement time (windows that end together, such as the
  two legs of a 5m/15m pair, count as one), worst, max drawdown, win rate.
- Price to beat: our TWAP against the official start and end prices.
- Feed gaps: stretches the recording misses (``feed_gap`` rows). A
  settlement whose windows lost ``GAP_FLAG_MS`` or more is counted apart
  (``pnl_resolved_clean`` leaves them out), and P&L is also split by how old
  the bot's book was when it sent the order (``pnl_by_book_age``): a profit
  that only shows on old books is the recording's lag, not an edge.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from ..feed import read_records

BUCKETS = ((0, 10), (10, 30), (30, 60), (60, 120), (120, 300), (300, 900))
HORIZONS = (1, 5, 30, 60)
AGE_BUCKETS = ((0, 1000, "<1s"), (1000, 2000, "1-2s"), (2000, 5000, "2-5s"), (5000, 10**12, ">=5s"))
GAP_FLAG_MS = 1000  # a window that lost this much of its recording is not counted as clean
# A mid is only a price when the book is tight: near the close books go one-sided or 0.01/0.99,
# and their "mid" of ~0.5 says nothing. Mark-outs and the tight-book forecast use rows within this.
TIGHT_SPREAD = 0.05
CAL_EDGES = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0001)


def _spread(row: dict, outcome: str) -> float | None:
    bids, asks = (row.get("up_bids"), row.get("up_asks")) if outcome == "Up" else \
        (row.get("down_bids"), row.get("down_asks"))
    if not bids or not asks:
        return None
    return asks[0][0] - bids[0][0]


def _mark(row: dict, outcome: str) -> tuple[float, bool] | None:
    """What a token is worth at a features row: its mid on a tight book; on a
    one-sided book (common near the close, when one side is all but decided)
    the side that is there, bid or ask; None on a wide or empty book. Leaving
    one-sided books out would drop mostly the winners (their asks are gone)
    and keep the losers, so late mark-outs would look far worse than they are."""
    bids, asks = (row.get("up_bids"), row.get("up_asks")) if outcome == "Up" else \
        (row.get("down_bids"), row.get("down_asks"))
    if bids and asks:
        if asks[0][0] - bids[0][0] > TIGHT_SPREAD:
            return None
        return (bids[0][0] + asks[0][0]) / 2, False
    if bids:
        return bids[0][0], True
    if asks:
        return asks[0][0], True
    return None


def _cal_bucket(p: float) -> str:
    for lo, hi in zip(CAL_EDGES, CAL_EDGES[1:]):
        if lo <= p < hi:
            return f"{lo:.1f}-{min(hi, 1.0):.1f}"
    return "other"


def _cal_table(acc: dict) -> dict:
    out = {}
    for k in sorted(acc):
        w, sq, sy, sp, n = acc[k]
        out[k] = {"n": n, "weight": round(w, 2), "mean_p": _r(sq / w), "observed": _r(sy / w)} | \
                 ({"mean_price": _r(sp / w)} if sp else {})
    return out


def _age_bucket(ms) -> str:
    if ms is None:
        return "unknown"
    return next((lab for lo, hi, lab in AGE_BUCKETS if lo <= ms < hi), "unknown")


def _window_span_ms(slug: str) -> tuple[int, int]:
    head, _, start = slug.rpartition("-")
    st = int(start) * 1000
    return st, st + (900_000 if head.endswith("15m") else 300_000)


def _q(xs: list[float], p: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return s[min(len(s) - 1, int(p * len(s)))]


def _stats(xs: list[float]) -> dict:
    if not xs:
        return {"n": 0}
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs)) if len(xs) > 1 else 0.0
    return {"n": len(xs), "mean": round(m, 3), "sd": round(sd, 3), "p50": round(_q(xs, 0.5), 3),
            "abs_p90": round(_q([abs(x) for x in xs], 0.9), 3)}


def _bucket(secs: float) -> str:
    for lo, hi in BUCKETS:
        if lo <= secs < hi:
            return f"{lo}-{hi}s"
    return "other"


def _bucket_order(label: str) -> float:
    return next((lo for lo, hi in BUCKETS if f"{lo}-{hi}s" == label), 9e9)


def _end_key(slug: str) -> int:
    """When a window settles: its start plus its length (5m or 15m)."""
    head, _, start = slug.rpartition("-")
    return int(start) + (900 if head.endswith("15m") else 300)


def _r(x, n=4):
    return None if x is None else round(x, n)


class _Feat:
    """A bot's features rows of one window, searchable by time."""

    def __init__(self) -> None:
        self.ts: list[int] = []
        self.rows: list[dict] = []

    def add(self, r: dict) -> None:
        self.ts.append(r["ts"])
        self.rows.append(r)

    def before(self, t: int) -> dict | None:
        i = bisect.bisect_right(self.ts, t) - 1
        return self.rows[i] if i >= 0 else None

    def after(self, t: int, max_gap_ms: int = 3000) -> dict | None:
        i = bisect.bisect_left(self.ts, t)
        if i < len(self.ts) and self.ts[i] - t <= max_gap_ms:
            return self.rows[i]
        return None


def build(paths: list[str]) -> dict:
    feats: dict[tuple, _Feat] = defaultdict(_Feat)  # (file, bot, window) -> rows
    links: dict[tuple, dict] = {}  # (file, order id) -> order_link row
    fills: dict[str, list[dict]] = defaultdict(list)
    settles: dict[str, list[dict]] = defaultdict(list)
    decisions: dict[str, Counter] = defaultdict(Counter)
    answers: dict[str, Counter] = defaultdict(Counter)
    races: dict[str, Counter] = defaultdict(Counter)
    waits: dict[str, list[int]] = defaultdict(list)
    quoted: dict[str, float] = defaultdict(float)
    kcal: dict[str, list[dict]] = defaultdict(list)
    fcal: dict[str, list[dict]] = defaultdict(list)
    winners: dict[str, str] = {}
    ends: dict[str, list[dict]] = defaultdict(list)
    runs: dict[str, dict] = {}
    gaps: list[dict] = []
    # Each file is its own replay: order ids and accounts restart, so keys carry the file number.
    for fi, path in enumerate(paths):
        for r in read_records([path]):
            r["_f"] = fi
            if r.get("type") == "feed_gap":
                gaps.append(r)
                continue
            _collect(r, fi, feats, links, fills, settles, decisions, answers, races, waits, quoted, kcal, fcal,
                     winners, ends, runs)
    gap_ms = _gap_ms_by_window(gaps)
    bots = sorted(set(runs) | set(fills) | set(decisions))
    out = {"files": len(paths), "windows_resolved": len(winners), "feed_gaps": _gap_summary(gaps, gap_ms),
           "bots": {}}
    for bot in bots:
        out["bots"][bot] = _bot_report(bot, runs.get(bot), feats, links, fills[bot], settles[bot], decisions[bot],
                                       answers[bot], races[bot], waits[bot], quoted[bot], kcal[bot], fcal[bot],
                                       winners, ends[bot], gap_ms)
    # variants side by side, best clean P&L first (pick on some hours, confirm on others)
    out["ranking"] = sorted(
        ({"bot": b, "pnl_resolved_clean": r["pnl"]["pnl_resolved_clean"], "clean_settlements": r["pnl"]["clean_settlements"],
          "clean_t": r["pnl"]["clean_per_window"]["t"],
          "entry_edge_vs_model": r["pnl"]["entry_edge_vs_model"], "settlement_luck": r["pnl"]["settlement_luck"],
          "fills": r["fills"]} for b, r in out["bots"].items()),
        key=lambda x: -x["pnl_resolved_clean"])
    return out


def _per_window(xs: list[float]) -> dict:
    """Mean, standard deviation, standard error and t of per-window P&L."""
    n = len(xs)
    if n < 2:
        return {"n": n, "mean": _r(xs[0], 2) if xs else None, "sd": None, "se": None, "t": None}
    mean = sum(xs) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1))
    se = sd / math.sqrt(n)
    return {"n": n, "mean": _r(mean, 2), "sd": _r(sd, 2), "se": _r(se, 2), "t": _r(mean / se, 2) if se else None}


def _gap_ms_by_window(gaps: list[dict]) -> dict[tuple, int]:
    """(file, slug) -> ms of the window's own time that the recording missed."""
    spans: dict[tuple, list[tuple[int, int]]] = defaultdict(list)
    for g in gaps:
        if g.get("slug"):
            spans[(g["_f"], g["slug"])].append((g["start"], g["end"]))
    out = {}
    for key, ss in spans.items():
        try:
            ws, we = _window_span_ms(key[1])
        except ValueError:
            continue
        total, cur_a, cur_b = 0, None, None
        for a, b in sorted((max(a, ws), min(b, we)) for a, b in ss):
            if b <= a:
                continue
            if cur_b is None or a > cur_b:
                total += (cur_b - cur_a) if cur_b is not None else 0
                cur_a, cur_b = a, b
            else:
                cur_b = max(cur_b, b)
        total += (cur_b - cur_a) if cur_b is not None else 0
        out[key] = total
    return out


def _gap_summary(gaps: list[dict], gap_ms: dict[tuple, int]) -> dict:
    ms = [g["ms"] for g in gaps]
    return {"count": len(gaps), "by_kind": dict(Counter(g.get("kind", "") for g in gaps)),
            "ms_total": sum(ms), "ms_p50": _q(ms, 0.5), "ms_p90": _q(ms, 0.9), "ms_max": max(ms) if ms else None,
            "windows_with_gaps": sum(1 for v in gap_ms.values() if v > 0),
            f"windows_missing_{GAP_FLAG_MS}ms_or_more": sum(1 for v in gap_ms.values() if v >= GAP_FLAG_MS)}


def _collect(r, fi, feats, links, fills, settles, decisions, answers, races, waits, quoted, kcal, fcal, winners,
             ends, runs) -> None:
    t = r.get("type")
    bot = r.get("bot_id")
    if t == "features":
        feats[(fi, bot, r["window"])].add(r)
    elif t == "order_link":
        if r.get("order_id"):
            links[(fi, r["order_id"])] = r
        if r.get("kind") != "cancel":
            answers[bot][f'{r["kind"]}:{r["status"]}' + (f' ({r["error"][:50]})' if r.get("error") else "")] += 1
        if r.get("kind") == "GTC-post" and r.get("status") == "live":
            quoted[bot] += float(r["size"])
    elif t == "fill":
        fills[bot].append(r)
    elif t == "settlement":
        settles[bot].append(r)
    elif t == "decision":
        decisions[bot][f'{r["action"]}:{r["reason"]}'] += 1
    elif t == "race":
        races[bot][str(r.get("outcome"))] += 1
    elif t == "answer_seen":
        waits[bot].append(r["wait_ms"])
    elif t == "k_calib":
        kcal[bot].append(r)
    elif t == "final_calib":
        fcal[bot].append(r)
        if r.get("official_winner"):
            winners.setdefault(r["window"], r["official_winner"])
    elif t == "window_end":
        winners[r["window"]] = r["winner"]
        ends[bot].append(r)
    elif t == "bot_run":
        runs[bot] = r


def _bot_report(bot, run, feats, links, fills, settles, decisions, answers, races, waits, quoted, kcal, fcal,
                winners, ends, gap_ms=None) -> dict:
    gap_ms = gap_ms or {}
    # ------------------------------------------------------------- P&L
    cost = fee = 0.0
    edge_sum = luck_sum = 0.0
    split_n = 0
    marks = {h: [] for h in HORIZONS}
    mark_settle = []
    by_window = defaultdict(lambda: {"cost": 0.0, "fees": 0.0, "payout": 0.0, "shares": 0.0, "resolved": False,
                                     "gap_ms": 0})
    maker_shares = taker_shares = 0.0
    held: dict[tuple, dict] = {}  # (file, token) -> {shares, window, outcome}
    by_left: dict[str, dict] = {}  # seconds-to-close bucket at the fill -> P&L parts
    by_age: dict[str, dict] = {}  # book age when the order was sent -> P&L parts
    fill_cal: dict[str, list] = {}  # model probability of the side bought -> [shares, sum q, sum won, sum price, n]
    mark_skipped = mark_one_sided = mark_past_end = 0
    for f in fills:
        fi = f["_f"]
        size = f["size_u"] / 1e6
        price = f["price_u"] / 1e6
        fe = float(f.get("fee") or 0)
        sign = 1.0 if f["side"] == "BUY" else -1.0
        cost += sign * size * price
        fee += fe
        if f["liquidity"] == "maker":
            maker_shares += size
        else:
            taker_shares += size
        link = links.get((fi, f["order_id"]), {})
        win = link.get("window")
        outcome = link.get("outcome")
        if win:
            bw = by_window[_end_key(win)]
            bw["cost"] += sign * size * price
            bw["fees"] += fe
            bw["shares"] += size
            bw["gap_ms"] = max(bw["gap_ms"], gap_ms.get((fi, win), 0))
            h = held.setdefault((fi, f["asset"]), {"shares": 0.0, "window": win, "outcome": outcome})
            h["shares"] += sign * size
        if not win or not outcome:
            continue
        fr = feats.get((fi, bot, win))
        row = fr.before(f["ts"]) if fr else None
        if row and row.get("p_up") is not None and win in winners and sign > 0:
            q = row["p_up"] if outcome == "Up" else 1 - row["p_up"]
            won = 1.0 if winners[win] == outcome else 0.0
            edge_sum += (q - price) * size
            luck_sum += (won - q) * size
            split_n += 1
            mark_settle.append((won - price))
            left = row["secs_left"] - (f["ts"] - row["ts"]) / 1000
            b = by_left.setdefault(_bucket(left), {"fills": 0, "shares": 0.0, "cost": 0.0, "pnl": 0.0,
                                                   "entry_edge": 0.0, "luck": 0.0})
            b["fills"] += 1
            b["shares"] += size
            b["cost"] += size * price
            b["pnl"] += (won - price) * size - fe
            b["entry_edge"] += (q - price) * size
            b["luck"] += (won - q) * size
            a = by_age.setdefault(_age_bucket(link.get("book_age_ms")),
                                  {"fills": 0, "shares": 0.0, "cost": 0.0, "pnl": 0.0, "entry_edge": 0.0, "luck": 0.0})
            a["fills"] += 1
            a["shares"] += size
            a["cost"] += size * price
            a["pnl"] += (won - price) * size - fe
            a["entry_edge"] += (q - price) * size
            a["luck"] += (won - q) * size
            c = fill_cal.setdefault(_cal_bucket(q), [0.0, 0.0, 0.0, 0.0, 0])
            c[0] += size
            c[1] += q * size
            c[2] += won * size
            c[3] += price * size
            c[4] += 1
        if fr and sign > 0:
            end_ms = _window_span_ms(win)[1]
            for hz in HORIZONS:
                t = f["ts"] + hz * 1000
                if t >= end_ms:  # past the close the token is worth its payout
                    if win in winners:
                        marks[hz].append((1.0 if winners[win] == outcome else 0.0) - price)
                        mark_past_end += 1
                    continue
                later = fr.after(t)
                m = _mark(later, outcome) if later else None
                if m is None:
                    mark_skipped += 1  # no book, or a wide one
                    continue
                if m[1]:
                    mark_one_sided += 1
                marks[hz].append(m[0] - price)
    payout = 0.0
    settled = set()
    for st in settles:
        p = float(st.get("payout") or 0)
        payout += p
        h = held.get((st["_f"], st["asset"]))
        if h:
            settled.add((st["_f"], st["asset"]))
            by_window[_end_key(h["window"])]["payout"] += p
            by_window[_end_key(h["window"])]["resolved"] = True
    # positions the replay ended with (the resolution came after its last market record):
    # settle them on the official result when it is known
    by_official = 0
    for key, h in held.items():
        if key in settled or h["window"] not in winners or not h["outcome"]:
            continue
        p = h["shares"] if winners[h["window"]] == h["outcome"] else 0.0
        payout += p
        by_official += 1
        by_window[_end_key(h["window"])]["payout"] += p
        by_window[_end_key(h["window"])]["resolved"] = True
    resolved = {w: v for w, v in by_window.items() if v["resolved"]}
    open_w = {w: v for w, v in by_window.items() if not v["resolved"]}
    pnl_resolved = sum(v["payout"] - v["cost"] - v["fees"] for v in resolved.values())
    clean = {w: v for w, v in resolved.items() if v["gap_ms"] < GAP_FLAG_MS}
    pnl_clean = sum(v["payout"] - v["cost"] - v["fees"] for v in clean.values())
    # ------------------------------------------------------------ risk
    order = sorted(resolved)
    series, peak, cum, dd = [], 0.0, 0.0, 0.0
    for w in order:
        v = resolved[w]
        x = v["payout"] - v["cost"] - v["fees"]
        series.append(x)
        cum += x
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    # -------------------------------------------------------- forecast
    fq: dict[str, dict] = {}
    rel: dict[str, dict] = {}  # secs-left bucket -> probability bucket -> [rows, sum p, sum y, 0, n]
    for (_, b, win), fr in feats.items():
        if b != bot or win not in winners:
            continue
        y = 1.0 if winners[win] == "Up" else 0.0
        for r in fr.rows:
            if r.get("p_up") is None or r["secs_left"] < 0:
                continue
            k = _bucket(r["secs_left"])
            d = fq.setdefault(k, {"n": 0, "brier_model": 0.0, "logloss_model": 0.0, "n_mid": 0, "brier_mid": 0.0,
                                  "brier_model_same_rows": 0.0, "n_tight": 0, "brier_mid_tight": 0.0,
                                  "brier_model_tight": 0.0})
            p = min(max(r["p_up"], 1e-6), 1 - 1e-6)
            d["n"] += 1
            d["brier_model"] += (p - y) ** 2
            d["logloss_model"] += -(y * math.log(p) + (1 - y) * math.log(1 - p))
            if r.get("up_mid") is not None:
                d["n_mid"] += 1
                d["brier_mid"] += (r["up_mid"] - y) ** 2
                d["brier_model_same_rows"] += (p - y) ** 2
                sp = _spread(r, "Up")
                if sp is not None and sp <= TIGHT_SPREAD:
                    d["n_tight"] += 1
                    d["brier_mid_tight"] += (r["up_mid"] - y) ** 2
                    d["brier_model_tight"] += (p - y) ** 2
            c = rel.setdefault(k, {}).setdefault(_cal_bucket(p), [0.0, 0.0, 0.0, 0.0, 0])
            c[0] += 1
            c[1] += p
            c[2] += y
            c[4] += 1
    for k, d in fq.items():
        n, nm, nt = d["n"], d["n_mid"], d["n_tight"]
        fq[k] = {"rows": n, "brier_model": _r(d["brier_model"] / n), "logloss_model": _r(d["logloss_model"] / n),
                 "rows_with_mid": nm, "brier_mid": _r(d["brier_mid"] / nm) if nm else None,
                 "brier_model_same_rows": _r(d["brier_model_same_rows"] / nm) if nm else None,
                 "rows_tight_book": nt, "brier_mid_tight": _r(d["brier_mid_tight"] / nt) if nt else None,
                 "brier_model_tight": _r(d["brier_model_tight"] / nt) if nt else None}
    return {
        "strategy": run.get("strategy") if run else None,
        "params_hash": run.get("params_hash") if run else None,
        "fills": len(fills), "maker_shares": round(maker_shares, 2), "taker_shares": round(taker_shares, 2),
        "pnl": {"resolved_settlements": len(resolved), "pnl_resolved": round(pnl_resolved, 2),
                "net_cost": round(cost, 2), "fees": round(fee, 4), "payouts": round(payout, 2),
                "clean_settlements": len(clean), "pnl_resolved_clean": round(pnl_clean, 2),
                "pnl_resolved_in_gap_windows": round(pnl_resolved - pnl_clean, 2),
                "settled_on_official_result": by_official, "open_settlements": len(open_w), "open_cost": round(sum(v["cost"] for v in open_w.values()), 2),
                "split_fills": split_n, "entry_edge_vs_model": round(edge_sum, 2),
                "settlement_luck": round(luck_sum, 2),
                # is the clean P&L more than noise? windows are the independent units
                "clean_per_window": _per_window([v["payout"] - v["cost"] - v["fees"] for v in clean.values()])},
        "pnl_by_secs_left": {k: {kk: (round(vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items()}
                             for k, v in sorted(by_left.items(), key=lambda kv: _bucket_order(kv[0]))},
        "pnl_by_book_age": {k: {kk: (round(vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items()}
                            for k, v in sorted(by_age.items(), key=lambda kv: [b[2] for b in AGE_BUCKETS].index(kv[0])
                                               if kv[0] != "unknown" else 9)},
        "markout_per_share": {f"{h}s": _r(sum(v) / len(v)) if v else None for h, v in marks.items()}
        | {"settle": _r(sum(mark_settle) / len(mark_settle)) if mark_settle else None},
        "risk": {"settlements": len(series), "win_rate": _r(sum(1 for x in series if x > 0) / len(series)) if series else None,
                 "worst_window": _r(min(series), 2) if series else None,
                 "best_window": _r(max(series), 2) if series else None, "max_drawdown": round(dd, 2)},
        "forecast": dict(sorted(fq.items(), key=lambda kv: _bucket_order(kv[0]))),
        # is the model's probability right? fills: probability of the side bought vs how often it won
        "fill_calibration": _cal_table(fill_cal),
        "forecast_calibration": {k: _cal_table(v) for k, v in sorted(rel.items(), key=lambda kv: _bucket_order(kv[0]))},
        "markouts_skipped": mark_skipped, "markouts_one_sided_book": mark_one_sided,
        "markouts_at_payout": mark_past_end,
        "execution": {"decisions": dict(decisions.most_common(25)), "answers": dict(answers.most_common(15)),
                      "races": dict(races), "answer_wait_ms_p50": _q(waits, 0.5), "answer_wait_ms_p90": _q(waits, 0.9),
                      "maker_fill_ratio": _r(maker_shares / quoted) if quoted else None},
        "price_to_beat": {"k_gap_official_minus_ours": _stats([r["gap"] for r in kcal]),
                          "k_delay_s_live": _stats([r["delay_ms"] / 1000 for r in kcal if not r.get("backfill")]),
                          "final_gap_official_minus_ours": _stats([r["gap"] for r in fcal]),
                          "basis_last": _r(kcal[-1]["basis"], 2) if kcal else None,
                          "twap_err_last": _r(kcal[-1]["twap_err"], 2) if kcal else None},
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="P&L, forecast and execution report of a bot run")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json", default=None, help="also write the report here")
    args = ap.parse_args(argv)
    rep = build(args.files)
    text = json.dumps(rep, indent=2)
    if args.json:
        Path(args.json).write_text(text)
    print(text)


__all__ = ["build", "main"]

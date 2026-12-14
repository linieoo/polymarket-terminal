"""Is the model's P(Up) right, and does mixing in the book's price help?

    polysim-calib data/replays/v5/*.jsonl [--bot a1] [--split-at 2026-12-14T18:00Z] [--json out.json]

Reads the ``features`` rows one bot logged (once a second per window) and
the official winners, then by seconds to close:

- calibration of the model, of the book's mid and of a pooled price, in
  probability deciles (mean forecast against how often Up won);
- Brier score of the model, the mid, and the logit pool
  ``logit(q) = (1 - w) logit(p_model) + w logit(mid)`` for w = 0 .. 1;
- the pool's weight and an intercept fitted on the windows before
  ``--split-at`` and scored on the windows after it (the honest number: a
  weight picked and scored on the same hours always looks good).

Rows of one window are strongly alike (one second apart), so every window
weighs the same in each bucket, however many rows it has there:
``windows`` is the real sample size, not ``rows``.

The mid is the Up book's (best bid + best ask) / 2, else one minus the Down
book's, only where the spread is at most ``--max-spread``.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from ..feed import read_records
from .fair import logit, sigmoid
from .report import BUCKETS, CAL_EDGES, _bucket, _bucket_order, _cal_bucket

WEIGHTS = tuple(i / 10 for i in range(11))


def book_mid(row: dict, max_spread: float) -> float | None:
    for side, flip in (("up", False), ("down", True)):
        bids, asks = row.get(f"{side}_bids"), row.get(f"{side}_asks")
        if bids and asks and asks[0][0] - bids[0][0] <= max_spread + 1e-9:
            m = (bids[0][0] + asks[0][0]) / 2
            return 1 - m if flip else m
    return None


def window_start(slug: str) -> int:
    return int(slug.rpartition("-")[2])


def load(paths: list[str], bot: str | None) -> tuple[str, dict[str, list[dict]], dict[str, str]]:
    rows: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))  # bot -> window -> rows
    winners: dict[str, str] = {}
    for r in read_records(paths):
        t = r.get("type")
        if t == "features" and r.get("p_up") is not None:
            if bot is None or r.get("bot_id") == bot:
                rows[r.get("bot_id")][r["window"]].append(r)
        elif t == "window_end" and r.get("winner"):
            winners[r["window"]] = r["winner"]
        elif t == "final_calib" and r.get("official_winner"):
            winners.setdefault(r["window"], r["official_winner"])
    if not rows:
        raise SystemExit("no features rows" + (f" for bot {bot}" if bot else ""))
    pick = bot or max(rows, key=lambda b: sum(len(v) for v in rows[b].values()))
    return pick, rows[pick], winners


def samples(rows: dict[str, list[dict]], winners: dict[str, str], max_spread: float) -> dict[str, list[tuple]]:
    """bucket -> [(window, weight, p_model, mid or None, y)], each window weighing 1 per bucket."""
    per: dict[tuple, list[tuple]] = defaultdict(list)
    for win, rs in rows.items():
        if win not in winners:
            continue
        y = 1.0 if winners[win] == "Up" else 0.0
        for r in rs:
            if r["secs_left"] < 0:
                continue
            p = r.get("p_model", r["p_up"])
            per[(_bucket(r["secs_left"]), win)].append((p, book_mid(r, max_spread), y))
    out: dict[str, list[tuple]] = defaultdict(list)
    for (b, win), xs in per.items():
        wt = 1.0 / len(xs)
        out[b].extend((win, wt, p, m, y) for p, m, y in xs)
    return out


def _brier(xs, f) -> float | None:
    tw = sum(x[1] for x in xs)
    return sum(x[1] * (f(x) - x[4]) ** 2 for x in xs) / tw if tw else None


def _cal(xs, f) -> dict:
    acc: dict[str, list[float]] = {}
    for x in xs:
        q = f(x)
        a = acc.setdefault(_cal_bucket(q), [0.0, 0.0, 0.0, 0])
        a[0] += x[1]
        a[1] += x[1] * q
        a[2] += x[1] * x[4]
        a[3] += 1
    return {k: {"rows": int(a[3]), "weight": round(a[0], 2), "mean_q": round(a[1] / a[0], 3),
                "observed": round(a[2] / a[0], 3)} for k, a in sorted(acc.items())}


def pool(w: float, c: float = 0.0):
    return lambda x: sigmoid((1 - w) * logit(x[2]) + w * logit(x[3]) + c)


def fit_pool(xs) -> tuple[float, float]:
    """Weighted logistic fit of y on (1 - w) logit(p) + w logit(mid) + c: grid on w, Newton on c."""
    best = None
    for i in range(41):
        w = i / 40
        c = 0.0
        for _ in range(20):
            g = h = 0.0
            for x in xs:
                q = sigmoid((1 - w) * logit(x[2]) + w * logit(x[3]) + c)
                g += x[1] * (q - x[4])
                h += x[1] * q * (1 - q)
            if h <= 1e-12:
                break
            step = g / h
            c -= max(-2.0, min(2.0, step))
            if abs(step) < 1e-7:
                break
        ll = 0.0
        for x in xs:
            q = min(max(sigmoid((1 - w) * logit(x[2]) + w * logit(x[3]) + c), 1e-9), 1 - 1e-9)
            ll -= x[1] * (x[4] * math.log(q) + (1 - x[4]) * math.log(1 - q))
        if best is None or ll < best[0]:
            best = (ll, w, c)
    return best[1], best[2]


def lead_check(rows: dict[str, list[dict]]) -> dict:
    """Does the exchanges' nowcast (``spot_lead``) tell where Chainlink goes?
    Mean absolute error, in USD, of the Chainlink price 1 and 2 features rows
    later (about 1 and 2 s) against Chainlink's price now and against the
    nowcast now."""
    out = {}
    for k in (1, 2):
        n = e_spot = e_lead = 0.0
        for rs in rows.values():
            rs = sorted(rs, key=lambda r: r["ts"])
            for a, b in zip(rs, rs[k:]):
                if a.get("spot_src") != "chainlink" or b.get("spot_src") != "chainlink" or a.get("spot_lead") is None:
                    continue
                if not 900 * k <= b["ts"] - a["ts"] <= 1100 * k:
                    continue
                n += 1
                e_spot += abs(b["spot"] - a["spot"])
                e_lead += abs(b["spot"] - a["spot_lead"])
        out[f"{k}s"] = {"rows": int(n), "mae_chainlink_now": _r(e_spot / n, 3) if n else None,
                        "mae_lead_now": _r(e_lead / n, 3) if n else None}
    return out


def analyse(paths: list[str], bot: str | None = None, split_at: int | None = None, max_spread: float = 0.05) -> dict:
    pick, rows, winners = load(paths, bot)
    by_b = samples(rows, winners, max_spread)
    wins = sorted({x[0] for xs in by_b.values() for x in xs}, key=window_start)
    if split_at is None and wins:  # default: the first half of the windows' time span trains, the rest tests
        a, b = window_start(wins[0]), window_start(wins[-1])
        split_at = (a + b) // 2
    out = {"bot": pick, "windows": len(wins), "split_at": split_at,
           "split_at_utc": datetime.fromtimestamp(split_at, timezone.utc).strftime("%Y-%m-%d %H:%M") if split_at else None,
           "max_spread": max_spread, "lead_check": lead_check(rows), "buckets": {}}
    for b in sorted(by_b, key=_bucket_order):
        xs = by_b[b]
        both = [x for x in xs if x[3] is not None]
        nw = len({x[0] for x in xs})
        tw = sum(x[1] for x in xs)
        d = {"rows": len(xs), "windows": nw, "rows_with_mid": len(both),
             "windows_with_mid": len({x[0] for x in both}),
             "mean_model": round(sum(x[1] * x[2] for x in xs) / tw, 3),
             "observed_up": round(sum(x[1] * x[4] for x in xs) / tw, 3),
             "brier_model_all_rows": _r(_brier(xs, lambda x: x[2]))}
        if both:
            twb = sum(x[1] for x in both)
            d["mean_mid"] = round(sum(x[1] * x[3] for x in both) / twb, 3)
            d["brier_by_mid_weight"] = {f"{w:.1f}": _r(_brier(both, pool(w))) for w in WEIGHTS}
            d["calibration_model"] = _cal(both, lambda x: x[2])
            d["calibration_mid"] = _cal(both, lambda x: x[3])
            d["calibration_pool_0.5"] = _cal(both, pool(0.5))
            train = [x for x in both if window_start(x[0]) < split_at]
            test = [x for x in both if window_start(x[0]) >= split_at]
            if len({x[0] for x in train}) >= 5 and test:
                w, c = fit_pool(train)
                d["fit"] = {"train_windows": len({x[0] for x in train}), "test_windows": len({x[0] for x in test}),
                            "mid_weight": w, "intercept": round(c, 3),
                            "test_brier_model": _r(_brier(test, lambda x: x[2])),
                            "test_brier_mid": _r(_brier(test, lambda x: x[3])),
                            "test_brier_fit": _r(_brier(test, pool(w, c))),
                            "test_brier_fit_no_intercept": _r(_brier(test, pool(w))),
                            "test_brier_by_mid_weight": {f"{v:.1f}": _r(_brier(test, pool(v))) for v in WEIGHTS}}
        out["buckets"][b] = d
    return out


def _r(x, n=4):
    return None if x is None else round(x, n)


def text(rep: dict) -> str:
    lines = [f"bot {rep['bot']}, {rep['windows']} windows, train before {rep['split_at_utc']} UTC, "
             f"mid only where spread <= {rep['max_spread']}"]
    lines.append(f"{'secs left':>9} {'win':>4} {'w/mid':>5} {'mean p':>6} {'mid':>5} {'up':>5} "
                 f"{'B model':>7} {'B mid':>6} {'B .5':>6} | {'fit w':>5} {'c':>6} {'test: model':>11} "
                 f"{'mid':>6} {'fit':>6} {'w only':>6}")
    for b, d in rep["buckets"].items():
        bw = d.get("brier_by_mid_weight", {})
        f = d.get("fit", {})
        lines.append(f"{b:>9} {d['windows']:>4} {d['windows_with_mid']:>5} {d['mean_model']:>6} "
                     f"{d.get('mean_mid', ''):>5} {d['observed_up']:>5} {bw.get('0.0', ''):>7} {bw.get('1.0', ''):>6} "
                     f"{bw.get('0.5', ''):>6} | {f.get('mid_weight', ''):>5} {f.get('intercept', ''):>6} "
                     f"{f.get('test_brier_model', ''):>11} {f.get('test_brier_mid', ''):>6} "
                     f"{f.get('test_brier_fit', ''):>6} {f.get('test_brier_fit_no_intercept', ''):>6}")
    lc = rep.get("lead_check") or {}
    lines.append("Chainlink 1 s / 2 s ahead, mean abs error (USD): " + ", ".join(
        f"{k}: now {v['mae_chainlink_now']} vs exchanges' nowcast {v['mae_lead_now']} ({v['rows']} rows)"
        for k, v in lc.items()))
    lines.append("")
    lines.append("calibration by decile (rows, mean forecast -> observed Up), windows weigh 1 per bucket:")
    for b, d in rep["buckets"].items():
        if "calibration_model" not in d:
            continue
        lines.append(f"  {b}")
        for name in ("calibration_model", "calibration_mid", "calibration_pool_0.5"):
            cells = " ".join(f"{k}:{v['rows']}/{v['mean_q']}->{v['observed']}" for k, v in d[name].items())
            lines.append(f"    {name[12:]:>8}  {cells}")
    return "\n".join(lines)


def _parse_time(s: str) -> int:
    if s.isdigit():
        return int(s)
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Calibration of the model's P(Up) and of a model/book mix")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--bot", default=None, help="bot id whose features rows to read (default: the one with most)")
    ap.add_argument("--split-at", default=None, help="windows starting before this train the fit (ISO time or "
                                                     "unix seconds; default: middle of the span)")
    ap.add_argument("--max-spread", type=float, default=0.05)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    rep = analyse(args.files, args.bot, _parse_time(args.split_at) if args.split_at else None, args.max_spread)
    if args.json:
        Path(args.json).write_text(json.dumps(rep, indent=2))
    print(text(rep))


__all__ = ["analyse", "book_mid", "fit_pool", "main", "BUCKETS", "CAL_EDGES"]


if __name__ == "__main__":
    main()

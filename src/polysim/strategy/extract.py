"""Compact tables from paper or replay telemetry, for analysis away from the server.

    polysim-extract data/paper/20261215-* --out data/extract/1217

Reads each run's telemetry.jsonl (or the files given) once, skipping the
bulky rows (features, books) by their type prefix, and writes:

- ``windows.csv``: one row per bot and window it followed (``window_end``):
  shares, cost, fees, payout, P&L, winner, the model's last P(Up).
- ``decisions.csv``: every non-hold decision (buys, cancels, quotes) with
  its own fields as JSON, joined to its order answer (status, shares, book
  age, wait).
- ``fills.csv``: every fill of a bot (price, shares, fee, side, liquidity).
- ``holds.csv``: hold rows counted per run, bot, UTC hour and reason. Holds
  are logged at most once a second per window and reason, so a count is
  roughly the seconds the bot spent in that state: this is what says why a
  bot does not trade.
- ``gaps.csv``: feed gaps (stretches the feed missed).
- ``features.csv`` (only with ``--features-bots``): the once-a-second model
  and top-of-book rows of those bots (model mean/sd/p, price to beat,
  Chainlink TWAP so far, volatility, best asks/bids of both tokens).
- ``runs.json``: each run's bots with their strategy and parameters.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from ..fastjson import loads

KEEP = (b'"window_end"', b'"decision"', b'"order_link"', b'"fill"', b'"bot_run"', b'"feed_gap"')


def _files(paths: list[str]) -> list[tuple[str, Path]]:
    out = []
    for p in map(Path, paths):
        if p.is_dir():
            f = p / "telemetry.jsonl"
            if f.exists():
                out.append((p.name, f))
        elif p.exists():
            out.append((p.parent.name if p.name == "telemetry.jsonl" else p.stem, p))
    return sorted(out)


FEAT_COLS = ("secs_left", "k", "k_src", "k_official", "spot", "spot_src", "spot_age_ms", "spot_lead", "cl_twap",
             "s10", "s60", "s300", "sigma", "p_up", "p_model", "mean", "sd", "up_mid", "book_age_ms")


def _feature_row(run: str, r: dict) -> dict:
    row = {"run": run, "bot": r.get("bot_id"), "window": r.get("window"), "series": r.get("series"),
           "ts": r.get("ts"), "exch_ts": r.get("exch_ts")}
    row.update({k: r.get(k) for k in FEAT_COLS})
    for side in ("up_asks", "up_bids", "down_asks", "down_bids"):
        lv = r.get(side) or []
        row[f"{side[:-1]}_px"] = lv[0][0] if lv else None
        row[f"{side[:-1]}_sz"] = lv[0][1] if lv else None
        row[f"{side}_n"] = sum(s for _, s in lv) if lv else 0  # shares in the top 5 levels
    return row


def extract(paths: list[str], out: Path, features_bots: tuple[str, ...] = ()) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    feats: list[dict] = []
    keep = KEEP + ((b'"features"',) if features_bots else ())
    runs: dict[str, dict] = {}
    holds: Counter = Counter()
    links: dict[str, dict] = {}
    wins, decs, fills, gaps = [], [], [], []
    for run, path in _files(paths):
        with open(path, "rb") as fh:
            for line in fh:
                head = line[:40]
                if not any(k in head for k in keep):
                    continue
                try:
                    r = loads(line)
                except ValueError:
                    continue
                t = r.get("type")
                bot = r.get("bot_id")
                if t == "features":
                    if bot in features_bots:
                        feats.append(_feature_row(run, r))
                    continue
                if t == "decision":
                    if r.get("action") == "hold":
                        hour = (r.get("ts") or 0) // 3_600_000 * 3600
                        holds[(run, bot, hour, r.get("reason"))] += 1
                        continue
                    extra = {k: v for k, v in r.items() if k not in
                             ("type", "mode", "bot_id", "ts", "decision_id", "window", "action", "reason")}
                    decs.append({"run": run, "bot": bot, "ts": r.get("ts"), "decision_id": r.get("decision_id"),
                                 "window": r.get("window"), "action": r.get("action"), "reason": r.get("reason"),
                                 "fields": json.dumps(extra, separators=(",", ":"))})
                elif t == "order_link":
                    did = r.get("decision_id")
                    if did:
                        links[f"{run}|{did}"] = r
                elif t == "window_end":
                    wins.append({"run": run, "bot": bot, "ts": r.get("ts"), "window": r.get("window"),
                                 "series": r.get("series"), "winner": r.get("winner"),
                                 "shares_up": r.get("shares_up"), "shares_down": r.get("shares_down"),
                                 "cost": r.get("cost"), "fees": r.get("fees"), "payout": r.get("payout"),
                                 "pnl": r.get("pnl"), "last_p_up": r.get("last_p_up"), "k_src": r.get("k_src"),
                                 "k_official": r.get("k_official")})
                elif t == "fill":
                    if bot is None:
                        continue
                    fills.append({"run": run, "bot": bot, "ts": r.get("ts"), "asset": r.get("asset"),
                                  "side": r.get("side"), "price": (r.get("price_u") or 0) / 1e6,
                                  "shares": (r.get("size_u") or 0) / 1e6, "fee": r.get("fee"),
                                  "liquidity": r.get("liquidity") or r.get("role"), "order_id": r.get("order_id")})
                elif t == "bot_run":
                    runs.setdefault(run, {})[bot] = {"strategy": r.get("strategy"), "params": r.get("params"),
                                                     "start_ts": r.get("ts"), "code": r.get("code_version")}
                elif t == "feed_gap":
                    gaps.append({"run": run, **{k: v for k, v in r.items() if k not in ("type", "mode")}})
    for d in decs:
        lk = links.get(f"{d['run']}|{d['decision_id']}") or {}
        d.update({"status": lk.get("status"), "outcome": lk.get("outcome"), "amount": lk.get("amount"),
                  "limit": lk.get("price"), "shares": lk.get("shares"), "book_age_ms": lk.get("book_age_ms"),
                  "wait_ms": (lk["answer_ts"] - lk["send_ts"]) if lk.get("answer_ts") and lk.get("send_ts") else None,
                  "error": lk.get("error")})

    def write(name: str, rows: list[dict]) -> None:
        cols: list[str] = []
        for row in rows:
            for k in row:
                if k not in cols:
                    cols.append(k)
        with open(out / name, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)

    write("windows.csv", wins)
    write("decisions.csv", decs)
    write("fills.csv", fills)
    write("gaps.csv", gaps)
    write("holds.csv", [{"run": k[0], "bot": k[1], "hour": k[2], "reason": k[3], "n": n} for k, n in sorted(
        holds.items(), key=lambda kv: (kv[0][0], str(kv[0][1]), kv[0][2], str(kv[0][3])))])
    if features_bots:
        write("features.csv", feats)
    (out / "runs.json").write_text(json.dumps(runs, indent=1, default=str))
    return {"runs": len(runs), "windows": len(wins), "decisions": len(decs), "fills": len(fills),
            "hold_rows": sum(holds.values()), "gaps": len(gaps), "features": len(feats)}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", help="run directories (with telemetry.jsonl) or telemetry files")
    ap.add_argument("--out", required=True)
    ap.add_argument("--features-bots", default="", help="comma-separated bot ids whose features rows to keep")
    args = ap.parse_args(argv)
    bots = tuple(b for b in args.features_bots.split(",") if b)
    print(json.dumps(extract(args.paths, Path(args.out), bots)))


if __name__ == "__main__":
    main()

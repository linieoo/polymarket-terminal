"""Fetch the official start and end prices of past windows from Gamma.

    polysim-official --from 2026-12-14T08 --to 2026-12-14T14 --out data/official

Every BTC Up/Down event on Gamma carries ``eventMetadata.priceToBeat`` (the
Chainlink 60 s TWAP at the window start) and, after the end,
``eventMetadata.finalPrice`` (the TWAP at the end). The price recorder polls
these live (source ``gamma``) and records when they appeared; this command
fills in hours recorded before that, so replays can still give bots the
official price to beat and reports can score their own TWAP estimates.

The output has the price recorder's line format, one file per UTC day
(``official-YYYYMMDD.jsonl.gz``), so it goes to ``polysim-replay --prices``
next to the price files. The moment each number became public is not known
for back-filled windows: the price to beat is placed ``--k-delay-s`` after
the start (Gamma had it 22 s in on 14 Dec, past its CDN cache) and the final price at
the market's ``closedTime`` (or the end plus ``--final-delay-s``). The lines
are marked ``backfill``.
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from .prices import fetch_event, gamma_compact
from .recorder import GAMMA
from .windows import SERIES, window_start

log = logging.getLogger("polysim.official")


def _parse_hour(s: str) -> int:
    s = s.strip().rstrip("Z")
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H", "%Y-%m-%d"):
        try:
            return int(datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).timestamp())
        except ValueError:
            continue
    raise SystemExit(f"bad time {s!r}: use YYYY-MM-DDTHH[:MM] (UTC)")


def _closed_ns(closed_time: str | None) -> int | None:
    if not closed_time:
        return None
    try:
        t = datetime.fromisoformat(closed_time.replace(" ", "T").replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return int(t.timestamp() * 1e9)


def fetch_results(assets: list[str], timeout: float = 10.0, get=None) -> dict[str, list]:
    """asset id -> [condition id, won, closed ms] for those of ``assets`` whose market has resolved.
    When a request fails, the ones found before it."""
    import urllib.request

    def _get(url: str):
        req = urllib.request.Request(url, headers={"User-Agent": "polysim-recorder"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())

    out: dict[str, list] = {}
    for i in range(0, len(assets), 20):  # token ids are ~77 digits: keep the URLs short
        q = "&".join(f"clob_token_ids={a}" for a in assets[i:i + 20])
        try:
            markets = (get or _get)(f"{GAMMA}/markets?closed=true&limit=100&{q}")
        except (OSError, ValueError) as e:
            log.warning("results of %d assets: %s", len(assets) - i, e)
            break
        for m in markets:
            ids, prices = m.get("clobTokenIds"), m.get("outcomePrices")
            ids = json.loads(ids) if isinstance(ids, str) else ids or []
            prices = json.loads(prices) if isinstance(prices, str) else prices or []
            pays = [float(x) for x in prices]
            if len(ids) != len(pays) or sorted(pays) != [0.0] * (len(pays) - 1) + [1.0]:
                continue  # not resolved to one winner (yet)
            ns = _closed_ns(m.get("closedTime")) or _closed_ns(m.get("endDate"))
            for a, x in zip(ids, pays):
                out[str(a)] = [m.get("conditionId") or "", x == 1.0, (ns or 0) // 1_000_000]
    return {a: out[a] for a in assets if a in out}


def backfill_lines(c: dict, start: int, step: int, k_delay_s: float, final_delay_s: float) -> list[dict]:
    """Price-recorder lines for one window: the price to beat alone at its
    assumed time, then the full record when the final price came out."""
    out = []
    if c.get("priceToBeat") is not None:
        first = dict(c, finalPrice=None, closed=False, outcomePrices=None, closedTime=None,
                     resolutionStatus=None, backfill=True)
        out.append({"recv_ns": int((start + k_delay_s) * 1e9), "src": "gamma",
                    "raw": json.dumps(first, separators=(",", ":"))})
    if c.get("finalPrice") is not None:
        t = _closed_ns(c.get("closedTime")) or int((start + step + final_delay_s) * 1e9)
        out.append({"recv_ns": t, "src": "gamma", "raw": json.dumps(dict(c, backfill=True), separators=(",", ":"))})
    return out


def run(t0: int, t1: int, series: list[str], out: Path, k_delay_s: float, final_delay_s: float,
        fetch=fetch_event, pause_s: float = 0.05) -> list[Path]:
    lines: list[dict] = []
    for name in series:
        prefix, step = SERIES[name]
        for start in range(window_start(t0, step), t1, step):
            slug = f"{prefix}-{start}"
            try:
                ev = fetch(slug)
            except Exception as e:
                log.warning("%s: %s", slug, e)
                continue
            if ev:
                lines += backfill_lines(gamma_compact(ev), start, step, k_delay_s, final_delay_s)
            time.sleep(pause_s)
    lines.sort(key=lambda r: r["recv_ns"])
    by_day: dict[str, list[dict]] = {}
    for i, rec in enumerate(lines):
        rec["ingest"] = i
        day = time.strftime("%Y%m%d", time.gmtime(rec["recv_ns"] / 1e9))
        by_day.setdefault(day, []).append(rec)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for day, recs in by_day.items():
        path = out / f"official-{day}.jsonl.gz"
        old = []
        if path.exists():  # merge with an earlier backfill of the same day
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                old = [json.loads(x) for x in fh if x.strip()]
        keep = {(r["recv_ns"], r["raw"]): r for r in old + recs}
        merged = sorted(keep.values(), key=lambda r: r["recv_ns"])
        tmp = path.with_name(path.name + ".part")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            for r in merged:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        tmp.replace(path)
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Fetch official price to beat / final price of past windows")
    ap.add_argument("--from", dest="t0", required=True, help="UTC, e.g. 2026-12-14T08")
    ap.add_argument("--to", dest="t1", required=True, help="UTC, exclusive")
    ap.add_argument("--series", default="5m,15m")
    ap.add_argument("--out", default="data/official")
    ap.add_argument("--k-delay-s", type=float, default=22.0)
    ap.add_argument("--final-delay-s", type=float, default=30.0)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    series = [s.strip() for s in args.series.split(",") if s.strip() in SERIES]
    for p in run(_parse_hour(args.t0), _parse_hour(args.t1), series, Path(args.out), args.k_delay_s,
                 args.final_delay_s):
        print(p)


__all__ = ["backfill_lines", "fetch_results", "main", "run"]

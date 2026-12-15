"""How late the market channel is on a fresh connection, right now.

    polysim-lagprobe --seconds 60

Opens one new market-channel connection with the recorder's subscription
(BTC 5m/15m windows), prints the feed lag (host clock minus the exchange
timestamp of level changes and trades) every 10 s, and writes nothing. Compare
it with the recorder's status line: if a fresh connection is on time while the
recorder's has been seconds late for minutes, the delay is queued on that
connection and a reconnect clears it; if both are late, the exchange is.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
import statistics
import tempfile
from pathlib import Path

from .recorder import Recorder


def _pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


class _Probe(Recorder):
    async def _status(self) -> None:  # no status lines: they would take the lags
        await asyncio.Event().wait()


async def probe(seconds: int, every: int = 10, series: list[str] | None = None) -> list[dict]:
    rec = _Probe(Path(tempfile.mkdtemp(prefix="polysim-lagprobe-")), series or ["5m", "15m"], write_files=False)
    rec.loop = asyncio.get_running_loop()
    task = asyncio.create_task(rec.run_once())
    out = []
    try:
        for _ in range(max(1, seconds // every)):
            await asyncio.sleep(every)
            lags, rec.lags_ms = rec.lags_ms, []
            row = {"n": len(lags)}
            if lags:
                row.update(p50=round(statistics.median(lags)), p90=round(_pct(lags, 0.9)), max=round(max(lags)))
            out.append(row)
            print(f"last {every}s: {row}", flush=True)
            if task.done():
                break
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
        rec.archive.close()
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Feed lag of a fresh market-channel connection")
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--series", default="5m,15m")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(probe(args.seconds, series=[s.strip() for s in args.series.split(",") if s.strip()]))


if __name__ == "__main__":
    main()

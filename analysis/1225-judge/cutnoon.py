"""On the server: what the slow and the reward bots did since a time today.   nice -n 19 python cutnoon.py OUTDIR "2026-12-25 13:00" """
import shutil, sys, time
sys.argv, start = sys.argv[:2], sys.argv[2]
from cut1225 import HOME, OUT, at, since, t0
since(HOME / "paper-slow/telemetry.jsonl", "slow-telemetry.jsonl.gz", at(start)); since(HOME / "paper-rewards/telemetry.jsonl", "rewards-telemetry.jsonl.gz", at(start)); since(HOME / "paper-rewards/middles.jsonl", "rewards-middles.jsonl.gz", at(start))
f = HOME / f"paper-slow/books-{start[:10].replace('-', '')}.jsonl.gz"; shutil.copy(f, OUT / f"slow-{f.name}")
print("total", round(sum(x.stat().st_size for x in OUT.rglob("*") if x.is_file()) / 1e6, 1), "MB;", round(time.time() - t0), "s; ALL DONE")

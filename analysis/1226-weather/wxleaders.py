"""The best weather traders by Polymarket's own leaderboard, and what is known about each (public data API, read only, on the server).   wxleaders.py OUT"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, "/root/polymarket-terminal/src")
from polysim.wallets import Api, rows_of, wallet_of
OUT = Path(sys.argv[1]); api = Api(rate=6.); B = {}; W = {}
for per in ("day", "week", "month", "all"):
    for by in ("pnl", "volume"):
        try: rows = [r for page in api.pages("/leaderboard", {"category": "weather", "time_period": per, "sort_by": by, "limit": 50}, max_pages=2) for r in page]
        except Exception as e: print(per, by, repr(e)[:150]); continue
        B[f"{per}:{by}"] = rows; print(per, by, len(rows), json.dumps(rows[0])[:300] if rows else "")
        for r in rows: W.setdefault(wallet_of(r), []).append(f"{per}:{by}")
for i, w in enumerate(x for x in W if x):
    try: B.setdefault("stats", {})[w] = rows_of(api.get("/user-stats", {"user": w}))
    except Exception as e: print(w, repr(e)[:100])
(OUT / "wx-leaders.json").write_text(json.dumps(B)); print(len(W), "wallets", api.calls, "requests")

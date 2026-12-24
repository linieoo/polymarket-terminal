"""Do Musk and the others post less on holidays than their pace of the weeks before says?   python3 holidays.py"""
import datetime as dt, glob, gzip, json
import numpy as np
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
def day(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(NY).date()
HOL = {"Thanksgiving 25": ("2025-11-27", 2), "Christmas 25": ("2025-12-24", 3), "New Year 26": ("2025-12-31", 2), "Easter 26": ("2026-04-03", 3), "Memorial Day": ("2026-05-25", 1), "4 July 26": ("2026-07-03", 3), "Labor Day": ("2026-09-07", 1), "Thanksgiving 26": ("2026-11-26", 2)}
for who in ("elon", "trump", "WhiteHouse", "ZelenskyyUa", "NYCMayor", "tedcruz", "cz_binance", "khamenei_ir"):
    seen = {}
    for f in glob.glob(f"/home/user/audit/d/{who}-history/posts.jsonl.gz") + (["/home/user/audit/d/elon1223/posts.jsonl.gz"] if who == "elon" else []):
        for l in gzip.open(f, "rt"):
            r = json.loads(l)
            for p in (r["posts"] if "posts" in r else [r]): seen[p["platformId"]] = day(p["createdAt"])
    if not seen: print(who, "nothing"); continue
    a, b = min(seen.values()), max(seen.values()); n = np.zeros((b - a).days + 1)
    for d in seen.values(): n[(d - a).days] += 1
    k = 0.5 ** (1 / 6); pace = np.full(len(n), np.nan); s = w = 0.0
    for i in range(len(n)):
        if w > 3: pace[i] = s / w
        s, w = s * k + n[i], w * k + 1
    r = n / pace
    print(f"\n{who}: {a} to {b}, {n.mean():.0f} a day; a usual day has {np.nanmedian(r):.2f} of the pace, 3 days in a row spread {np.nanstd([np.nansum(n[i:i+3]) / np.nansum(pace[i:i+3]) for i in range(10, len(n) - 3) if np.isfinite(pace[i])]):.2f}")
    for h, (d, m) in HOL.items():
        i = (dt.date.fromisoformat(d) - a).days
        if i < 8 or i + m > len(n): continue
        print(f"  {h:16s} {n[i:i+m].sum():4.0f} posts in {m} days, pace {pace[i]*m:5.0f}, ratio {n[i:i+m].sum()/(pace[i]*m):.2f}   the 7 days from it: {n[i:i+7].sum():4.0f} against {pace[i]*7:4.0f}, {n[i:i+7].sum()/(pace[i]*7):.2f}")

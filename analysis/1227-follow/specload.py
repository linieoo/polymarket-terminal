"""events.jsonl.gz + trades-*.txt.zst + wallets.txt -> trades.pkl: ev mk side (outcome the taker goes for, 0/1) c (price of that side) usd ts w bought won fee, and events.pkl.   specload.py DIR"""
import gzip, io, json, re, sys, numpy as np, pandas as pd, zstandard
from pathlib import Path
D = Path(sys.argv[1]); E = [json.loads(x) for x in gzip.open(D / "events.jsonl.gz", "rt")]
MON = "january|february|march|april|may|june|july|august|september|october|november|december"
fam = lambda s: re.sub(r"(-M)+", "-M", re.sub(r"[-]?\d+[a-z]*", "", re.sub(rf"\b({MON})\b", "M", s)))[:70]
CAT = (("charts", {"billboard", "spotify", "music", "charts", "streaming", "grammys"}), ("tv", {"netflix", "tv", "television", "youtube", "mrbeast", "tiktok", "podcast", "reality-tv"}), ("films", {"movies", "box-office", "rotten-tomatoes", "oscars"}), ("tweets", {"tweets-markets"}),
       ("mentions", {"mentions", "mention-markets"}), ("rankings", {"ai-rankings", "app-store", "ai", "openai", "tech", "big-tech", "steam", "video-games"}), ("polls", {"approvals", "polls"}), ("economy", {"economy", "economic-indicators", "inflation", "gas", "shipping", "fed", "global-rates", "economic-policy", "finance", "business", "earnings", "ipos"}),
       ("elections", {"elections"}), ("world", {"geopolitics", "world", "middle-east", "ukraine"}), ("politics", {"politics", "trump", "legal"}), ("culture", {"pop-culture", "culture", "celebrities", "awards"}))
cat = lambda tags: next((c for c, t in CAT if t & set(tags)), "other")
ts = lambda s: pd.Timestamp(s).timestamp() if s else np.nan
rows = [(i, e["slug"], fam(e["slug"]), cat(e["tags"]), ts(e["a"]), ts(e["b"]), max([ts(m[4].replace(" ", "T").replace("+00", "+00:00") if m[4] else None) for m in e["m"]] or [np.nan]), e["v"], len(e["m"])) for i, e in enumerate(E)]
EV = pd.DataFrame(rows, columns="ev slug fam cat start end closed volume markets".split()); EV["done"] = EV.closed.fillna(EV.end); out = []; more = {}
for p in sorted(D.glob("trades-*.txt.zst")):
    txt = zstandard.ZstdDecompressor().decompress(p.read_bytes(), max_output_size=1 << 32).decode().split("\n"); i = 0; blocks = []
    while i < len(txt):
        if not txt[i].startswith("#"): i += 1; continue
        ev, n, mo = (int(v) for v in txt[i][1:].split(",")); t = int(txt[i + 1]); more[ev] = mo
        if n: blocks.append((ev, t, i + 2, n))
        i += 2 + n
    lines = "\n".join("\n".join(txt[a:a + n]) for _, _, a, n in blocks); A = pd.read_csv(io.StringIO(lines), header=None, names="mk y b p size dt w".split(), dtype=dict(mk="int16", y="int8", b="int8", p="float32", size="float32", dt="int32", w="int32"))
    N = [n for *_, n in blocks]; A["ev"] = np.repeat(np.array([b[0] for b in blocks], "int32"), N); A["ts"] = np.repeat(np.array([b[1] for b in blocks], "int64"), N) - A.dt; out.append(A.drop(columns="dt")); del txt, lines
T = pd.concat(out, ignore_index=True); T["side"] = np.where(T.b == 1, T.y, 1 - T.y).astype("int8"); T["c"] = np.where(T.b == 1, T.p, 1 - T.p).astype("float32"); T["usd"] = (T["size"] * T.c).astype("float32")
M = {(i, j): (m[3], m[6]) for i, e in enumerate(E) for j, m in enumerate(e["m"])}; key = T.ev.astype("int64") * 1000 + T.mk; res = {i * 1000 + j: v for (i, j), v in M.items()}
won0 = key.map({k: (v[0][0] if len(v[0]) == 2 and sorted(v[0]) == [0., 1.] else np.nan) for k, v in res.items()}); T["won"] = np.where(T.side == 0, won0, 1 - won0).astype("float32"); T["fee"] = (key.map({k: max(v[1], .01) for k, v in res.items()}) * T.c * (1 - T.c)).astype("float32")
T = T.rename(columns=dict(b="bought"))[["ev", "mk", "side", "c", "usd", "ts", "w", "bought", "won", "fee"]]; EV["more"] = EV.ev.map(more); T.to_pickle(D / "trades.pkl"); EV.to_pickle(D / "events.pkl")
print(len(T), "trades,", T.w.nunique(), "wallets,", T.ev.nunique(), "events with trades of", len(EV), "| cut", int(EV.more.fillna(0).sum()), "| no clear result", round(float(T.won.isna().mean()), 3)); X = T.groupby("ev").agg(n=("c", "size"), usd=("usd", "sum")).join(EV.set_index("ev")); print(X.groupby("cat").agg(events=("n", "size"), trades=("n", "sum"), usd=("usd", "sum"), first=("end", "min"), last=("end", "max")).assign(first=lambda d: pd.to_datetime(d["first"], unit="s").dt.date, last=lambda d: pd.to_datetime(d["last"], unit="s").dt.date).to_string())

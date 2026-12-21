"""All taker trades on the BTC 5m/15m windows since 15 Dec: who wins, and where on the map takers win or lose."""
import glob, json, sys
import numpy as np, pandas as pd
from pxlib import zread, D, load_px

def load_trades():
    xs = []
    for p in sorted(glob.glob(f"{D}/**/wt-*.csv.zst", recursive=True)):
        try: d = zread(p, dtype={"slug": str, "outcome": str, "side": str})
        except Exception as e: print("skip", p, e); continue
        if len(d): xs.append(d)
    T = pd.concat(xs, ignore_index=True)
    T = T.drop_duplicates(["ts", "slug", "outcome", "side", "price", "size", "wallet"])
    return T

if __name__ == "__main__":
    off = pd.read_pickle("off.pkl")  # slug -> k, final
    T = load_trades()
    W = pd.Series(np.where(off.final >= off.k, "Up", "Down"), index=off.index).where(off.final.notna() & off.k.notna())
    T["win"] = T.slug.map(W)
    T["start"] = T.slug.str.rsplit("-", n=1).str[1].astype(int); T["ser"] = T.slug.str.extract(r"updown-(\d+m)")[0]
    L = T.ser.map({"5m": 300, "15m": 900})
    T["ts"] = pd.to_numeric(T.ts); T.loc[T.ts > 1e11, "ts"] = T.ts / 1000
    T["left"] = T.start + L - T.ts
    T = T.dropna(subset=["win"])
    won = (T.outcome == T.win).astype(float)
    buy = T.side.str.upper().str[0] == "B"
    fee = .05 * T.price * (1 - T.price)
    # everything as a purchase: selling O at p = buying the other side at 1-p
    T["pb"] = np.where(buy, T.price, 1 - T.price); T["wb"] = np.where(buy, won, 1 - won)
    T["gross"] = (T.wb - T.pb) * T["size"]; T["fee"] = fee * T["size"]; T["pnl"] = T.gross - T.fee; T["cost"] = T.pb * T["size"]
    T.to_pickle("T.pkl"); print(len(T), "trades", T.slug.nunique(), "windows", T.wallet.nunique(), "wallets", pd.to_datetime(T.ts.min(), unit="s"), pd.to_datetime(T.ts.max(), unit="s"))

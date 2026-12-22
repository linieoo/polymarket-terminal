"""How the wallets that live on rewards trade, and what their fills cost them.  farmersjudge.py DIR   (DIR: output of farmers.py)

A fill goes Yes (bought Yes or sold No) or No; its worth later is the price of Yes 10 minutes, 1 hour, 6 hours, a day later and today (the last point of a price series is today's price or the result)."""
import collections
import gzip
import json
import re
import sys

import gzrows
import numpy as np
import pandas as pd

D = sys.argv[1].rstrip("/") + "/"
KIND = [("weather", r"temperature|rain|snow|hurricane"), ("sport", r"\bvs\.?\b|\bwin on 20|o/u|spread:|championship|premier league|nba|nfl|ufc|world cup|grand prix|tournament|playoff|super bowl|serie a|la liga|ballon|heisman|match"),
        ("coins, stocks", r"bitcoin|btc|ethereum|\beth\b|solana|xrp|crypto|token|fdv|airdrop|stock|close (above|below)|s&p|nasdaq|nvidia|tesla|market cap|rental price|\([A-Z]{2,5}\)"),
        ("tweets", r"tweets|posts? from|post \d+"), ("films, music", r"movie|box office|opening|gross|album|song|spotify|grammy|oscar|golden globe|netflix|steam|game awards|youtube|video|rotten"),
        ("economy", r"fed |interest rate|inflation|cpi|gdp|unemployment|jobs|recession|tariff|bps"), ("war, world", r"ukrain|russia|israel|iran|gaza|china|taiwan|ceasefire|strike|nuclear|nato|venezuela|syria|korea|putin|zelensk"),
        ("politics", r"trump|president|election|senate|governor|mayor|congress|prime minister|party|nominee|approval|minister|vote|bill|supreme court|parliament"), ("technology", r"openai|gpt|claude|gemini|\bai\b|model|spacex|starship|launch|apple|google|anthropic|xai|grok")]


def kind(title):
    t = title or ""
    return next((k for k, r in KIND if re.search(r, t, re.I if k != "x" else 0)), "other")


wallets = list(gzrows.rows(D + "wallets.jsonl.gz"))
names = json.load(gzip.open(D + "markets.json.gz", "rt"))
px = {}
for r in gzrows.rows(D + "prices.jsonl.gz"):
    a = np.array(r["px"], float).reshape(-1, 2)
    if len(a):
        px[r["c"]] = a[:, 0], a[:, 1] if r["yes"] else 1 - a[:, 1]
rows = []
for x in wallets:
    for t, c, yes, buy, p, n, taker in x.get("trades", []):
        up = bool(yes) == bool(buy)
        q = p if yes else 1 - p
        row = dict(w=x["w"][:10], group=x["group"], t=t, c=c, kind=kind((names.get(c) or ["", ""])[1]), up=up, q=q, n=n, usd=p * n, taker=taker, opens=buy)
        if c in px:
            T, P = px[c]
            for name, s in (("m10", 600), ("h1", 3600), ("h6", 21600), ("d1", 86400)):
                i = np.searchsorted(T[:-1], t + s) if len(T) > 1 else 0
                row[name] = (P[i] - q) * (1 if up else -1) if i < len(T) - 1 and T[i] < t + s + 3 * 3600 else np.nan
            row["now"] = (P[-1] - q) * (1 if up else -1)
        rows.append(row)
F = pd.DataFrame(rows)
F.to_pickle(D + "fills.pkl")
pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 200)
print(len(wallets), "wallets,", len(F), "fills,", F.c.nunique(), "markets, prices for", round(F.now.notna().mean(), 2), "| errors", sum("error" in x for x in wallets))


def cents(g, col):
    x = g[g[col].notna()]
    return 100 * (x[col] * x.n).sum() / x.n.sum() if len(x) else np.nan


def summary(g):
    m, k = g[g.taker == 0], g[g.taker == 1]
    return pd.Series(dict(fills=len(g), maker=len(m) / len(g), shares=g.n.median(), usd=(g.usd).sum(), m10=cents(m, "m10"), h1=cents(m, "h1"), h6=cents(m, "h6"), d1=cents(m, "d1"), now=cents(m, "now"), taker_now=cents(k, "now"), lost=(g.now * g.n).sum()))


W = F.groupby("w").apply(summary, include_groups=False).join(F.groupby("w").agg(group=("group", "first"), markets=("c", "nunique")))
W["r14"] = pd.Series({x["w"][:10]: x["r14"] for x in wallets})
W["net14"] = W.r14 + W.lost
W["per_usd"] = W.r14 / W.usd
W["keep_all"] = pd.Series({x["w"][:10]: x["keep"] for x in wallets})
print("\nworth of a maker's fill later, cents a share weighted by shares; lost = all fills of 14 days at today's price; net14 = rewards + that")
print(W.sort_values("net14", ascending=False)[["group", "markets", "fills", "maker", "shares", "usd", "r14", "lost", "net14", "per_usd", "m10", "h1", "h6", "d1", "now", "taker_now", "keep_all"]].round(2).to_string())
print("\nsum", W[["usd", "r14", "lost", "net14"]].sum().round(0).to_dict(), "| in profit over 14 days:", (W.net14 > 0).mean().round(2))
print("\nby kind of market (all wallets)")
print(F.groupby("kind").apply(summary, include_groups=False).sort_values("usd", ascending=False).round(2).to_string())
print("\nby price of Yes")
print(F.groupby(pd.cut(F.q, [0, .05, .1, .2, .35, .5, .65, .8, .9, .95, 1])).apply(summary, include_groups=False).round(2).to_string())
print("\nby size of the fill")
print(F.groupby(pd.cut(F.usd, [0, 5, 20, 50, 100, 250, 1000, 1e9])).apply(summary, include_groups=False).round(2).to_string())

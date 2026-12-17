# Tracking other Polymarket bots (research, 17 Dec 2026)

Question (linie): can we see what other bots on Polymarket do, in the BTC
Up/Down, weather and Elon markets, and do we take what is already on chain or
start tracking? Everything below was tried from the VPS on 17 Dec.

## Short answer

Yes, both. Polymarket's Data API v2 gives every wallet's trades, positions,
PnL and a leaderboard without a key, and history goes back as far as we ask.
The chain (Polygon) has every fill, including the maker side that the API's
per-market feed leaves out. Plan:

1. **History, now:** pull from the Data API: the leaderboard per category
   and window, then each interesting wallet's trades and activity. Cheap,
   one script, no node.
2. **Live, later:** a small tracker that polls `v2/trades` for the markets we
   already record (BTC 5m/15m; weather and Elon via polysim-side), stamped
   with our book state at that moment. That lets us replay "what did wallet X
   see when it traded" against our own recordings, which the API alone can't.
3. **Makers / exact fills:** Polygon `eth_getLogs` on ExchangeV3 (public RPC
   works) when we need maker identities or sub-second order.

## What NEX changed

- Data API v1 is gone (HTTP 410 on `/trades`, `/leaderboard`, `/holders`, ...).
  Everything is under `https://data-api.polymarket.com/v2/` with one envelope
  `{"data": ..., "pagination": {"has_more", "next_cursor"}}`. A cursor request
  must repeat the other query params.
- CLOB `prices-history` is gone (410); it is `data-api /v2/prices-history`
  (`token_id`, `start`/`end` at most 15 days apart, `bucket_seconds` 60-86400;
  1 min kept at least 7 days, 5 min 60 days, 30 min 90 days, 3 h/12 h for
  all history).
- Gamma `/events` pages over 50 rows need `Accept-Encoding: gzip` (406
  otherwise) and are capped at 100 rows.
- On chain, new markets trade on **ExchangeV3** (Polymarket Protocol V2,
  `0xe3333700cA9d93003F00f0F71f8515005F6c00Aa`), positions live in
  **PositionManager** (`0x006F54F7f9A22e0000CC2AB60031000000ae9fEF`), collateral
  is **pUSD**. The old CTF Exchange / Neg Risk Exchange still emit fills for
  legacy markets (over 50 blocks: ExchangeV3 ~6,900 logs, CTF Exchange ~150,
  Neg Risk ~40).

## Data API v2 endpoints (no key)

Rate limits (docs, Data API v2): 800 req/10 s overall; `/v2/trades` 300/10 s;
`/v2/positions`, `/v2/activity`, `/v2/prices-history` 200/10 s. 429/503 carry
`Retry-After`. `/v2/status` reports ingestion lag (2 s behind the chain when
tried).

| endpoint | what it gives | tried |
|---|---|---|
| `GET /v2/trades?condition=<id>` | every trade in a market: wallet, side, size, price, outcome, timestamp (s), tx hash | one BTC 5m window: 2,143 trades, 732 wallets, 3 pages of 1,000; trades start 13 min before the window opens |
| `GET /v2/trades?user=<wallet>` | a wallet's trades across markets | yes |
| `taker_only=true`, `side`, `start`/`end`, `event_id`, `filter_type`/`filter_amount` | filters | yes (taker_only) |
| `GET /v2/activity?user=` | trades, splits, merges, redemptions (`type`), `usdc_size` | yes |
| `GET /v2/leaderboard?time_period=week&category=crypto&sort_by=pnl` | ranked wallets with PnL and volume | top 50 returned; #1 +$206k on $95k volume this week |
| `GET /v2/user-stats?user=` | trade count, all-time realized PnL, fees refunded, maker rebates | yes |
| `GET /v2/user-pnl?user=&interval=&fidelity=` | PnL series | not yet |
| `GET /v2/positions?user=` / `?condition=` | open and closed positions with avg price, realized/unrealized PnL | doc example |
| `GET /v2/positions/snapshot?user=&date=` | a wallet's positions at the end of a day | not yet |
| `GET /v2/holders?condition=` | top holders per outcome | yes |
| `GET /v2/biggest-winners?time_period=&category=` | largest wins | not yet |

Caveat: `trades?condition=` has exactly one row per transaction, and it is
the taker's side. The maker on the other side (for example a market-making
bot) is not in that market's list. Their own `trades?user=` shows trades, but to
see who made each fill you need the chain.

Observed: the wallet that traded the most USD in that BTC 5m window
(`0xc5e6…2d79`) has 36,300 trades and **−$265k realized** all-time, plus
$18.9k fees refunded and $7.8k maker rebates. High-volume is not
profitable by default; we should rank by PnL per window, not by volume.

## On chain (Polygon)

- A public RPC works without a key: `https://polygon-bor-rpc.publicnode.com`
  answered `eth_getTransactionReceipt` and `eth_getLogs` over 50 blocks.
  Free RPCs usually limit the block range per `getLogs` call; a
  backfill over days would want a paid RPC or Goldsky/Dune.
- A trade's receipt (tx from the API row) shows ExchangeV3 events:
  - `0xd543adfd…` = **OrderFilled**: topics are `orderHash`, `maker`, `taker`
    (the taker's own fill has the exchange as taker), 7 data words (token,
    amounts, fee, builder, metadata).
  - `0x174b3811…`, `0x55bb3cad…`, `0x487a6267…`: OrdersMatched /
    FeeCharged and PositionManager/pUSD transfers.
  
  The maker wallet in that tx (`0x3884…416d`) does not appear in the
  market's API trade list: makers only show on chain.
- Hosted indexes: Goldsky (streams and CryptoHouse SQL), Dune, Allium. The docs
  warn third-party schemas can lag the V2 contracts.

## What to build (when we do)

1. `polysim-wallets` (one module): `leaderboard` (crypto/weather/culture,
   day/week/month, PnL and volume) → wallets; per wallet `trades` +
   `activity` + `user-stats` since a date → gz JSON lines, like polysim-side.
   About 300 requests per 10 s are allowed, so hundreds of wallets fit in minutes.
2. A live poll of `v2/trades?condition=` for the current BTC windows every few
   seconds (one request per market, about 5 markets), written beside our
   recordings. Then "wallet X bought Up at 0.62, 41 s before the close" can be
   lined up with our book and Binance at that moment.
3. Only if makers matter: ExchangeV3 `OrderFilled` logs via RPC for the BTC
   token ids.

Questions to answer with it: which wallets make money on BTC 5m/15m
consistently (PnL per window, not total); when in the window they enter;
at what prices; taker or maker; and whether their entries follow Binance moves
(the lead we measured: books reprice 44-227 ms after Binance).

## Built (17 Dec): `polysim-wallets`

- `polysim-wallets leaderboard` saves the boards in `--boards`
  (`category:time_period:sort_by`, default crypto week/month/day by PnL and
  crypto week by volume).
- `polysim-wallets history --since 2026-11-17` takes the top `--top` wallets of
  each board and saves `user-stats`, `trades`, `activity` and `positions` per
  wallet to `data/wallets/wallets/<wallet>.jsonl.gz` (resumes; rows kept whole).
- `polysim-wallets live` (VPS unit `polysim-wallets`) polls `v2/trades?condition=`
  for every BTC 5m/15m window from 15 min before it opens to 2 min after it
  closes, every 3 s, and writes each trade once with our receive time to
  `data/wallets/live/trades-YYYYMMDD-HH-<start HHMMSS>.jsonl.gz`, beside the market recordings.
- `polysim-wallets report [--since D] [--json f]`: per saved wallet, BTC 5m/15m
  P&L per window from `positions` (sum, mean, t, win rate, ROI on cost) and
  how it trades from `activity` TRADE rows (seconds left at entry, prices,
  buy share, taker share = its tx also in `trades?user=`, which lists taker
  fills only). Maker-only wallets show `trades: 0` with full activity.
- `polysim-wallets scan --since 2026-12-14T22:00` saves every taker trade in
  every BTC 5m/15m window of the span (`data/wallets/scan/`) and a per-wallet
  summary `scan-wallets.csv` (trades, windows, active hours, trades per active
  hour, USD). `history --top 0 --quiet-from data/wallets/scan/scan-wallets.csv`
  then fetches the regular but not high-frequency ones (>= 15 windows,
  <= 20 trades per active hour, >= $300), the pool linie prefers to copy from
  (17 Dec: HFT wallets likely win on infrastructure and latency we lack).
- The report ranks by cash flow per window from activity (`cash_5m`/`cash_15m`),
  which also counts merged legs and redemptions; the positions-based columns
  miss pair traders' merged legs.

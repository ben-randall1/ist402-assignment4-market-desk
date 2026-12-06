# Design and data contract

## Data flow

Yahoo Finance → `yfinance.AsyncWebSocket` → validate/normalize → SQLite transaction
(`revisions` + `receipts`) → source-time projection → versioned five-second candles
→ FastAPI `/ws` snapshots → Vue → Lightweight Charts candlestick and volume series.
The commit precedes browser publication; the journal remains usable after restart.
The server sends snapshots every second; a refreshed UI does not imply fresh source data.

The frontend takes sorted unique candle timestamps and calls `setData`, allowing
corrections to historical candles as well as updates to the current candle. Price and
volume share a time axis. Volume overlays the bottom of the chart on a separate scale.
The interface borrows the familiar instrument/price/OHLC/chart hierarchy of financial
workstations, with added source-age and persistence evidence visible beside the chart.

## SQLite schema (created automatically by Store)

| Table | Key / fields | Purpose |
| --- | --- | --- |
| revisions | integer id; symbol, source_ms, source, version, fingerprint, price, day_volume, raw_json | Distinct normalized payload versions; unique `(symbol,source_ms,fingerprint)` and `(symbol,source_ms,version)` |
| receipts | integer id; revision_id FK, receipt_ms, disposition | Append-only receipt order, including duplicates; links back to original raw provider payload |
| candle_versions | integer id; symbol, start_s, interval_s, version, complete, recorded_ms, candle_json | Persisted materialized revisions, including interval completion; unique `(symbol,start_s,interval_s,version)` |

All timestamps are Unix UTC milliseconds except candle `start_s` / chart `time` in
seconds. `raw_json` is the decoded Yahoo message, not raw network frames. Fingerprints
use normalized symbol/source time/price/day volume; unrelated message fields do not
create a price revision. Source is constant Yahoo Finance WebSocket in this database.
The current candle is the highest materialized version, or the deterministic projection
of the journal. Its JSON includes OHLC, volume, source/receipt times, observation count,
and completion. Materialized candle versions are refreshed by the active dashboard
connection; after a restart they are refreshed when the dashboard reconnects.

## Identity, corrections, and ordering

Yahoo messages in this integration lack an exchange event ID/revision sequence. Infer
observation identity from `(symbol, source_ms)`. A matching normalized fingerprint is a
duplicate: append a receipt pointing to the existing revision but do not count it twice
or roll back a correction. A distinct payload at that identity appends version N+1.
Last distinct version received wins. This is a documented application policy, not proof
of Yahoo correction semantics. A true retraction to an already seen payload is
indistinguishable from a duplicate and therefore does not roll back.

For projection, fold receipts to the latest distinct revision per inferred identity,
then sort by symbol and source time. Bucket source times into half-open five-second
intervals. Open/close follow earliest/latest source time, high/low use extrema, and
volume uses consecutive cumulative-volume deltas with reset/missing/day guards.
An out-of-order quote recomputes its affected historical OHLC and downstream volume.
Completed candles can have additional versions after a late quote or correction.
No empty intervals or missing quotes are invented.

## Replay and time

`/api/candles?through=N` and replay use only receipt IDs at or below N. They never
consult future revisions when folding that prefix. Completion uses the last included
receipt timestamp as a virtual clock; the age label still shows real wall-clock age.
Replay begins at receipt zero and advances a bounded number of receipts every 400ms.
It freezes the final cursor while live ingest continues. This is accelerated recorded
observation playback, not historical backtesting or an exact inter-arrival-time simulation.

## Failure and boundaries

Yahoo exceptions set unavailable status and retry after five seconds. Subscription with
no quotes is waiting; after a prior quote, a 20-second receive gap is stale. Transport
connectivity cannot prove source freshness, so the selected symbol's source age remains
visible independently. The manual disconnect control closes the Yahoo listener, drops
pending callbacks, and shows a labeled demonstration outage. Browser socket failure
shows disconnected, retains the last chart, and reconnects every two seconds.

Bind to 127.0.0.1 and use a single worker. The local WebSocket checks browser Origins.
No provider credentials are used. Revisions and runtime databases contain market quotes,
not account/order data. Part 4.1 had no trading; Part 4.2 adds only the paper simulation described below.

References: [yfinance streaming API](https://ranaroussi.github.io/yfinance/reference/yfinance.websocket.html),
[FastAPI WebSockets](https://fastapi.tiangolo.com/advanced/websockets/),
[Lightweight Charts API](https://tradingview.github.io/lightweight-charts/docs).


## Part 4.2 — indicator and decision contract

`backend/strategy.py` contains an independent batch slice/sum SMA calculation for the
corrected market chart and an incremental rolling-sum `Indicators` for simulation.
SMA(N) is the arithmetic mean of the last N observed closes, with no value until N
closes exist. Defaults are 3/8 five-second bars. Missing intervals are not filled, so
these windows count observed bars rather than guaranteeing 15/40 seconds of coverage.
A side changes only when the short average moves strictly to the other side of the
long average; equality (relative tolerance 1e-12) retains the previous strict side.
The first valid pair sets the initial side without generating an order.

The corrected chart includes provisional current-bar averages/crossovers, labeled with
`?`; those values cannot trade. Recomputing chart indicators after an old revision is
intentional. It can differ from the frozen decision history, which is separately visible.

`simulate` processes immutable receipts in ID order. Its knowledge clock is the maximum
receipt timestamp seen so far (timestamps themselves remain unchanged). A distinct
revision updates an unconsumed bucket; duplicate receipts cannot roll it back. On each
receipt, buckets whose source-time end is <= that clock become eligible, are consumed
in source-time order, and their close/SMAs/decision receipt are frozen. Later arrivals
for a consumed or older bar cannot change past decisions. Completion is evaluated at
receipt boundaries; the final unfinished bar is not force-completed using today's time.
There is no heartbeat-induced final trade and no historical final-bar hindsight.

Orders produced on receipt N wait for a later first-seen quote with source timestamp
>= the decision clock. Execution is processed before new decisions on that later
receipt. Duplicates, revisions and delayed pre-decision prices cannot fill an order.
A newer crossover cancels an unfilled pending order. This deliberately avoids the usual
but invalid shortcut of filling at an already observed next-bar open. It is still a
quote-price execution assumption; Yahoo quotes do not establish tradeable liquidity.

The journal account is a deterministic retrospective fold from the beginning of the
selected receipt prefix, with defaults $10,000, one AAPL share or 0.01 BTC, $1 fee per
fill and 5 bps slippage. It extends as receipts arrive, and rewinds with replay. It is
not a live-submitted order log. Simulation snapshots are cached by symbol and end
receipt; no wall-clock advancement can insert a trade between receipts.

## Accounting and backtests

An upward crossover requests one fixed-size long position; a downward crossover closes
the whole position. Already-long buys and flat sells are rejected. No partial fills,
shorts, leverage, borrowing, or pyramiding are modeled. Insufficient cash including
costs rejects the order. Fill price = quote * (1 + slippage_bps/10000) for buys and
quote * (1 - slippage_bps/10000) for sells. Each actual fill pays the configured fee.

Buy cost basis = quantity * fill price + entry fee; cash decreases by that basis.
Sell proceeds = quantity * fill price - exit fee; realized P&L = proceeds - basis.
Unrealized P&L = position * latest forward-source mark - remaining basis. Equity =
cash + marked position; total P&L = equity - initial cash = realized + unrealized P&L.
The mark follows first-seen quotes with nondecreasing source time, never an old late
revision. Unrealized P&L includes entry fees but no hypothetical exit fee. Internals use
Decimal; API values round to eight decimal places and the UI displays dollars to cents and SMA readouts to six decimals.
There is no forced terminal liquidation. Return is total P&L / initial cash. Maximum
drawdown is the largest peak-to-trough equity decline sampled at selected-symbol receipts.

`POST /api/backtests` validates symbol, 1 <= fast < slow <= 200, cash, quantity, fees,
slippage, and optional nonnegative `through` cursor. It reads one receipt prefix and
uses the same event engine, never final materialized candles. A saved run pins engine
version, parameters, end receipt, decisions, orders, fills, equity curve and metrics.
`GET /api/backtests` lists the latest 20 runs; `GET /api/backtests/{id}` returns the
complete stored result. The UI sends its displayed cursor, including during replay.
New receipts or revisions cannot modify a saved run. Saving a run never appends market
receipts. The regular HTTP/database handlers and ingest execute serially in one event
loop to avoid concurrent transactions on the single SQLite connection.

Added SQLite table (automatic, additive migration; all 4.1 tables preserved):

| Table | Fields | Purpose |
| --- | --- | --- |
| backtest_runs | id PK, created_ms, symbol, through_receipt, result_json | Append-only frozen historical evaluations, including full order/fill/decision/equity histories |

Only backtest results are materialized as account artifacts. The changing journal
account is reconstructed from immutable receipts after restart; it does not silently
rewrite any stored execution. This has coursework-scale memory/throughput limits.

## Verification references and interpretation

- [TradingView Moving Averages](https://www.tradingview.com/support/solutions/43000502589-moving-averages/):
  unweighted close-price SMA and short/long crossover definition. Its published SMA(3)
  example for closes 5,6,7,8,9 produces 6,7,8; the test uses that exact numeric example.
- [pandas window reference](https://pandas.pydata.org/docs/reference/window.html):
  independent `Series.rolling(N,min_periods=N).mean()` oracle across four window pairs.
  Batch/incremental values agree to 1e-8; crossover directions are checked independently,
  including equality, warmup and provisional bars.
- [Playwright web-server setup](https://playwright.dev/docs/test-webserver): a disposable
  offline server isolates repeatable browser tests from the user's runtime database.

Backtests establish the outcome of this receipt sample under explicit assumptions.
They do not recover missing trades, prove price executability, or establish future
profitability. AAPL/BTC selection has universe/survivorship limitations; window/cost
choices can overfit. No out-of-sample validation, slippage calibration, liquidity model,
dividends, splits, interest, taxes or market impact is claimed. Historical timestamps
and sample length remain visible; no synthetic prices replace missing history.

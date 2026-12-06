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
Yahoo needs no provider credentials. Part 4.1 had no trading; Part 4.2 added paper simulation. Part 4.3 uses an optional server-side OpenAI key and stores AI decision/account artifacts in the additive table described below.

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


## Part 4.3 — model boundary and forward paper automation

`backend/ai.py:OpenAIProvider` uses HTTPX with a 25-second timeout and a fixed OpenAI
origin. Responses requests carry `store:false`, a 700-token output cap and no tools.
Decision output is a strict JSON schema: exactly `action` (buy/sell/hold) and a nonblank
explanation (1–1200 characters). Pydantic independently validates the returned JSON.
Refusal, incomplete output, invalid JSON/schema, timeout and HTTP/auth/rate-limit errors
fail closed and appear in the decision journal. No mock provider is enabled in the app.
Tests inject providers or HTTPX transports explicitly.

The frozen context contains instrument/mode/cursor, wall-clock age, provider status,
eight receipt observations with original timestamps, twenty chart bars with completion
flags, twelve frozen completed-bar decisions, journal account and recent fills, and the
separate current AI account/recent orders. Chart bars may include provisional data;
only the last frozen completed-bar signal can authorize the bot. During replay the
journal context is historical, while the AI session account is explicitly current.
The context never includes keys, personal financial records or other workspace files.

`AIDesk` runs one server task and serializes decisions using an asyncio lock. Arming
requires the selected source and receipt to be 0–20 seconds old, a live feed, and a key.
It pins the current cursor/bar and never trades pre-arming history. New receipts first
update the mark and eligible pending executions; newer completed crossovers cancel an
older pending order. The bot evaluates the latest newly completed bar only; it does not
catch up missed historical signals when several bars arrive together. No new data means
no model request. Each completed bar is attempted once; an unavailable provider does not
cause a stale decision retry. The AI may only confirm that bar's crossover or hold.

After awaiting the model, the server rechecks the current frozen decision, live freshness,
arming state and position. Hold, disagreement, missing crossover, stale/superseded context,
flat sells and already-long buys skip. An accepted order records both the original decision
prefix and a **response-time receipt barrier** covering all data received during the call.
It cannot execute until a first-seen observation has a greater receipt ID, source timestamp
at or after the response/receipt knowledge clock, and receipt timestamp at or after that
clock. Duplicates, revisions, delayed quotes and all already known opens cannot fill it.
Orders expire after 30 seconds, cancel on stale source/stop/restart/new crossover, and use
the independently tested 4.2 `Account` fee/slippage/cash checks at execution.

AI account defaults: $10,000, quantity 1 AAPL / 0.01 BTC, $1/fill and 5 bps. Cash, position,
basis, realized/unrealized P&L, equity and fees are shown separately from retrospective SMA
accounting. Orders include check/response barrier, execution receipt/source/receipt time,
price, fee, rejection/cancellation reason and resulting account. No brokerage endpoint exists.

| Additive table | Fields | Contract |
| --- | --- | --- |
| ai_events | id PK, created_ms, symbol, kind, payload_json | Append-only `decision` inputs/responses/check results and `state` projections of control/account/order transitions |

All earlier market receipts, distinct revisions, candle versions and saved backtests are
preserved. Updating a pending order changes the in-memory projection, then appends a new
state event; prior states and decisions remain available in SQLite. On restart the latest
projection restores balances/orders, then a stopped/cancelled projection is appended.
Automation never silently resumes. The UI shows twelve recent decision entries and twenty
recent orders; the database keeps the complete event history. The UI's mode/instrument
switch changes its view, not server arming. An explicit Stop is required to disarm.
This is a single-user, single-worker localhost application, without retention or large-scale
journal guarantees. The 4.2 reference SMA and accounting examples remain unchanged.

## Read-only interaction and live audio

`/api/ai/chat` sends a user question plus the frozen context; no trading tools or automatic
execution path are attached. Each request is independent and labeled with prefix/mode/model.
`/api/ai/vision` additionally receives the actual rendered chart PNG, not a fabricated image
or text-only bar summary. The server verifies PNG format, a 2 MB-scale encoded size cap and
four-million-pixel limit, then returns its SHA-256 with the answer. The browser previews the
image; exact numeric decisions still use frozen indicators rather than image interpretation.
Chat/vision replies use Vue's escaped text rendering. Previous replies are local UI state.

`/api/ai/audio` accepts SDP and a pinned prefix; it posts multipart `sdp` and `session` to
OpenAI `/v1/realtime/calls` with a server-side key. Session instructions include that context,
read-only scope and simulation/uncertainty disclosure; no tools are provided. The browser
uses `getUserMedia`, RTCPeerConnection microphone and remote audio tracks, and a data channel
for transcript/error events. Voice activity detection supports spoken turns. This is a
native real-time speech API integration, not a transcription-plus-TTS substitute. Context
is explicitly frozen at session start. There is a 30-second connection timeout, request
abort, visible error/connection state, and cleanup of tracks, data channel, peer and audio.
Delayed microphone permission results are also cleaned after cancellation. Audio is never
recorded to disk by the application. No key means a visible failure before microphone use.

POST controls reject cross-site Origins, require JSON, and cap the streamed body before
parsing. Trusted hosts and localhost binding reduce unintended browser access. These are
local development boundaries, not public-deployment authentication. Never expose this
server publicly with its provider key. `.env` and runtime SQLite are ignored; `.env.example`
contains empty settings only. No AI endpoint receives private course material.

Official implementation references (checked December 5, 2026):
[Responses](https://developers.openai.com/api/reference/resources/responses/methods/create),
[structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses),
[image inputs](https://developers.openai.com/api/docs/guides/images-vision?api-mode=responses),
[GPT-4.1 mini](https://developers.openai.com/api/docs/models/gpt-4.1-mini), and
[Realtime WebRTC](https://developers.openai.com/api/docs/guides/voice-webrtc).
Provider documentation informed the request shapes; live compatibility remains unverified
without credentials. Passing mocked tests does not establish live model/audio availability.

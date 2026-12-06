# Market Desk — Assignment 4.3 (cumulative 4.1–4.3)

A local Vue + FastAPI + SQLite workstation that records Yahoo Finance WebSocket
observations, forms five-second candlesticks with corresponding observed volume deltas,
and replays the immutable receipt journal. Includes AAPL and BTC-USD, SMA overlays and crossovers, a simulated journal account,
and persisted historical backtests. Part 4.3 adds checked OpenAI decisions, a forward-only paper bot, grounded text, chart vision and WebRTC speech. All orders are simulated; no broker is connected.

## Setup and start

Requires Python 3.11+ and Node 22+. Run from the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --prefix frontend
npm run build --prefix frontend
sh scripts/start.sh
```

Open http://127.0.0.1:8000. One FastAPI process serves the built Vue app and its
WebSocket. SQLite initializes automatically at `data/market.sqlite3`; WAL and foreign
keys are enabled. Stop with Ctrl+C. Restarting retains records. Use `MARKET_DB` to choose
another database. No credentials or API keys are required for this Yahoo connection.
Use one server worker; this coursework application is designed for localhost.

For frontend development, run the backend and `npm run dev --prefix frontend` in
another terminal, then open http://127.0.0.1:5173. Vite proxies `/api` and `/ws`.

## Use

- Choose AAPL or BTC-USD. Five-second bars provide visible candle formation during a short demo.
- The latest interval is provisional. Completion is time-based; late observations can still revise it.
- Source age is actual wall-clock age, including during replay. Source connection status is
  separate from the browser-to-backend connection. A 20-second receipt gap is marked stale.
- **Replay record** reconstructs the recorded prefix in receipt order, accelerated over
  about 40 seconds. Live recording continues; replay freezes its end cursor at launch.
  Switch back with **Live feed**. Replay never writes new observations.
- **Test feed disconnect** closes the upstream subscription and rejects new callbacks.
  The chart and database remain. **Reconnect Yahoo feed** starts a new subscription.
- **Stored view** replaces the Live feed label when the provider is explicitly disabled.
- Pan/zoom the chart or use **Fit chart**. All chart and journal times are UTC.

No prices are generated when the feed is unavailable. A fresh database starts with an
empty chart until Yahoo sends observations. Record during market hours, or use BTC-USD
when it is updating, then replay those recordings later.

For reproducible offline use, a small actual Yahoo recording captured November 12, 2026
is included (not generated prices). Use a separate empty database:

```sh
.venv/bin/python scripts/load_recording.py
MARKET_DB=data/replay.sqlite3 MARKET_OFFLINE=1 sh scripts/start.sh
```

Click **Replay record**. The live provider is labeled disabled/unavailable. Do not run
two backends on port 8000 at the same time. Stop the current server before switching.

## Indicators and simulated accounts

The chart overlays SMA(3) and SMA(8) on five-second **observed** bars. These small
windows make a short recording demonstrable; they are not optimized investment
parameters. Warmup requires the full window. Arrows show corrected chart crossovers;
`?` marks a provisional crossover. Only completed bars can drive the account. An equal
pair retains the last strict side; the first valid pair establishes a side without a trade.

**Journal account** folds the selected symbol's receipt history from $10,000, using
quantity 1 AAPL or 0.01 BTC, $1/fill and 5 bps adverse slippage. It extends with new
receipts in the latest view and reconstructs only the displayed prefix during replay.
This is retrospective paper accounting, not a real brokerage account or evidence that
orders were submitted live. Past decision bars freeze as they first become eligible;
later revisions still update the market chart but cannot rewrite simulated trades.

**Run historical backtest** freezes the currently displayed receipt prefix. Choose the
SMA windows, initial cash, fixed quantity, fee and slippage. Backtest parameters apply to
the saved run; the main chart and journal account remain explicitly labeled SMA 3/8.
Inspect cash, position/cost basis, realized/unrealized P&L, equity, return, drawdown,
orders, fills, and the equity curve. Saved runs can be reopened after refresh or restart.
The run uses the existing recorded observations; it does not fetch a separate historical
price service. The supplied 200-receipt Yahoo sample is sufficient for an offline example.

Execution is long only, without pyramiding or borrowing. Signals cannot fill on the
receipt that produced them. A fill waits for a later first-seen source quote at or after
the decision receipt clock; old delayed quotes, duplicates and revisions cannot fill an
order. Missing bars are not fabricated, final positions are not forcibly liquidated,
and the final candle is not force-completed without another receipt. See the
[design contract](docs/design.md) for the exact accounting and timing rules.

## Verify

```sh
MARKET_OFFLINE=1 .venv/bin/python -m pytest -q
npm run build --prefix frontend
# Stop the regular server first: browser tests require port 8000.
(cd frontend && npx playwright install chromium)
PYTHON="$PWD/.venv/bin/python" npm run test:browser --prefix frontend
```

Tests use synthetic quotes only and cover duplicate/revision identity, out-of-order
OHLC, cumulative volume, interval completion, restart persistence, prefix replay,
WebSocket/API contracts, unavailable status, origin checking, independent pandas SMA
comparisons, batch/incremental parity, crossover ties/warmup, known cash/P&L examples,
receipt-time execution, prefix invariance and persisted backtests. Playwright exercises
the production frontend against a disposable database containing the explicitly recorded
Yahoo sample, with the live provider disabled. GitHub Actions runs Python tests, the
production build, and Chromium browser tests on pushes and pull requests. Live Yahoo availability is verified separately.

Read [design and schema](docs/design.md), [evidence](docs/evidence.md),
[AI disclosure](AI-USE.md), [agent instructions](AGENTS.md), and [submission report](report.md).
SQLite data is intentionally ignored by Git; recorded evidence is curated separately.

Charts use [TradingView Lightweight Charts](https://www.tradingview.com/).
TradingView Lightweight Charts™ Copyright © 2025 TradingView, Inc.
Yahoo access uses the independent [yfinance project](https://ranaroussi.github.io/yfinance/reference/yfinance.websocket.html).

## Limits

Yahoo availability, timing, and data coverage are not guaranteed. This is an observed
quote stream, not an exchange-complete trade tape. Five-second OHLC is calculated from
received quotes. Volume is a nonnegative difference of Yahoo cumulative daily volume,
assigned to the later observation; the first sample, missing baseline, resets and UTC
day changes contribute zero. Gaps cannot be recovered. Crypto volume may be a rolling
measure, so its deltas are only an observation proxy. Zero does not establish no trading.
Revisions have no provider sequence: the last previously unseen payload received for
an inferred identity wins. Same-timestamp distinct real events may be conflated.
The backend recomputes projections from the journal and is intended for coursework-sized
recordings; it has no retention policy or production throughput guarantees.

Part 4.2 limitations: simulated fills assume unlimited liquidity at an observed quote
plus costs; quotes are not executable offers. Recorded history is short and incomplete.
Survivorship/universe selection, parameter overfitting, omitted market impact and gaps
limit interpretation. No return demonstrates future performance. Live AI text/vision and speech have not been verified in this submission because no API key was provided. The application fails visibly without a provider; synthetic/mocked tests are labeled separately. The [Part 4.1](docs/report-4.1.md) and [Part 4.2](docs/report-4.2.md) reports are archived.


## AI decisions, chat, vision and speech

No key is required for market recording, replay, accounting, backtests or offline tests.
For the optional-to-configure but assignment-required **live AI integrations**, copy
`.env.example` to `.env`, set `OPENAI_API_KEY` locally, and restart `sh scripts/start.sh`.
The startup script loads `.env`; it is ignored by Git. Never put a key in Vue or chat.
The defaults are `gpt-4.1-mini` for Responses text/vision and `gpt-realtime-2.1`
for Realtime WebRTC; model access and billing depend on the provider account.

- **Preview AI decision** sends a fixed receipt prefix, recent observations, frozen
  completed-bar SMA values/crossover, chart bars, the journal account/fills and the
  separate current AI paper account. It validates an action and explanation but cannot trade.
- **Start paper bot** requires configured OpenAI and fresh live Yahoo data for the selected
  symbol. It arms at the current receipt, skipping previous history. On each new completed
  bar, the model can confirm its SMA crossover or veto with hold. The server rechecks
  context, feed freshness and position, then queues an order. A future first-seen quote
  after the model response is required to fill it. $1 fee, 5 bps, no shorts/pyramiding.
  Stop cancels pending orders. Restart restores the account but leaves automation stopped.
  Arming is server-side; closing a browser does not stop it. Use **Stop paper bot**.
- **AI decision audit** exposes frozen input, raw textual response, model/response ID,
  validation/skip reason and account after checking. **AI order outcomes** shows future
  execution receipt and resulting account. Both are separate from the 4.2 journal account.
- **Ask workstation** sends the selected prefix and simulated activity for a read-only
  answer. Questions are independent; the UI retains prior replies until symbol/mode change.
- **Interpret chart image** captures the actual Lightweight Charts canvas, adds instrument,
  SMA, source-time, receipt and mode labels, and sends the PNG plus the same context to the
  vision model. It is image input, not a text-only summary. The preview and PNG hash are visible.
- **Start live speech** requests microphone access and negotiates WebRTC with the live
  Realtime API. The backend authenticates SDP signaling; the long-lived key stays server-side.
  Microphone audio goes directly to OpenAI; generated speech plays in the browser. The data
  channel displays transcripts. Context freezes at session start; restart to refresh it.
  Speech has no order tools. Stop, failure, timeout, mode/instrument change and unmount close
  the connection and stop all microphone tracks. Microphone permission and audio playback
  depend on the browser. A configured key is checked before opening the microphone.

Chat/vision/audio never place orders. No fixture response is presented as a live model.
Missing keys, timeouts, HTTP errors, refusals and malformed outputs are visible failures;
there is no generated-price, canned-response or prerecorded-audio fallback. API calls send
market/context data and the typed question, plus chart imagery for vision or microphone
media for speech, to OpenAI. Chat/image/audio data is not stored by this application;
AI decision contexts, responses, account and order state transitions are appended to local
SQLite. `store:false` is used for Responses requests; provider policies still apply.

The six Chromium tests include unavailable AI, mocked chat/vision, mocked speech
negotiation failure and a mocked connected transcript/stop lifecycle. They use an isolated
recording database and explicitly remove any provider key. Python tests inject mock
provider transports; they do not verify a live model or audio conversation. See the
[evidence log](docs/evidence.md) for actual results and outstanding live demonstrations.

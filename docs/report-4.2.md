# Assignment 4.2 — Indicators, Simulated Trading, and Backtesting

**Project:** Market Desk · IST 402 · November 19, 2026
**Repository:** [ben-randall1/ist402-assignment4-market-desk](https://github.com/ben-randall1/ist402-assignment4-market-desk)
**Submitted application commit:** [`40579e242783010bdc13d2ee3e6db540f0dd24c1`](https://github.com/ben-randall1/ist402-assignment4-market-desk/commit/40579e242783010bdc13d2ee3e6db540f0dd24c1) (Part 4.2 application tree; published cumulatively on December 6, 2026).
**Video:** [45-second Part 4.2 demonstration](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/demo-4.2.mp4) · [direct MP4](https://raw.githubusercontent.com/ben-randall1/ist402-assignment4-market-desk/main/docs/evidence/demo-4.2.mp4).

## Completed work

Continued the Part 4.1 local Vue / FastAPI / SQLite workstation. The Yahoo WebSocket,
source/receipt timestamps, append-only receipt/revision journal, candle/volume chart,
recorded replay, provider status, source age, provisional candle labels and failure
controls remain. The [Part 4.1 report](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/report-4.1.md)
is preserved separately.

The chart now overlays SMA(3) and SMA(8) with upward/downward crossover arrows. Readouts
show six decimal places so near-equal averages remain distinguishable. Full-window
warmup is required. Current-bar values and signals are explicitly provisional; `?`
marks a provisional arrow. Small windows make a short recording demonstrable, rather
than representing tuned or recommended investment parameters.

A simulated journal account processes completed-bar SMA crossovers. Its dashboard shows
cash, position and cost basis, realized/unrealized P&L, equity, return, fees, maximum
drawdown, fills and closed trades. Order history includes side, decision/execution
receipts, fill price, quantity, fee, realized result and rejection/cancellation reasons.
The journal account starts retrospectively at the selected recording's beginning and
extends with new receipts; it reconstructs the recorded prefix during replay. It is
clearly paper simulation, not an account that submitted live orders.

The historical backtest control freezes the displayed receipt prefix with configurable
SMA lengths, cash, quantity, fees and slippage. It evaluates decisions as observations
arrived, and saves parameters, engine version, cursor, decisions, orders/fills, equity
curve and performance in SQLite. Saved results reopen after refresh or restart and
cannot change when more market data arrives. Backtesting uses the existing historical
receipt journal, including the supplied actual Yahoo recording; no separate historical
price download or generated market history is claimed.

## Design and execution assumptions

- **Decision-time information:** consume receipts in ID order. A bar becomes eligible
  on the first received update whose knowledge clock reaches its end. Its close and
  resulting decision freeze then. A late correction still updates the market chart
  and journal, but cannot rewrite a past simulated decision. The UI exposes both the
  recalculated chart and frozen decision history, which can therefore differ.
- **No same-receipt or historical-open fills:** an order waits for a later first-seen
  quote whose source timestamp is at or after the decision clock. Duplicate, revised,
  and delayed pre-decision quotes cannot fill it. Receipt references make this inspectable.
- **Signals and unfinished bars:** SMAs count observed five-second bars; missing bars
  are not fabricated. The first valid pair establishes the side without trading;
  ties retain the last strict side. Only side-to-side changes create orders. Completion
  is evaluated at receipts; the final unfinished bar is not force-completed at run end.
- **Execution:** long only; one fixed-size position; no borrowing, shorting, pyramiding
  or partial fills. Already-long buys, flat sells and unaffordable buys are rejected.
  A newer crossover cancels an unfilled pending order. Default cash is $10,000,
  quantity 1 AAPL (0.01 BTC in the journal account), $1 per fill, and 5 bps adverse
  slippage. Buy prices increase by slippage; sell prices decrease. No broker is connected.
- **Accounting:** buy basis includes the entry fee. Realized P&L is net sale proceeds
  less basis; unrealized P&L is the forward-source marked position less remaining basis.
  Equity equals cash plus position value; total P&L equals realized plus unrealized P&L.
  Unrealized results exclude a hypothetical exit fee. Decimal arithmetic is used
  internally. There is no forced final liquidation. Drawdown samples equity at receipts.

## Verification and results

- **25 Python tests passed** using `MARKET_OFFLINE=1 .venv/bin/python -m pytest -q`.
  Synthetic fixtures cover the original storage/replay contracts, SMA warmup/ties,
  batch versus incremental calculation, accounting/rejections, provisional candles,
  symbol isolation, receipt-time execution, prefix invariance under future data, late
  revisions, and immutable backtest persistence after SQLite reopen.
- **Trusted references:** the published [TradingView SMA example](https://www.tradingview.com/support/solutions/43000502589-moving-averages/)
  for closes 5,6,7,8,9 yields SMA(3) values 6,7,8. Four window pairs are also checked
  against independent [pandas rolling means](https://pandas.pydata.org/docs/reference/window.html)
  to 1e-8. Crossover directions are checked with strict-side comparisons and explicit
  equality/warmup examples. These checks establish calculation correctness, not profitability.
- **Known accounting example:** $1,000 cash, quantity 2, $1/fill and 100 bps slippage;
  buy on quote $100 fills at $101, leaving $797 cash and $203 basis. A $110 mark gives
  $1,017 equity and $17 unrealized P&L. Sell on quote $110 fills at $108.90, producing
  $13.80 realized P&L, $1,013.80 final cash/equity, zero position and $2 total fees.
- **Production build passed. Two Chromium browser tests passed.** Retained tests cover
  chart/canvas and SMA labels, provider unavailable, receipt replay, account display,
  running/reopening saved backtests, order history, parameter rejection, instrument
  switching, browser errors and a 390px layout without horizontal page overflow.
  Browser tests use a disposable database seeded with the labeled actual recording,
  with the live provider disabled; they do not establish live connectivity.
- **Historical recorded example:** 200 original Yahoo receipts from November 12,
  2026; AAPL; 33 decision bars; five crossover orders, one flat-sell rejection, four
  fills and two round trips. With the defaults, final cash/equity is **$9,995.30906**,
  realized P&L **−$4.69094**, zero remaining position, $4 fees and −0.0469094% return.
  With fees/slippage set to zero, the same sample yields +$0.02. This demonstrates
  sensitivity to costs, not evidence of a robust profitable strategy.
- **Actual live recheck on November 19:** the browser received new Yahoo quotes with
  source age visible. At a database checkpoint, all 2,966 original receipts remained
  and 60 new revisions/receipts had arrived (50 AAPL, 10 BTC-USD), totaling 3,026.
  SQLite integrity checking returned `ok`. A deliberate source disconnect showed
  unavailable status and retained data; reconnection was exercised. This is separate
  from the recorded sample used for backtesting and the video.
- **GitHub Actions and clean checkout:** final publication verification is recorded
  below after the application commit is created. No unverified CI success is claimed here.

The existing Starlette/httpx TestClient deprecation warning remains; it does not fail
checks. Test/build/browser logs and the exact recorded result are linked below.

## Failure and revised approach

During the change to serialize database handlers on the server event loop, a broad
edit accidentally made the synchronous `Feed.status` helper asynchronous. The API test
failed with `TypeError: 'coroutine' object is not a mapping`, and the browser server
could not publish snapshots. Inspection identified the unintended helper edit; it was
restored to a synchronous method while the HTTP handlers remained async. All 25 Python
checks and the two browser checks subsequently passed. This is recorded in the curated
evidence log instead of hiding the failed attempt.

Visual inspection also showed that two-decimal SMA readouts could display a crossover
pair as if tied. The indicator readouts now show six decimals; prices/P&L remain in
cents. The relevant generated code is `backend/strategy.py:simulate`, where each
receipt first executes an older pending order, then updates unconsumed buckets and
freezes eligible closes. Prefix-invariance tests verify that future receipts cannot
change earlier decisions/fills. The video's caption identifies this design decision.

## Remaining limitations and interpretation

The sample is short, quote-based and incomplete. Observed five-second candles are not
exchange-complete trade bars; volume remains a cumulative-volume delta proxy. Yahoo
provides no exchange event/revision ID here: inferred symbol/time identities can conflate
real events, and correction intent is uncertain. Original timestamps and revisions stay
preserved. Large recording gaps are visible and are not filled; SMA windows count
observed bars across those gaps, not a guaranteed continuous time span.

Simulated execution assumes liquidity at a later observed quote plus fixed costs;
there is no order book, calibrated latency, spread/market-impact model or real fill
confirmation. Selected instruments introduce universe/survivorship limits; parameter
choices can overfit. No out-of-sample validation, dividends, splits, interest or taxes
are modeled. Historical returns do not establish future performance. The implementation
is for a single-worker local coursework session, with no production throughput claim.
AI decisions, chatbot, vision and live audio are reserved for Part 4.3.

## Supporting documents and evidence

- [README and reproducible startup](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/README.md)
- [Design, schema, timing and accounting contract](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/design.md)
- [Agent instructions](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/AGENTS.md)
- [AI/tool/model disclosure](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/AI-USE.md)
- [Curated evidence and revisions](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence.md)
- [Backtest result and input hash](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/backtest-4.2.json)
- [Dashboard](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/dashboard-4.2.jpg) · [backtest](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/backtest-dashboard-4.2.jpg) · [replay](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/replay-4.2.jpg)
- [Actual live recheck](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/live-check-4.2.json) · [live screen](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/live-4.2.jpg) · [deliberate outage](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/unavailable-4.2.jpg)
- [Python checks](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/tests-4.2.txt) · [build](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/build-4.2.txt) · [browser checks](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/browser-tests-4.2.txt) · [video metadata](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/video-4.2.txt)

The video is 45.00 seconds, H.264, 1280×832 at 10 fps. It uses actual browser captures
sampled once per second in selected shots, with explanatory captions and no audio.
It shows the labeled stored sample, chart/SMAs/crossovers and volume, advancing replay,
frozen backtest/account results, equity, order/fill records and decision-time history.
It does not claim that recorded prices were live on the video capture date.

AI-assisted work is disclosed in AI-USE.md. The student should review the implementation
and be prepared to explain the receipt-to-signal-to-fill-to-account path. Canvas accepts
only this `report.md`; source and evidence remain in GitHub.

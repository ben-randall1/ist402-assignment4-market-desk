# Assignment 4.3 — AI-Assisted Automated Trading and Interaction

**Project:** Market Desk · IST 402 · December 5–6, 2026

**Repository:** [ben-randall1/ist402-assignment4-market-desk](https://github.com/ben-randall1/ist402-assignment4-market-desk)

**Submitted application commit:** [`1cf2718e817ee3326912eae038a639c5bcc3cdc0`](https://github.com/ben-randall1/ist402-assignment4-market-desk/commit/1cf2718e817ee3326912eae038a639c5bcc3cdc0). This published application tree matches the clean-checkout-tested local tree; subsequent report/evidence updates do not change the application.

**Video:** [45-second combined demonstration/process video](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/1cf2718e817ee3326912eae038a639c5bcc3cdc0/docs/evidence/demo-4.3.mp4) · [direct MP4](https://raw.githubusercontent.com/ben-randall1/ist402-assignment4-market-desk/1cf2718e817ee3326912eae038a639c5bcc3cdc0/docs/evidence/demo-4.3.mp4).

## Submission status and remaining requirement

The cumulative application implements the decision API, automatic paper bot, grounded
text questions, actual chart-image vision input, and two-way Realtime WebRTC speech
integration. **Live OpenAI text/vision responses and a real two-way audio conversation
were not verified or demonstrated because no API key was provided.** The student chose
implementation with live verification reported as unavailable. These required live
demonstrations remain unmet. Mocked tests are not substitutes for that evidence.

The video shows the working recorded-data workstation and visible missing-key failures;
it does not show a successful live model or speech session. No provider availability,
model interpretation quality, real microphone/speaker performance or real WebRTC connection
is claimed. No new live Yahoo observation is claimed for this offline capture; earlier
live observations are documented separately in the cumulative evidence log.

## Completed implementation

The local Vue/FastAPI/SQLite application retains Yahoo ingest, append-only observation
revisions and receipts, original source/receipt timestamps, candles and corresponding
observed volume, source age/status, provisional labels and receipt-order replay. Two
independent SMA implementations, crossover rules, paper accounting, receipt-time backtests
and the known numerical examples from 4.2 remain. Everything stays simulated; there is no
broker, account credential collection or real-order endpoint.

`POST /api/ai/decision` freezes a receipt prefix and asks the configured model for
buy/sell/hold plus an explanation. Its context includes recent source/receipt observations,
mode, age and provider status, chart bars with completion flags, frozen completed-bar SMA
values/crossover, journal account/fills and the separate current AI paper account/orders.
The strict JSON response is independently validated. Raw textual response, model/response
ID, frozen context, validation/skip reason and resulting account are recorded for review.
Previews cannot trade. Invalid, refused, incomplete or unavailable responses fail closed.

The automatic bot arms at the current receipt and starts with a separate $10,000 simulated
account, quantity 1 AAPL or 0.01 BTC, $1 fee/fill and 5 bps adverse slippage. On a new completed
bar the AI may confirm that bar's SMA(3/8) crossover or veto with hold. The server rechecks
freshness, unchanged completed-bar context, arming and position before queueing. Disagreement,
no crossover, stale/superseded context, flat sells and already-long buys skip. Insufficient
cash rejects at execution. The UI exposes the explanation, action/skip, order outcome,
fees, position, basis, realized/unrealized P&L, cash and equity.

A response-time receipt barrier includes observations arriving while the model is answering.
A queued order waits for a later first-seen quote whose source and receipt times are at or
after that knowledge clock. It cannot fill on its decision receipt, at an already known
historical open, or from duplicates/revisions/delayed pre-decision quotes. Newer crossovers,
stop, restart, source failure and 30-second expiry cancel pending orders. The bot attempts
the latest new completed bar once, skips missed older signals and does not retry stale
provider decisions. Corrected chart bars cannot rewrite frozen SMA decisions or old fills.

The read-only chatbot receives the selected prefix and simulated activity. Chart vision
also receives a validated PNG captured from the actual rendered Lightweight Charts canvas,
with instrument, source time, receipt, SMA and mode labels. The UI previews it and shows its
SHA-256; this is image input rather than a text-only chart summary. Each question is
independent. Text/vision responses have no trading tools.

Live speech uses microphone and remote audio tracks through RTCPeerConnection and OpenAI's
Realtime API, with server-authenticated SDP negotiation, voice activity detection and a
transcript/error data channel. Session context freezes at startup and has no order tools.
Stop, error, timeout, instrument/mode change and component removal release the microphone,
peer, data channel and playback. A missing key fails before microphone access. This is an
implemented native live-speech path, but it has only mocked/failure verification here.

## Verification and process

- **43 Python tests passed** with `MARKET_OFFLINE=1 .venv/bin/python -m pytest -q`.
  Tests retain the pandas SMA oracle and known accounting examples, and add synthetic/
  mocked model decisions, invalid schemas, refusals/incomplete responses, timeout/HTTP
  failures, SMA vetoes, stale/superseded context, stop during response, response-time
  barriers, future-quote fills, costs, expiry, persistence, PNG validation and audio errors.
- **Production build passed** with `npm run build --prefix frontend`.
- **Six Chromium browser tests passed**, including chart/replay/backtest persistence,
  unavailable AI controls, a real rendered PNG with mocked vision response, mocked chat,
  mocked audio negotiation failure/track cleanup and mocked connected transcript/Stop.
  Replies and speech remain across multiple WebSocket refreshes; 390px layout is checked.
- **Manual running-browser inspection** verified chart/volume/SMAs, replay start/completion,
  backtest/equity/fills, persistent unavailable decisions, refusal to arm without fresh
  services, PNG capture and audio failure without opening a microphone. The source was
  deliberately disabled with the original labeled 200-receipt recording loaded.
- **Clean checkout/publication:** A fresh Git checkout installed the pinned Python requirements in a new virtual environment and the frontend lockfile with `npm ci`. All 43 Python tests, the production build and all six Chromium checks passed there. [Clean-checkout results](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/clean-checkout-4.3.json). [GitHub Actions run 47680687559](https://github.com/ben-randall1/ist402-assignment4-market-desk/actions/runs/47680687559) passed the Python, build and Chromium steps on the published application commit. An anonymous public clone matches the tested tree, and the public MP4 returned HTTP 200 with bytes identical to the local verified video. [Publication checks](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/publication-4.3.json).

A synthetic end-to-end example records market receipts → completed upward SMA crossover →
checked mock buy → pending order → future quote → simulated fill/account. At quote $20,
5 bps and a $1 fee, fill price is $20.01, cash $9,978.99, position 1 and fees $1. The evidence
file is prominently labeled synthetic prices and a mocked model. The actual recorded Yahoo
backtest remains separate: four fills, two round trips and approximately −$4.69 after costs.

One real revised approach came from manual inspection after the first fast browser tests
passed: `AIPanel.vue` watched a newly allocated array, so every WebSocket snapshot cleared
responses and could stop speech. Watching symbol and mode through separate getters fixed
it. Browser tests now span two snapshot refreshes for the decision result, mocked replies
and mocked speech. The evidence log connects this failure, observed behavior, generated
code, revision and successful checks. Earlier setup failures included restricted localhost
binding and a missing Chromium build; those were resolved before the final test run.

## Documents, evidence and limitations

- [README/startup and optional local provider configuration](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/README.md)
- [Design, schema, timing, information sent and response checks](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/design.md)
- [Curated process/evidence log](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence.md) · [AI/tool/model disclosure](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/AI-USE.md) · [agent instructions](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/AGENTS.md)
- [Python results](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/tests-4.3.txt) · [build](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/build-4.3.txt) · [browser results](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/browser-tests-4.3.txt)
- [Synthetic checked-decision/fill trace](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/ai-synthetic-4.3.json)
- [Dashboard](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/dashboard-4.3.jpg) · [backtest](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/backtest-4.3.jpg) · [model failure](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/decision-unavailable-4.3.jpg) · [vision/audio failure](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/vision-audio-unavailable-4.3.jpg)
- [Video metadata](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/evidence/video-4.3.json) · [previous 4.2 report](https://github.com/ben-randall1/ist402-assignment4-market-desk/blob/main/docs/report-4.2.md)

The 45-second video contains cropped actual browser screenshots held with captions,
including replay start/completion and one code/verification decision. It is an edited
demonstration/process screencast, not uninterrupted screen capture. Metadata: H.264,
1280×832, 10 fps, 450 decoded frames, no audio. It explicitly discloses the missing live
model/audio demonstration. No separate process recording is claimed.

Yahoo has no exchange event ID here: inferred symbol/time identity can conflate real
observations, and the recorded stream has gaps. Volume deltas are an observation proxy,
not complete traded volume. Simulated prices assume liquidity; no order book, market
impact, calibrated latency, splits/dividends, taxes or out-of-sample validation is modeled.
The selected universe and short history limit conclusions. No return establishes future
performance. LLM explanations may be wrong; server checks constrain actions but do not
establish investment quality. This is a single-worker localhost project without production
authentication, throughput or retention guarantees. API model access, billing and actual
WebRTC compatibility remain unverified. Student code review and the separate in-class
presentation are not established by this submission.

Only this `report.md` is submitted to Canvas; source, documents and evidence stay in GitHub.

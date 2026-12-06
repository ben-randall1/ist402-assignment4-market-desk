# Curated evidence log — Assignment 4.1

Recorded November 12, 2026. This is selected development evidence, not a full chat export.
No credentials or private Canvas content are included in the repository.

## 1. Required scope → implementation

- Instruction excerpt: “read assignment 4.1 and complete the necessary steps.” The agent
  read the Part 4.1 page and Assignment 4 overview in the authenticated course browser.
- Decision: use the required local Vue / FastAPI / SQLite stack. Implement live Yahoo
  WebSocket ingest, five-second OHLC, corresponding observed volume, and an audit trail.
- Generated files: [backend/main.py](../backend/main.py), [backend/store.py](../backend/store.py),
  [App.vue](../frontend/src/App.vue), [design/schema](design.md).
- Observation: the running Vue page displayed AAPL prices supplied by Yahoo, source age
  around 1–4 seconds, changing OHLC, volume bars, and increasing persistent receipt counts.
- Uncertainty: feed timing/coverage is provider-dependent; these are observed quotes,
  not exchange-complete bars. Same-timestamp messages are inferred revisions.

## 2. Dependency download failure → network-enabled setup

- Question: can the empty workspace build and run the required dependencies?
- First result: pip/npm could not resolve registry hostnames inside the restricted
  network environment. This was a setup failure, not a Yahoo market outage.
- Decision: rerun dependency installation with approved network access; isolate Python
  dependencies in `.venv`, keep npm dependencies local, and lock resolved versions.
- Verification: [production build output](evidence/build.txt) succeeds. No credentials
  were introduced. [requirements.txt](../requirements.txt) and the npm lockfile preserve versions.

## 3. Identity and replay → automated checks

- Instruction excerpt: preserve observation identity, timestamps, revisions, and completion;
  explain and test duplicates, revised observations, and out-of-order observations.
- Generated code: `project` in [store.py](../backend/store.py) first folds receipt prefixes
  to latest distinct revisions, then sorts by source time before forming OHLC. A previously
  seen fingerprint is a duplicate receipt, so it cannot undo a newer distinct revision.
- Verification: [10 passing tests](evidence/tests.txt). Tests cover duplicate/revised/old
  duplicate sequences; receipt-prefix replay; late OHLC and volume; missing/reset volume;
  completion revisions; database reopen; malformed quotes; WebSocket/API flow; an unavailable
  feed; and rejected cross-site browser Origins. Test prices are synthetic fixtures.
- Decision: keep receipt order separate from candle source-time order, and disclose the
  inferred-identity and repeated-payload/retraction ambiguity instead of claiming provider IDs.
- Limitation: local tests do not establish Yahoo uptime or exact exchange correctness.

## 4. Live Yahoo → database → browser

- Live session began around 13:00 Eastern (18:00 UTC), November 12, 2026.
- [Live dashboard screenshot](evidence/live-dashboard.png) shows real Yahoo data,
  the chart, source/receipt times, SQLite totals, and revision journal.
- A direct SQLite check returned `integrity_check=ok`, 346 receipts and 346 distinct
  payload versions: 288 AAPL versions and 58 BTC-USD versions at that checkpoint.
  Source timestamps span 18:00:42–18:05:39 UTC; [database summary](evidence/live-database-check.json)
  preserves the exact range. Counts continued increasing during subsequent recording.
- [200 actual Yahoo receipts](evidence/yahoo-recording.jsonl) were exported with original
  decoded messages and receipt timestamps for reproducible offline replay. The loader
  successfully imported all 200 into a separate empty SQLite database.
- Uncertainty: observed cumulative volume deltas do not reconstruct gaps or prove full
  interval exchange volume. BTC-USD cumulative/rolling volume has additional limitations.

## 5. Video framing failure → revised capture

- First attempt: 50 sampled viewport frames. Clicking a control scrolled the browser,
  hiding the source-unavailable banner from the frame. This was unsuitable evidence.
- Decision: discard that video attempt and capture the complete application page at
  one observed frame per second. Add explanatory captions, then encode those frames
  as a 45-second MP4. Repeated frames make the output 10 fps; no prices are generated.
- Final evidence: [45-second demonstration video](evidence/demo.mp4), [replay screenshot](evidence/replay-dashboard.png),
  [unavailable-feed screenshot](evidence/unavailable-dashboard.png).
- The final video shows live AAPL candles/volume (0–10s), accelerated receipt-prefix
  replay (10–28s), return to live (28–32s), and a deliberate source disconnect (32–45s).
  Captions identify the no-future-revisions design decision. There is no narration/audio.
- Verified media metadata: H.264, 1280×1532, 45.00 seconds, 10 fps. The source was restored
  after recording. The deliberate disconnect is distinguished from an organic Yahoo failure.

## 6. Publication and reproducibility

- User authorized creating a new public repository. GitHub browser creation succeeded at
  [ben-randall1/ist402-assignment4-market-desk](https://github.com/ben-randall1/ist402-assignment4-market-desk).
- Source, docs, tests, selected screenshots, recorded quotes, and video are kept in GitHub;
  local databases, dependencies, credentials, and course pages are excluded.
- Final publication/clean-checkout verification is recorded in the submission report.
- Published application commit: `5f21e81596e126803edc353465747751f2452db2`.
  A fresh clone installed frontend packages with `npm ci` and produced a successful
  build; all 10 tests passed when run from its repository root using the existing
  locked Python environment. The 200-receipt loader also succeeded in that clone.
- The first clean-clone test invocation accidentally ran from the parent directory and
  failed to import `backend`. Running the documented command from the repository root
  resolved it; no application code change was needed.
- [GitHub Actions run 43277573602](https://github.com/ben-randall1/ist402-assignment4-market-desk/actions/runs/43277573602)
  completed successfully with independent dependency installation, tests, and build.
- The direct public MP4 URL returned HTTP 200. After a backend restart, the browser
  displayed stored historical bars plus new live Yahoo observations and 839 receipts
  at the verification checkpoint. This supports persistence across a real process restart.

## Part 4.2 — November 19, 2026

### Intended change and scope

- User instruction: “complete 4.2 … reference back to 4.1 as necessary.” Read the
  authenticated requirements and cumulative overview, without storing course pages
  or private course content in Git. Kept the Vue/FastAPI/SQLite architecture and
  original append-only market tables. Added no AI decision service or audio.
- Resulting implementation: `backend/strategy.py`, additive `backtest_runs` table and
  API, `StrategyPanel.vue`, SMA lines/markers in `App.vue`, Python/reference tests,
  Chromium tests and push/PR CI. Archived the prior report as `docs/report-4.1.md`.

### Calculations, accounting, and historical knowledge

- Decision: corrected chart indicators can be provisional; strategy bars freeze as
  known at eligible receipts. Pending orders need a later first-seen quote whose
  source time is >= decision clock. No same-receipt or hindsight next-open execution.
  `simulate` records decision/execution receipt IDs and excluded late observations.
- Verification: [25 passing Python checks](evidence/tests-4.2.txt). Synthetic fixtures
  cover storage, API, warmup/equality, reference SMA, batch/incremental agreement,
  accounting, prefix invariance, provisional bars and late data. These checks do not
  establish live-provider availability. TradingView's numeric SMA example and pandas
  rolling means are independent references; four window pairs agree within 1e-8.
- Known cash example: $1,000, quantity 2, $1/fill, 100 bps; buy quote 100 -> fill 101,
  cash 797/basis 203; mark 110 -> equity 1,017/unrealized 17; sell quote 110 -> fill
  108.90, net realized 13.80, final cash/equity 1,013.80 and fees 2.
- Actual **recorded** data: the same 200 original Yahoo receipts from November 12,
  not newly generated or live data. [Result and input SHA-256](evidence/backtest-4.2.json):
  33 decision bars, 5 orders, 4 fills, 2 round trips, $9,995.30906 final equity,
  −$4.69094 P&L with $4 fees and 5 bps slippage. Zero-cost comparison yields +$0.02.
  Decision: show the loss and costs; do not tune parameters to manufacture a gain.
  Uncertainty: this short quote sample cannot establish profitable future behavior.

### Failed/revised implementation and verification attempts

- A broad edit intended to keep database handlers on the single event loop also
  changed `Feed.status` to async. The API test failed with
  `TypeError: 'coroutine' object is not a mapping`; browser snapshots also failed.
  Inspection found the unintended helper edit. Restored that helper to synchronous;
  retained async HTTP handlers. The final Python/build/browser checks passed.
  Relevant generated code: `backend/main.py:Feed.status` and `snapshot`.
- Initial late-revision test incorrectly expected no additional completed bar after
  time advanced on a later receipt. Earlier decisions were correctly unchanged;
  the final previously unfinished bar had legitimately become eligible. Revised the
  assertion to preserve the old prefix while allowing that later close.
- Dependency downloads initially failed under restricted DNS; official npm/Playwright
  downloads succeeded with network access. Browser-server startup initially failed
  because the Python path contained a space; shell quoting corrected the harness.
  Localhost binding also required the execution environment's network permission.
- An initial browser assertion compared rendered `innerText` to `textContent` and
  failed only on layout newlines. The account numbers were identical. Changed it to
  compare `textContent` consistently; retained the reload/persistence check.
- Visual inspection found near-equal SMA values rounded identically at two decimals.
  Revised indicator readouts to six decimals. This changes presentation, not signals.
  Final captures and builds include the correction. The video caption identifies
  `backend/strategy.py:simulate` and the completed-bar/later-quote design decision.

### Browser, live-provider, and video evidence

- [Two Chromium tests passed](evidence/browser-tests-4.2.txt) against the built Vue app
  and an isolated SQLite database seeded with the labeled recording. They cover
  chart/SMA display, source unavailable, replay progress, account/trade display,
  persisted backtest reload, invalid parameters, instrument switching, JavaScript
  errors and a 390px viewport without page overflow. [Production build](evidence/build-4.2.txt)
  passed. These are offline integration checks, not live-provider observations.
- Manual running-browser inspection confirmed candles, volume, two SMA lines and
  crossover arrows, source age/unavailable labels, replay and account/equity/decision
  history: [dashboard](evidence/dashboard-4.2.jpg), [backtest](evidence/backtest-dashboard-4.2.jpg),
  [replay](evidence/replay-4.2.jpg), [account viewport](evidence/account-results-4.2.jpg).
- Separate **actual live** recheck: Yahoo delivered new data on November 19. All 2,966
  pre-existing receipts were retained; at the [checkpoint](evidence/live-check-4.2.json),
  60 new revisions/receipts (50 AAPL, 10 BTC) brought the count to 3,026. SQLite integrity
  was `ok`. [Live browser](evidence/live-4.2.jpg) showed new source times and data age.
  A [deliberate disconnect](evidence/unavailable-4.2.jpg) retained chart and records;
  reconnect was exercised. This is not evidence of a natural Yahoo outage.
- [45-second video](evidence/demo-4.2.mp4): actual browser screenshots sampled at one
  frame per second in selected shots; repeated to 10 fps with captions below the
  footage. [Verified metadata](evidence/video-4.2.txt): H.264, 1280×832, 45.00 seconds,
  no audio. Captures show labeled recording/source-unavailable (0–6s), candles/volume
  and SMA crossovers (6–10s), advancing recorded replay (10–20s), frozen backtest and
  account (20–30s), equity/fills (30–40s), frozen decision history/design caption
  (40–45s). Selected beginning/end shots were recaptured after the precision change;
  this is an edited demonstration, not an uninterrupted desktop recording.
- Publication, clean-checkout, public-video access and Actions results are appended
  after verification. Canvas upload is a separate final submission action.

## Part 4.3 — December 5, 2026

### Intent, scope and honest provider boundary

- User requested completion and submission of 4.3. Read the authenticated assignment and
  cumulative overview. Added no private course pages to Git. User explicitly selected
  “Implement it and report live verification as unavailable” rather than configuring a key.
- Implemented checked model decisions, forward-only automatic paper execution, grounded
  text questions, real rendered-chart image input, and native Realtime WebRTC signaling,
  microphone/remote audio tracks, transcripts, visible errors and cleanup.
- Relevant generated files: `backend/ai.py`, `backend/main.py`, `frontend/src/AIPanel.vue`,
  chart capture in `App.vue`, `tests/test_ai.py`, `frontend/tests/workstation.spec.js`.
- No live OpenAI request or two-way speech conversation was verified. Missing-key browser
  observations are actual application failures, not evidence of a natural provider outage.
  Mocked tests establish the local contracts only. The required live model/audio
  demonstrations remain unmet; report and video disclose this limitation.

### Information, decisions and outcomes

- Decision: retain 4.1 receipt/revision tables and 4.2 independent SMA/account references.
  Create a separate forward AI account and append-only `ai_events` audit. Previews are
  read-only; arming starts at the current cursor and never trades historical crossovers.
- The model receives observations/timestamps, mode/age/status, chart bars, frozen indicators,
  and simulated account/fill/order context. Only a checked action matching the latest
  completed-bar crossover can queue an order. Hold, disagreement, invalid/refused output,
  stale/superseded context and invalid position skip without a fill.
- Important design: the response-time receipt barrier covers quotes arriving during the
  model call. Only a future first-seen quote after that barrier and knowledge clock may
  execute. Old opens, duplicates, revisions and pre-decision delayed prices are excluded.
  Stop/restart/source failure/expiry and newer crossovers cancel pending orders.
- Evidence: `tests/test_ai.py` exercises this path with explicitly synthetic prices and
  mocked providers/transports. $20 quote + 5bps + $1 fee => $20.01 simulated fill,
  $9,978.99 cash, position 1 and $1 fees. This is not a live market or model outcome.

### Failed/revised approaches and resulting checks

- Initial synthetic bot fixture crossed on the current unfinished bar, so no order was
  correctly queued. Inspected independent `Indicators` values, adjusted the synthetic
  close sequence so the crossover was completed at the target receipt, and retained the
  engine's completion rule. A multipart test also needed to account for JSON escaping
  inside the audio session instructions. These were fixture/assertion corrections.
- Browser startup first failed on localhost sandbox binding, then on a missing Chromium
  build. Local networking permission and the official Playwright browser download resolved
  setup. An old `.account-grid` assertion became ambiguous after adding a separate AI
  account; scoped it to the existing backtest result. No account calculation was changed.
- Manual browser inspection caught a real frontend defect after the first fast tests
  passed: a getter returning `[symbol, packet.mode]` created a new array on every packet,
  clearing replies and stopping speech each second. `AIPanel.vue` now watches two separate
  getters. Added checks crossing two real WebSocket refreshes for the decision result,
  mocked chat/vision replies and mocked connected speech. The revised suite passed.
  Decision: visual inspection supplements fast automation; retain the persistence checks.

### Verification and running-browser evidence

- [43 Python tests](evidence/tests-4.3.txt) pass using the required offline command.
  The 4.2 reference SMA, receipt-invariance and known-accounting tests remain. New checks
  cover invalid JSON/action/schema, timeout/auth/rate-limit/server/refusal/incomplete
  responses, context pinning, hold/disagreement, stop during response, superseded/stale
  data, quotes arriving during response, fees, restart, image validation and audio errors.
- [Production build](evidence/build-4.3.txt) succeeds. [Six Chromium tests](evidence/browser-tests-4.3.txt)
  pass against a disposable SQLite database containing the original 200-receipt Yahoo
  recording. The harness removes any OpenAI key and disables live Yahoo. Browser tests
  cover the chart, replay, backtest persistence, unavailable controls, actual PNG capture,
  mocked chat/vision and mocked audio negotiation failure/connected transcript/Stop cleanup,
  state across refreshes and 390px layout. No synthetic response is claimed as live.
- The missing-key browser path shows unavailable decisions, refusal to arm automation,
  unavailable text/vision responses and an audio failure before opening a microphone.
  The separate AI account remains $10,000 and flat. Exact screenshots/video are linked
  after final capture. Prior 4.1/4.2 live Yahoo observations are historical evidence only;
  no new live Yahoo availability claim is made for this offline demonstration.
- One existing Starlette/httpx test-client deprecation warning remains; it does not fail
  the 43 tests. No live model/image interpretation quality, account-specific model access,
  real microphone/speaker quality or real WebRTC connectivity is established by these tests.

### Captures and video

- Final running-browser captures: [dashboard](evidence/dashboard-4.3.jpg),
  [replay start](evidence/replay-4.3.jpg), [replay completion](evidence/replay-progress-4.3.jpg),
  [saved backtest](evidence/backtest-4.3.jpg), [unavailable checked decision](evidence/decision-unavailable-4.3.jpg),
  and [rendered vision PNG / audio unavailable](evidence/vision-audio-unavailable-4.3.jpg).
  Decision results remained after subsequent snapshots following the watcher fix.
- [Synthetic-only full decision/fill trace](evidence/ai-synthetic-4.3.json) preserves the
  checked mock response, frozen market/indicator/account context, response barrier,
  pending state, later quote, simulated fill and resulting balances. The file explicitly
  labels synthetic prices and a mocked model; none of it is live-provider evidence.
- [45-second edited demonstration/process video](evidence/demo-4.3.mp4) was created by
  `scripts/build_demo.py` from these actual browser captures. It crops readable regions,
  holds selected screenshots and adds explanatory captions. Replay shows selected start
  and completed prefixes, not continuous screen capture. The captions identify
  `AIDesk.decide`'s response barrier and the `AIPanel.vue` watcher revision.
- [Decoded metadata](evidence/video-4.3.json): H.264, 1280×832, 10fps, 45 seconds and 450
  successfully decoded frames. Selected decoded backtest, AI and speech frames were
  visually inspected for readable framing/captions. There is no audio stream or live
  model/audio conversation. The final shot discloses that those requirements remain
  unverified and shows that the microphone was not opened.
- A final context-switch check also verifies that a delayed answer for AAPL cannot
  repopulate the panel after switching to BTC-USD. Question text is frozen with its request.


### Final publication and clean checkout — December 6, 2026

- The initial CLI push failed because HTTPS Git credentials were unavailable. The connected
  GitHub integration was used instead. Automatic approval review initially blocked an
  evidence-image upload because the public destination had not been explicitly authorized;
  the user then approved publishing the assignment files, dashboard screenshots and videos
  to the named existing public repository. No credentials were copied into the project.
- Cumulative 4.2 tree published as `40579e242783010bdc13d2ee3e6db540f0dd24c1`.
  Tested 4.3 application published as `1cf2718e817ee3326912eae038a639c5bcc3cdc0`.
  The Git tree is `3778c5c0fcd6e3780e7aeaa37de6060d3d666d3b`, exactly matching the local
  implementation commit `aa5cb70977850935e27c794599a67e55baa2e76d` used for clean-checkout
  verification. API-created commit metadata differs; source and evidence bytes do not.
- [Fresh checkout checks](evidence/clean-checkout-4.3.json): cloned the local Git repository,
  created a new Python virtual environment, installed all pinned requirements, ran `npm ci`,
  and passed 43 Python tests, the production build and all six Chromium checks. An additional
  anonymous clone of the public repository verified the exact published commit/tree.
- [Publication checks](evidence/publication-4.3.json): public repository HTTP 200; immutable
  direct MP4 HTTP 200, 619,872 bytes, SHA-256
  `914ebc9b8ebb1639333630864fd697845bb0a57b4c5a3f56df32b206b536861b`, matching the local
  fully decoded 45-second video. The instructor does not need repository credentials.
- [GitHub Actions run 47680687559](https://github.com/ben-randall1/ist402-assignment4-market-desk/actions/runs/47680687559)
  completed successfully for the published application. Independent Ubuntu dependency
  installation, Python tests, production build, Chromium installation and browser tests
  all succeeded. The workflow remains enabled for pushes and pull requests.
- Final report/evidence follow-up changes are documentation only. Canvas receives only
  `report.md`; authenticated Canvas screenshots and private course content are not committed.
  Live model and two-way audio verification remain explicitly unavailable, as chosen by
  the user. Successful automated checks do not remove that outstanding requirement.

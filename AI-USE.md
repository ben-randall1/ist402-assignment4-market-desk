# Tool and model disclosure — Part 4.1

The student directed Codex in the Codex desktop app to read Assignment 4.1 and complete
the necessary work. The agent generated the initial Vue frontend, FastAPI backend,
SQLite event journal/projection, tests, startup script, CI workflow, and documentation.
The agent also used terminal tools for builds/tests and browser tools for reading the
assignment and inspecting the running application. Official yfinance, FastAPI, and
Lightweight Charts documentation informed the API integrations.

The exact serving model identifier was not exposed to this session; the agent was
identified as Codex based on GPT-6 by its environment. No additional coding agents or
delegated subagents were used. No model/provider switch occurred during implementation.
No AI service receives market data from the application in Part 4.1.

Generated code requires student review. In particular, the student should be able to
explain `backend/store.py:project`, inferred observation identity, cumulative-volume
limitations, replay's receipt prefix, and how the source age differs from UI refresh.
The curated evidence log records verification and revised approaches; this file does
not assert that the student has already personally reviewed or demonstrated every line.


## Part 4.2 — November 19, 2026

The student asked Codex to complete Part 4.2 and reference the previous part. Codex read
the authenticated assignment and cumulative overview without committing private course
content. It generated `backend/strategy.py`, backtest persistence/API additions,
`StrategyPanel.vue`, chart SMA/marker integration, Python/reference tests, Playwright
browser tests and CI changes, and updated the report, design notes and evidence log.
Terminal tools ran checks; browser tools inspected the application and captured selected
demonstration frames. Media tooling encoded those actual browser captures with captions.
Official TradingView, pandas and Playwright documentation informed the implementation.

The environment identifies the coding agent as Codex based on GPT-6; a more specific
serving model identifier is not exposed. No additional agents, model/provider switches,
external AI market decision calls, chatbot, vision service or live audio were added.
No credentials were needed by the application. Generated work still requires student
review and ownership; this disclosure does not claim the student personally reviewed it.
The student should trace `simulate` from a receipt through bar closure, SMA signal,
later eligible quote, order rejection/fill and cash/P&L, and explain why chart corrections
can differ from immutable decision history. See `docs/evidence.md` for actual checks and
revisions, including failures; not all attempts succeeded on their first run.

## Part 4.3 — December 5, 2026

The student instructed Codex to complete and submit Part 4.3, then chose: “Implement it
and report live verification as unavailable” when asked about provider access. No key was
provided, no live model/audio call was represented as verified, and no student microphone
recording was made. The course requirements were read in the authenticated browser but
private course content was not copied into the repository.

Codex generated `backend/ai.py`, AI API and local-origin boundaries in `backend/main.py`,
`AIPanel.vue`, rendered-chart PNG capture, optional environment configuration, synthetic
provider/bot tests, expanded Chromium tests, documentation and selected demonstration
captures. Official OpenAI Responses, structured-output, vision and Realtime WebRTC docs
informed the adapters. No OpenAI SDK dependency was needed; HTTPX was already installed.
Terminal tools ran tests/builds; browser tools inspected the running production frontend.
Pillow/FFmpeg assembled actual browser screenshots with explanatory captions into an
edited demonstration. The evidence log describes failures and revisions, including a
Vue watcher that incorrectly cleared state on every WebSocket update before it was fixed.

The coding environment identifies the agent as Codex based on GPT-6; no more specific
serving model ID is exposed. No subagents, external coding agents or coding-model switches
were used. Application model defaults are OpenAI `gpt-4.1-mini` (text/vision) and
`gpt-realtime-2.1` (live speech), configurable on the server. These are implementation
choices, not claims that those models were contacted during verification. Test responses,
HTTP transports, microphone streams and peer connections were explicitly mocked where
noted. They are not live-provider evidence. Prior live Yahoo evidence remains historical.

Student review and ownership remain necessary. The student should explain the response-time
receipt barrier in `AIDesk.decide`, future-quote execution in `tick`, independent SMA/account
references, why AI and retrospective accounts differ, how chart PNG reaches the vision API,
and how microphone tracks are released on failure/Stop. This disclosure does not claim
that the student has already personally reviewed the generated implementation or practiced
the separate in-class presentation.


Publication was completed on December 6 through the connected GitHub integration after
explicit approval for the existing public repository. A separate fresh environment and
GitHub Actions verified the application. This follow-up changed report/evidence references,
not the application models or implementation. Canvas receives only the Markdown report.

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

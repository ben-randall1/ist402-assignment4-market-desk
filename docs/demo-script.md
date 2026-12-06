# Part 4.2 — 45-second demonstration

Use the labeled actual recording for a reproducible run. Stop any existing server;
load it into a separate empty database as described in README, then start offline.
Never describe this recording as live data.

1. 0–6s: Show Part 4.2 dashboard and the explicit unavailable/disabled live provider.
2. 6–10s: Show candles, corresponding observed volume, SMA 3/8 and crossover arrows.
3. 10–20s: Click Replay record. Show prefix progress, current-bar provisional values
   and that the account consumes only the available prefix.
4. 20–30s: Return to Stored view and Run historical backtest. Show frozen cursor,
   assumptions, cash, position, realized/unrealized P&L and return.
5. 30–40s: Show the equity curve and filled/rejected orders, with later execution
   receipt IDs and explicit fees. Identify the sample loss rather than hiding it.
6. 40–45s: Open frozen decisions. Explain that completed-bar decisions freeze as known
   then, and orders wait for later eligible quotes; reference `simulate` and tests.

The checked-in `docs/evidence/demo-4.2.mp4` follows these shots using actual browser
captures sampled once per second, with captions and no narration. A separate live
Yahoo/source-disconnect recheck is documented in the evidence log. Part 4.1's original
video remains available as `docs/evidence/demo.mp4`.

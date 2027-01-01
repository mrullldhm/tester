# Codex brief, step 2 (port and count). BREAKER.

Read `docs/strategies/twinframe_confluence/README.md` (rules, "What we add", "Port notes"), `studies/twinframe_confluence/source.pine` and
`cltester/` (data, swings, indicators). The Pine code wins over the README's rules 1 to 8; the Port notes win for what we add. Report every conflict.
Code everything yourself. Do NOT read `strategies/twinframe_confluence.py`, `studies/twinframe_confluence/run.py` or any `*_claude.csv`: Claude writes them now.

Data: `cltester.data.load_bars("2010-06-01", "2018-01-01")`, `add_session`, then `trading_day < 2018-01-01`. Never load later bars.
At most 2 processes, each under 2.5 GB (`ulimit -v 3500000`). First test on a few months. `.venv/bin/python`. No git. Write only in
`studies/twinframe_confluence/codex/`. Aim for a full run under 10 minutes: between touches and block changes the overlap areas do not change.

No profit, no outcome, no price path after an entry. Events and entries only.

Write `codex/step2_port.py` and two files. All ts = UTC, `%Y-%m-%d %H:%M`. Prices in whole ticks. side 1 / -1. Scores 4 decimals.
1. `codex/events_codex.csv`: the script's own event, rule 7, without our additions. One row per event for each of the 4 combinations:
   `swings (script/owner), liq (liq/noliq), ts (open time of the 5m candle that fires), side, top, bot, score`.
2. `codex/entries_codex.csv`: our entries for the 8 versions:
   `swings, liq, orders (all/best), ts (the 1m bar that reaches the order), side, top, bot, score, both`.
Sort both by their first columns, then ts, side.

Then `codex/step2_notes.md`, short: conflicts, choices you had to make, counts per year and version, how many orders the contract rule and
the first-touch rule remove, and look-ahead tests (cut the data at some bars, replay, same rows).

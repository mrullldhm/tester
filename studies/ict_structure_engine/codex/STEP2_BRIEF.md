# Codex brief, step 2 (find setups). BREAKER.

Read `docs/strategies/ict_structure_engine/README.md` (rules, two versions `script` and `owner`, port notes),
`studies/ict_structure_engine/source.pine` and `cltester/` (data, swings, indicators). The Pine code wins over the
README; report every conflict. Code BOTH versions yourself. Do NOT read `strategies/ict_structure_engine.py`,
`studies/ict_structure_engine/run.py` or `studies/ict_structure_engine/setups_claude.csv`: Claude writes them now.

Data: `cltester.data.load_bars("2010-06-01", "2018-01-01")`, `add_session`, then `trading_day < 2018-01-01`. Never load
later bars. One process, under 3 GB. Use `.venv/bin/python`. No git. Write only in `studies/ict_structure_engine/codex/`.

No profit, no outcome after the entry, no price path after a signal. Setups and signals only.

Write `codex/step2_setups.py` and `codex/setups_codex.csv`, one row per ARMED setup, sorted by version, arm_ts:
`version, side (1/-1), sweep_ts, arm_ts, kind (FVG/OB), top, btm (zone at arming, ticks, 4 decimals), end_ts, outcome,
close, stop, roll`. All ts = UTC open time of the 5m candle, format `%Y-%m-%d %H:%M`. close and stop in whole ticks, only for `signal`,
else empty. outcome: `signal`, `location` (4h check failed or range missing), `expired`, `opposite`, `broken`,
`replaced`, `open` (data ended). roll = 1 when a signal's contract differs from the sweep bar's, else 0.
`signal` rows stay in the list even when roll = 1 or the candle completes only in the next session.

Then `codex/step2_notes.md`: conflicts found, choices you had to make, counts per year and outcome, and look-ahead
tests you ran (cut the data at some bars, replay, same rows). Short.

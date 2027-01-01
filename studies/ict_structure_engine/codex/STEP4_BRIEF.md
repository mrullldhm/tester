# Codex brief, step 4. BREAKER.
Read `studies/ict_structure_engine/step4_spec.md` (frozen) and code all of it yourself on top of your `codex/step2_setups.py`.
Do NOT read Claude's `step4.py`, `step4_*.csv`, `run.py`, or `strategies/ict_structure_engine.py`. One process, under 3 GB, no git. Data
guard as in step 2. Write only in `studies/ict_structure_engine/codex/`. Keep each run to a few minutes; cache replays.

**Hide results.** Do not print, compute or read any average r, d, ticks or outcome share of real signals in this run. Write:
- `codex/step4.py` with two modes: `trades` and `look`. Run ONLY `trades` now, never `look`.
- `codex/step4_trades.csv`, one row per usable signal of each run: `version, run (full/sweep/killzone/displacement/location),
  side, end_ts, close, stop, filled (0/1), fill, entry_ts, exit, exit_ts` (prices in ticks; *_ts = 1m bar opens, UTC `%Y-%m-%d %H:%M`; empty when not filled).
  Sorted by version, run, end_ts, side. Extras are those of a run that are not in `full`.
- the ruler test of section 5 per version; it uses partners only, so its numbers may be shown.
- `codex/step4_notes.md`: ruler numbers, spec gaps or conflicts and the choice you took, flaws that could fake or hide an effect.
`look` must later read those trades and your own partners and write `codex/step4_look.csv`: `version, run, group (full/extra), n, filled, used,
mean_r, mean_ticks, mean_d, se, t, share_stop, share_be, share_target, share_other` (share_be = exit at or within 1 tick of C).

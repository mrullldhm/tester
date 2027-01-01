# Codex brief, step 3 (arithmetic). BREAKER.
Read `studies/ict_structure_engine/step3_spec.md` and compute all of it for both versions from
`studies/ict_structure_engine/codex/setups_codex.csv` (top of file: one row per setup) and bar times only. Trading days: `cltester.data`, as in step 2.
Do NOT read `studies/ict_structure_engine/step3.py` or `step3_claude.csv`. No price after a signal. No git. One process.
The run must finish in about a minute or two. Do not edit anything outside `studies/ict_structure_engine/codex/`.
Write `codex/step3.py`, `codex/step3_codex.csv` with columns
`version, case (owner/stress), t, E, skill, pass_rate, median_days, cost_per_pass`, and `codex/step3_notes.md`:
usable signals, stop table, break-even, needed values, verdict by rule 8, and every flaw in the spec, each marked as
flattering or unfair to the strategy and how much it could matter. Say whether you would stop here, and why. Short.

# Codex brief, step 3 (arithmetic). BREAKER.

Read `studies/twinframe_confluence/step3_spec.md` and compute all of it for the 8 versions from `studies/twinframe_confluence/codex/entries_codex.csv` and bar
times only (`cltester.data`, trading days before 2018-01-01). Do NOT read `studies/twinframe_confluence/step3.py` or `step3_claude.csv`. No price after an
entry. No git. At most 2 processes, a full run in about two minutes. Write only in `studies/twinframe_confluence/codex/`.

Write `codex/step3.py`; `codex/step3_codex.csv` with columns
`version (script_liq_all ...), entries (all/first), case (owner/stress), s, skill, pass_rate, median_days, cost_per_pass`;
and `codex/step3_notes.md`, short: stop table, break-even, needed values, verdict by rule 9, and every flaw in the spec, marked as flattering or unfair to the
strategy and how much it could matter. In particular attack the 20-tick minimum and the ignored 15:10 close. Say whether you would stop here, and why.

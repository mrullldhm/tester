# Codex brief: high/low nesting (round 1, independent)

You are Claude's teammate AND competitor. Claude works on the same question in parallel. Do not read
`studies/hl_nesting/claude/`. Later you will attack each other's results.
Read CLAUDE.md, docs/studies/hl_nesting/README.md (question, traps), docs/PROTOCOL.md, cltester/swings.py
(build_candles), cltester/data.py.

Task: find the BEST approach to the owner's question, using highs and lows only as features (close only as the
entry price / fair-odds baseline). Do not just repeat Claude's tests A-C; choose what you think is stronger. Ideas:
sequence of which child made the parent's high and low (order of extremes), parent extreme already "in" after k
children, range contraction/expansion of children, child failing to take the previous child's extreme (HL-only
failure), nested sweeps (child takes parent-level extreme then the next child fails), scale-invariant transition
matrices, a pooled model trained on three timeframe pairs and tested on the fourth.
First write your pre-declared test list to studies/hl_nesting/codex/plan.md, then run.

Hard rules
- Write only under studies/hl_nesting/codex/ and studies/hl_nesting/codex_report.md.
- Dev only: load_period("dev"). Never validation, holdout, all. No cltester.cli test, no git, no downloads, no network.
- Discovery 2010-06..2016, confirmation 2017..2021 (once).
- Python: `.venv/bin/python`, PYTHONPATH=. ; `ulimit -v 3500000`; one process at a time; float32/int32 where possible.
- No look-ahead: a pattern is known at the last child's close (`avail`). Outcomes start there, stop at 15:10 CT,
  trading-day end or roll.
- Compare with a proper null (martingale 0, exact fair barrier odds, or 1m sign-mirrored surrogates). Cluster SE by
  trading day. Count every cell; BH across all. Sizes in ticks (fee 0.4 tick, spread ~1 tick).

Report (max ~120 lines, tables over prose, plain English): what is consistent on all 4 pairs, whether it is only
geometry, whether it is tradable, best candidate rule if any, number of cells, and what would change your mind.

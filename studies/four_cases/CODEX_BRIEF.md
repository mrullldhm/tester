# Codex brief: the four cases
You are Claude's teammate AND competitor. Read CLAUDE.md, docs/studies/four_cases/README.md (owner's idea, declared tests),
studies/hl_nesting/JOINT_VERDICT.md (what already failed), cltester/data.py, cltester/swings.py build_candles.
Hard rules: dev only via load_period("dev"); never validation/holdout; no cltester.cli test, no git, no network; write only under
studies/four_cases/codex/; `ulimit -v 3500000`, one process, PYTHONPATH=. .venv/bin/python, each run under ~2 minutes.
Learn 2010-06..2016, judge 2017-21 once. No look-ahead. Day-clustered SE. Count cells, BH. Coin = 1m sign-mirrored paths.
Phase 1 (blind; do not open studies/four_cases/claude/). In codex/plan.md declare YOUR best method for the owner's top-down idea.
It must stay faithful: cases 1-4 at every timeframe, drill down one timeframe at a time, highs/lows only as features. Do not copy
F1-F3 if you see something stronger (e.g. sequence of cases across successive parents, path through cases 1>2>4 in time order,
time spent in each case, matched pairs of case-2 candles that stayed 2 vs became 4, a model trained on three chains and tested on
the fourth). Run it, save results.
Phase 2. Then read studies/four_cases/claude/ (code and outputs). Hunt for bugs, compare, attack its claims with numbers.
Write codex/report.md, max 80 lines, plain English, tables: what repeats on ALL chains, what is arithmetic, what pays after 1.4 ticks,
bugs found in Claude's code, your vote, and how swing highs/lows should be added next session (one proposal, no run).

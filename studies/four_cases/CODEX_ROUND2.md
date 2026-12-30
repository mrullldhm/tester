# Codex round 2: list every path
Hard rules of CODEX_BRIEF.md still hold (dev only, no git at all, write only under studies/four_cases/codex/, ulimit -v 3500000, runs < 2 min).
Spec: "Round 2" in docs/studies/four_cases/README.md, frozen.
Phase 1, blind (do not open studies/four_cases/claude/paths*): build the listing yourself -> codex/paths.csv, one row per chain, k, so-far case, path,
with n, final case %, next child case %, ticks for both periods. Then ONE rival idea of yours, declared in codex/plan2.md before running, for finding
what similar paths share (e.g. group by number of side changes, last-two-children only, order of first break, or parent case before).
Phase 2: read claude/paths.py and paths.csv, compare row by row (n, final case %, ticks), explain every mismatch over 1% of n, hunt bugs, attack claims.
Write codex/round2.md, max 60 lines: consistent paths, how many the coin gives, rival idea result, mismatches, bugs, vote (list more / add swings / stop).

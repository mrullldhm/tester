# Codex brief, step 1 (understand). Written by Claude before Claude wrote any rules.

You are the BREAKER. Read `studies/ict_structure_engine/PROMPT.md`, `CLAUDE.md`, and ALL of
`studies/ict_structure_engine/source.pine`. The code is the rule; tooltips are comments. Work alone: do not read any
other file in `studies/ict_structure_engine/` (Claude is writing SSOT.md and docs/strategies/ict_structure_engine/
at the same time).

Step 1 only. Do not load price data, run code on bars, count setups, or compute any result. Do not touch git.
Change nothing outside `studies/ict_structure_engine/codex/`.

Write `studies/ict_structure_engine/codex/step1_rules.md`, plain words, with Pine line numbers for every claim:

1. Exact rules, so that a stranger marks the same setups: per-bar ORDER of evaluation; swings and ties
   (`ta.pivothigh/low`); structure trend, BOS and CHoCH; liquidity pools (equal tolerance, merge, cap, removal);
   PDH/PDL, PWH/PWL and session levels; what a sweep is and which sweep is remembered; FVG and its threshold,
   shrink, removal, cap; order block search, trim, overlap, cap, breaker; setup arming, zone choice, touch, checks,
   cancel, replace, expiry; HTF range; entry, stop, targets, tick rounding, break-even, reversal; initial state.
2. Where PROMPT.md's strategy summary is wrong, incomplete or ambiguous compared to the code.
3. Hidden-state and look-ahead traps, and what TradingView does that our 1m-built 5m bars may not
   (session template, missing bars, 4h alignment, day/week boundary, roll, ATR seeding, timezone).
4. For each of the 7 owner decisions in PROMPT.md: your vote, the strongest argument against it, and what it changes.
5. The belief about CL that must be true, and whether `cbr`, `ict_ea`, `rlm`, `juda_swing_point`,
   `swing_point_failure*`, `purple_levels` (docs/strategies/*/README.md, studies/*/findings.md) already tested it.
   What is really different here?
6. Your strongest argument to kill the idea now, and what fact would settle it.

Separate fact (line number) from opinion. Say when you are unsure.

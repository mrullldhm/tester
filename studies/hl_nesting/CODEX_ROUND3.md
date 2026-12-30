# Codex round 3: edge fade split by the previous parent
Teammate AND competitor. Same hard rules as CODEX_BRIEF.md (dev only, no git, ulimit -v 3500000, one process, write only under
studies/hl_nesting/codex/). Spec: "Round 3" in docs/studies/hl_nesting/README.md. It is frozen.
Phase 1 (blind: do not open any studies/hl_nesting/claude/context_fade* file). Write codex/plan3.md with your rival context E3: the ONE
high/low-only context you believe most likely to rescue the strict-fill fade, and why. Then implement E1, E2, E3 from the spec,
reusing your round2_edge.py. Include 8 mirrored surrogates (context recomputed on the surrogate). Save round3_cells.csv.
Phase 2. Only after your results are saved, read Claude's context_fade.py/.txt/.csv. Compare n and mean per strict cell. Hunt for bugs
in both. Argue: is any cell a genuine lead, is a pattern in the negative cells (breakout) real beyond the coin, and would it cover
costs with a stop entry (say so if it cannot be known from this test)?
Write studies/hl_nesting/codex/round3.md, max 70 lines: E3 result, comparison, bugs, final vote.
Keep runs under about 2 minutes each.

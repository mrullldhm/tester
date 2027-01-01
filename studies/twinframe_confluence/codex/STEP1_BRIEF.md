# Codex brief, step 1 (understand). Written by Claude before Claude wrote any rules.

You are the BREAKER. Read `studies/twinframe_confluence/PROMPT.md`, `CLAUDE.md`, `docs/SWINGS.md`, `docs/ENGINE.md` and ALL of
`studies/twinframe_confluence/source.pine`. The code is the rule; tooltips are comments. Work alone: do not read
`studies/twinframe_confluence/SSOT.md` or `docs/strategies/twinframe_confluence/` (Claude is writing them now).

Step 1 only. Do not load price data, run code on bars, count events, or compute any result. Do not touch git.
Change nothing outside `studies/twinframe_confluence/codex/`.

Write `studies/twinframe_confluence/codex/step1_rules.md`, plain words, short, with Pine line numbers for every claim:

1. Exact rules, so that a stranger marks the same events. Per-bar ORDER of evaluation; building of the 1h / 4h candles; ATR and its
   seed; structure swings, ties, trend and BOS; OB+ and early OB search, bounds, limits; FVG; duplicates, merging, caps, removal, age;
   touches (when one counts, which candle, on which bar a new zone can first be touched); zone score; pools (merge, pierce,
   sweep, break, removal), PDH/PDL, PWH/PWL, Asia, London; the overlap loop, including whether its result depends on list order;
   filters; final score; picking of 3; tie rules; the event; initial state and warm-up.
2. Every claim in PROMPT.md's "First reading" and "Traps already found": correct, wrong, incomplete? Line by line.
3. Hidden state, look-ahead and timing traps. In particular: which bar knows a closed 1h/4h candle; what `islast` rebuilding on each
   live bar means for a port; what a limit order resting at the zone edge would face compared with the script's event; what
   TradingView does that our 1m-built 5m bars may not (4h alignment, session, missing bars, day / week, roll).
4. For each of the 10 owner decisions in PROMPT.md: your vote, the strongest argument against it, what it changes. Include: what
   exactly "first touch of a zone" can mean when zones are rebuilt each bar and have no identity.
5. The belief about CL that must be true, and which earlier studies already tested it: read docs/strategies/*/README.md and
   studies/*/SSOT.md or findings.md for swing_confluence, level_regime, purple_levels, purple_pa, ict_ea, ict_structure_engine
   and any closer one you find. What is really different here?
6. Your strongest argument to kill the idea now, and what fact would settle it.

Separate fact (line number) from opinion. Say when you are unsure.

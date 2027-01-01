# Step 3: arithmetic. Fixed 2027-01-01, before any number was computed

No price after a signal is used. Input: signal dates and stop sizes of the two matched setup lists, 2010-06..2017.
Question: how good must the setup be to break even and to pass the Combine at 1 CL, and is that believable?

1. **Usable signals**: outcome `signal`, roll 0, candle complete in its own session, and the next minute is before 15:10 CT
   of its trading day (`sess_minute` < 1330; evening signals from 17:00 CT count. Wording fixed after Codex read it as clock time).
   Every one is assumed to fill and none is skipped for an open trade. This flatters the number of trades.
2. **Stop** R = |close - stop| in ticks; $10 per tick. Target 3R. Show mean, median, 10% and 90% points, by year.
3. **Cost per trade**: owner case $4.04 (fee only, no slippage). Stress case $24.04 (fee plus 1 tick at entry and 1 at exit).
   The stress case decides, as in the maths line.
4. **Exit model**: a trade ends at -1R, 0 or +3R. p1 = chance of +1R before -1R; q = chance then of +3R before 0.
   Skill is one number t (same push all trade long): p1 = 1/(1+e^-2t), q = 1/(1+e^-2t+e^-4t). t = 0 is a fair coin:
   p1 = 1/2, q = 1/3, average 0. Same t for all trades. Early closing at 15:10 is ignored.
   Gross average in R: E = -(1-p1) + 3 x p1 x q. Skill ratio = E / sqrt((1-p1) + 9 x p1 x q).
5. **Break-even**: the E where average dollars = cost: E = cost / average stop in dollars.
6. **Combine**: start on a random discovery day, walk the real days with their real signals and stops in order (wrap to the first day at
   the end), draw outcomes from 4, add cost. Rules of `docs/TOPSTEP.md`: fail as soon as balance <= the loss limit after a trade
   (limit = highest day-end balance - $2,000, at most $50,000); pass at a day end with profit >= max($3,000, best day / 0.55).
   Dips inside a trade are not seen, which flatters. After a fail start again the next day. Cost of a pass: $49 at the start and every
   30 calendar days until the pass, plus $49 per fail. At least 4,000 attempts per t; t from 0 to 0.60 in steps of 0.02.
   Report pass rate of single attempts, median trading days to a pass, average cost per pass.
7. **Needed**: smallest E and skill ratio with pass rate >= 50% AND cost per pass <= $500 (docs/PROTOCOL.md).
8. **Verdict rule**, on the needed skill ratio, stress case. Measured before on CL: average idea 0.02, best 0.12 (+/- 0.07), typical
   need 0.15 to 0.22 (`research/mathlab/diagnosis/D01.md`).
   - up to 0.12: reachable. 0.12 to 0.22: demanding. 0.22 to 0.30: not believable. Above 0.30: cannot work.
9. **What step 4 could see**: fair-coin spread per trade = sqrt(2) R, so the standard error of E is sqrt(2/n). Compare 2 standard errors with 5 and 7.

# Step 3: arithmetic. Fixed 2027-01-01, before any number was computed

No price after an entry is used. Input: entry times and area heights of the matched lists of step 2, 8 versions, 2010-06..2017 (the heights were
already seen in step 2). Question: how good must an entry be to break even and to pass the Combine at 1 CL, and is that believable?

1. **Entries**: every row of the version. All fill, none is skipped for an open trade. This flatters the number of trades. Second look, for
   information only: just the first entry of each trading day.
2. **Minimum stop: 20 ticks.** Why: with a 1R target the skill of a trade is its average gain in R, and cost takes cost / stop of it. Stress cost is 2.4
   ticks. Under 20 ticks the cost alone is more than 0.12, the best skill ever measured on CL. Stop R = max(top - bot + 1, 20) ticks from the limit;
   target the same distance. $10 a tick. Show mean, median, 10% and 90% points, by year, and how often the minimum decides.
3. **Cost per trade**: owner case $4.04 (fee, no slippage). Stress case $24.04 (fee plus 1 tick in and 1 tick out). Stress decides.
4. **Exit model**: a trade ends at +R with chance p, else at -R. s = 2p - 1, the same for all trades. s = 0 is a fair coin. Closing at 15:10 CT
   is ignored.
5. **Skill** as D01 measured it, in ticks: average move / root mean square move = s x mean(R) / sqrt(mean(R^2)). Show s too.
6. **Break-even**: s = cost / average stop in dollars; also as win rate.
7. **Combine**: start on a random trading day of 2010-06-07..2017-12-29, walk the real days with their real entries and stops in order (wrap to the first day
   at the end), draw outcomes from 4, take cost off. Fail as soon as balance <= loss limit after a trade (limit = highest day-end balance - $2,000, at most
   $50,000). Pass at a day end with profit >= max($3,000, best day / 0.55). Dips inside a trade are not seen, which flatters. After a fail start
   again the next trading day. Cost of a pass: $49 at the start and every 30 calendar days until the pass, plus $49 per fail. At least 4,000 chains per s;
   s from 0 to 0.60 in steps of 0.02. Report pass rate of first attempts, median trading days of passing attempts, average cost per pass.
8. **Needed**: the smallest s with pass rate >= 50% AND cost per pass <= $500 (docs/PROTOCOL.md), and its skill by rule 5.
9. **Verdict**, per version, on the needed skill, stress case, all entries. Measured before on CL: average 0.02, best 0.12 (+/- 0.07)
   (`research/mathlab/diagnosis/D01.md`). Up to 0.12: reachable. To 0.22: demanding. To 0.30: not believable. Above: cannot work.
   **If no version is at 0.22 or less: recommend to stop.** The best of 8 is named with that label, not as a winner.
10. **What step 4 could see**: fair-coin standard error of s = 1 / sqrt(n). With 8 tries the bar is 2.73 standard errors. Compare it with 6 and 8.

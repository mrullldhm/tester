# D01 | CL failure anatomy, June 2010–December 2017

## Gross edge, friction and trade design

Saved owner fills. Gross ticks before fees, pointwise 95% intervals. Signed pre-signal moves end at signal close. Post-entry marks start at the fill and ignore exits. Offsets are clock minutes within the same session and contract. The code prints day-clustered SEs and counts for each mark. [Diagnostic](diagnose.py)

|Model|Fills|Gross [95% CI]|Pre −30/−15/−5|Post 1/5/15/30/60|
|---|---:|---|---|---|
|H01|194|4.74 [−0.64,10.11]|38.85/35.94/14.75|1.37/−0.29/0.91/4.93/7.73|
|H03|340|−1.60 [−6.63,3.43]|21.50/6.83/0.87|1.54/−1.88/−1.52/0.50/−0.49|
|H04|409|0.25 [−3.60,4.10]|77.37/61.40/36.52|0.22/−3.28/−1.26/−0.27/2.01|
|H06|1744|1.72 [0.08,3.36]|3.08/1.83/0.05|0.13/0.05/0.30/2.00/1.03|
|H07|1706|0.28 [−0.35,0.91]|0.05/0.05/0.15|−0.07/−0.02/−0.07/0.23/0.95|
|H08|1571|2.37 [−1.40,6.14]|42.17/18.43/6.19|1.24/0.42/0.36/1.02/1.37|
|H09|183|4.62 [−4.27,13.51]|46.62/47.27/48.27|−0.18/−1.06/−1.14/0.95/2.09|
|H10|376|3.74 [−2.08,9.56]|4.71/2.82/0.79|0.07/−0.14/−0.10/−1.83/0.30|
|H11|381|−3.44 [−6.22,−0.65]|−44.93/−45.35/−21.11|1.96/1.78/0.50/−0.60/−1.72|
|H12|451|−0.65 [−5.12,3.83]|0.16/0.66/−0.26|−0.10/0.04/0.76/−0.30/−0.09|
|H13|296|4.01 [−1.88,9.89]|46.83/43.27/38.43|0.82/0.85/2.73/4.65/2.61|
|H14|378|−0.51 [−3.86,2.84]|−7.60/−5.48/−2.70|−0.06/0.32/−0.38/−0.70/0.20|
|H15|384|0.13 [−3.25,3.50]|−18.70/−9.40/−3.24|0.02/0.97/1.40/1.12/0.48|
|H16|397|−1.00 [−5.56,3.57]|9.00/5.53/2.25|0.39/1.46/0.22/−0.05/−0.57|
|H17|757|1.80 [−1.06,4.65]|15.29/11.00/7.65|−0.27/−0.59/−0.52/1.14/2.30|
|H18|385|1.35 [−2.28,4.98]|−1.30/−0.11/−0.58|0.44/1.35/1.63/2.04/1.32|

H03/04/07/11/12/14/15/16 show negligible-to-negative gross. H06/08/17/18 lose their gross gains to 2.404 ticks. H06 alone has nominal positive evidence and H11 nominal negative evidence. Both disappear with correction. H01/09/10/13 clear costs in-sample but lose 206/337/507/437 stressed ticks excluding their best five days. H11 shows hold decay (+1.96±0.33 at minute one, −1.72±1.15 at 60). H04 gives back 3.28±0.77 ticks by minute five after a 36.52±1.15-tick lead-in. These paths flag timing defects without establishing a viable exit. H07’s upper gross bound is 0.91. No model clears cost statistically.

## Assumptions the ledger can challenge

1. **Stop transfers across regimes.** Partly testable. Same-entry scheduled marks minus gross are −3.64±2.57 ticks for H09 and −0.24±1.01 for H08, despite 29% and 33% stopped. Stop removal supplies no general rescue.
2. **Fixed exits fit the mechanism.** Path-testable. H13 drops from 4.65±1.94 at 30 minutes to 2.61±2.60 at 60. Selecting a hold here would reuse discovery.
3. **One CL standardizes risk.** Losses are measurable. Other sizing policies are unidentified. Stop distance hits a clip bound in 10.24±0.74% of fills, and 0.34±0.06% lose more than 100 gross ticks.
4. **Gates diagnose causes.** Fragility is measurable; Combine success needs account paths. Best-five deletion penalizes both lucky wins and genuine rare-event payoffs.
5. **120 fills imply power.** Testable precision. An optimistic day-independent, 16-test planning approximation needs gross 5.40/12.22/18.64 ticks for 80% power above cost on H06/H01/H09.
6. **Uniform friction describes execution.** Partly testable. Half-spreads at both endpoints plus fees average 1.58±0.02 for H01, 2.63±0.24 for H08. Minute snapshots omit queue, latency and realized slippage.
7. **60-day normalization stabilizes selection.** Scale is partly testable. Membership requires rejected signals. Fixed-clock 30-minute range fell from 68.21±1.95 ticks in 2011 to 25.65±0.88 in 2017. Scaled means 1.02±0.03 and 0.98±0.03 conceal the dollar change.
8. **Signs are symmetric.** Partly testable. H06 long/short gross is +3.88±1.14/−0.30±1.21. Splitting after inspection multiplies comparisons.
9. **One directional position captures the mechanism.** Untestable from fills. All 16 express outright direction. Direction-neutral variance or range exposure and relative-value exposure are untested payoff classes.

## Shared failure and CL structure

At least two traded on 1,857/1,942 sessions. With flat days included, daily P&L correlation has median .004 and effective rank 14.90 (13.29 on 10-session sums). Co-active loss rates exceed pairwise independence by 0.99±0.19 percentage points pooled. H08/H10 loss correlation reaches .427±.051 on 315 shared days. Within-model stressed contrasts (ticks±SE) for high prior 30-minute volatility, wide entry spread, trend alignment and year slope are +1.40±1.05, +1.21±1.38, +0.70±1.00 and +0.08±0.27. Individual years vary sharply. H01 gross fell from 21.73±9.49 in 2011 to −3.78±5.72 in 2017. No common failure regime is resolved.

Adjacent windows around 11:00 CT, estimates ± day SE. Sign agreement excludes zero returns. Range correlations imply 21–34% in-sample univariate explained variance. Sublinear variance scaling supplies no directional payoff estimate. The fixed clock avoids a search and limits generalization to other times.

|Minutes|Sign agreement %|Return r|Absolute-return r|Range r|Variance ratio|
|---:|---:|---:|---:|---:|---:|
|5|46.91±1.19|−.061±.042|.262±.036|.575±.021|.889±.042|
|15|48.64±1.18|.029±.034|.246±.030|.580±.022|.777±.031|
|30|47.71±1.17|.011±.031|.189±.029|.548±.021|.838±.038|
|60|49.32±1.17|.020±.030|.183±.028|.501±.021|.794±.035|
|120|51.13±1.17|.033±.031|.174±.030|.455±.028|.779±.040|

## Cohort implications

- **C01** H04 detected displacement already spent. H07’s ETF timing transfer failed. Separate pre-signal movement from subsequent response.
- **C02** News amplitude did not ensure paid continuation. H11’s fade decayed. Separate shock, reaction and execution clocks.
- **C03** H12’s calendar short missed the curve mechanism. H14–16 proxies did not establish flow. Observe the exposure the story names.
- **C04** H17’s clipped mark forecast and stopped payoff differ. Evaluate calibration in executable payoff units.
- **C05** H18’s minute snapshots never identified persistence or replenishment. Distinguish displayed depth from executions.

**Breaker challenge.** The SSOT’s claim that nothing remains to learn on owned data confuses rejection of 16 directional policies with exhaustion of minute-bar information. The 97% binomial analogy assumes independent, symmetric *net* signs. Zero gross implies a cost-shifted null. Effective rank measures covariance dimension and cannot count independent hypothesis tests. These reused days, horizons, subgroups and contrasts are exploratory. Bonferroni across 16 gross means misses adaptive cohort selection. Day SEs permit within-day dependence. Serial dependence remains.

# Round 2 · every ordered path

CL dev only, June 2010–2016 discovery and 2017–2021 judge. [Blind plan](plan2.md) · [Listing](paths.csv) · [Rival listing](rival2.csv) · [Row audit](path_comparison.csv)

The listing has 976 real paths and 991 with the eight coins included. Each row has separate counts for the case, next case and both tick horizons. Blank fields indicate an unobserved path, an unavailable statistic or an inapplicable direction. Chains are written in minutes.

| Horizon | Real consistent, k=1 / 2 / 3 | Consistent in each coin, in seed order | Pays |
|---|---:|---|---:|
| Parent end | 0 / 0 / 2 | 2, 1, 0, 1, 0, 0, 0, 2 | 0 |
| Next child | 1 / 0 / 2 | 0, 0, 0, 0, 0, 0, 0, 1 | 0 |

| Horizon | k | Case so far | Child cases | Direction | Weakest judge gross |
|---|---:|---:|---|---|---:|
| Parent | 3 | 2 | 222 | Down | 0.101 ticks |
| Parent | 3 | 2 | 233 | Up | 0.124 ticks |
| Child | 1 | 2 | 2 | Down | 0.105 ticks |
| Child | 3 | 2 | 222 | Down | 0.102 ticks |
| Child | 3 | 2 | 322 | Down | 0.00047 ticks |

Both parent paths are eligible on the three chains with a third child. The 4h discovery move for 222 was −0.009 tick. The correction leaves the cross-chain consistency counts above and the zero-pay result unchanged for real and all eight coins.

**Day-cluster bug.** The SE used the last observation's day code plus one as the day count. With pooled mirror rows this could undercount days or yield NaN and p = 1. The fix uses the maximum day code plus one.

The rerun changed day SEs and p-values in both periods, on the real tape and all eight coins, in both listings and at both horizons. In the full real listing, 847 discovery SEs and 777 judge SEs changed per horizon, including 77 and 37 formerly blank SEs, respectively. The audit example (5>1, k=1, case 2, path 2, next child) now has discovery SE 0.01224 tick, t = −5.27, p = 1.37 × 10⁻⁷.

| Horizon | Real BH 5% out of 871 | Repeat in 2017–21 | Largest repeating judge gross | Coin BH counts, seed order |
|---|---:|---:|---:|---|
| Parent end | 7 | 4 | 0.1790 ticks | 1, 2, 1, 1, 0, 1, 1, 1 |
| Next child | 5 | 3 | 0.1046 ticks | 1, 2, 1, 1, 0, 1, 1, 1 |

Repeat means the discovery sign recurred with judge p < 0.05. All repeats were on 5m>1m, and each coin had zero repeats at both horizons. Both maxima were fades for k=1, case 2, path 2. Across all BH hits, the largest absolute judge move was 1.000 tick at both horizons, on a k=4 row that reversed sign (judge n = 4).

**Rival.** Keep only the last two ordered child cases at k=3. The 20 adequately populated groups gave one parent-end survivor, case 2 with suffix 33, up at least 0.138 tick. The coins gave 1, 0, 0, 0, 0, 0, 0, 0. Real next-child survivors fell from two to zero at k=3. No rival group paid. In the rival's separate 84-row real BH family, one row per horizon passed and repeated (5m>1m, case 2, suffix 22), with judge gross of 0.0731 ticks to parent end and 0.0797 to next child. Each coin had zero BH hits at both horizons. The rival correction changed 84 real discovery SEs and 77 real judge SEs per horizon.

**Claude comparison.** The [row audit](path_comparison.csv) joins each real row and period, shows n, final and next percentages and both tick differences, and allocates every count difference to exclusive events. There were 1,547 of 1,951 row-period gaps over 1% of the larger n, including 1,125 with n ≥100 on both sides.

| Why Codex includes extra events | Events |
|---|---:|
| Entry at or after 15:10 CT, case counts only | 136,226 |
| No remaining print inside the next child | 43,173 |
| Missing scheduled close minute, child confirmed on next print | 20,433 |
| Claude also requires the previous parent's own case | 1,631 |
| No remaining pre-flat exit bar | 132 |

Causes are assigned once in the audit's filter order. Every shared event had the same displayed path and final case. With n ≥100 on both sides, maximum final-case discrepancy was 3.80 percentage points and maximum tick discrepancy was 0.777. The shared-event price comparison found 885 directed 15m k=1 parent marks changed by using the flatten open in place of the last pre-flat close. Outside the flatten, candle-end ticks use the last printed close as a mark.

**Bugs.** Claude couples case counts to trade eligibility, suppresses published metrics for n <30 and reports signed ticks for reflection-invariant rows. Its previous-parent case filter removes valid comparisons. Its BH family admits only rows with ≥100 in both periods (487), although the frozen family covers all directed discovery rows. Contract checks in the case helper compare starting symbols, so a mixed previous candle could leak into a case. The event audit found zero Claude-only real events.

Claude reports one consistent parent path (233) and two next-child paths (2 and 322). The additional 222 sign in the Codex listing comes from the 4h discovery estimate moving from +0.143 to −0.009 tick. In 4h 233 judge, the gross estimate fell from +1.374 to +0.597. These differences leave the pay result at zero. Claude publishes coin means without coin n. The row audit compares the means across each study's seeds.

The 2017–2021 average absolute real–coin final-case gaps were 1.21, 1.12, 0.65 and 0.60 percentage points by case on real rows with n ≥100 in both periods. The next child's inside-case rate averaged 4.79 points above coin, close to Claude's 4.8. Coin paths reached the real parent-end consistency count twice in eight trials.

**Vote: stop.** The case table describes how candles evolve. The recurring returns fall below costs and the parent-end sign count is within the coin results.

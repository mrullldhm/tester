# Round 2 verdict on CL high/low nesting

**Vote.** The nesting pattern is consistent across the four pairs. Range extension is usually weaker in the observed paths than under independently mirrored minutes. No tested rule establishes a tradable edge across the four pairs. Keep the finding as a descriptive benchmark and leave validation and holdout closed. If the owner wants one more test, freeze one previous-parent context filter for the extreme limit, require strict fills, and evaluate it on fresh sessions before considering a strategy.

## Test D, independent edge fade

Dev only, June 2010–December 2021, in-sample. Discovery ends in 2016 and confirmation is 2017–2021. I wrote and launched the runner from the spec before opening Claude’s edge-fade code or results. Both sides and each stage are independent orders. My runner uses the scheduled parent open and an observed kth child-close minute, cancels at roll or cutoff, credits favorable opening gaps, and flattens at the first eligible open at or after 15:10 CT. Timed exits in missing minutes use the last eligible close as a mark.

All 48 count and mean comparisons are in [round2_cells.csv](round2_cells.csv). Deltas below are mine minus Claude’s over all stages and both fill rules for a pair. The mean deltas span both exits.

| Pair | Fill-count delta | Gross mean delta, ticks |
|---|---:|---:|
| 4h/1h | −674 to −130 | −0.0359 to +0.0339 |
| 1h/15m | −1,953 to −658 | −0.0072 to +0.0142 |
| 15m/5m | −7,000 to −2,863 | +0.0014 to +0.0105 |
| 5m/1m | −19,322 to 0 | −0.0001 to +0.0092 |

The largest count difference is 5m/1m k=2 touch at parent end, 916,162 at +0.465 ticks versus 935,484 at +0.456. For k=1 the parent-end counts agree exactly. Touch is 1,156,320 at +0.413 ticks and strict is 893,126 at −0.411. The eight independent mirrored paths give +0.356 and −0.378 respectively for those cells. Across all cells the mirrored touch means are +0.297 to +0.738 ticks and strict means are −0.594 to −0.107.

With day clusters and discovery BH over 48 cells, 26 gross tests reject zero and 24 reject their mirrored benchmark in a separate 48-cell diagnostic. Fifteen positive gross cells pass discovery BH, the confirmation sign and nominal p gate, both sample-size gates, and 9 of 12 yearly signs. All fifteen use touch. Confirmation touch peaks at +0.382 ticks and every strict cell is negative (−1.832 to −0.583). Zero cells clear D’s cost gate. Overlapping trials measure per-fill expectancy.

## Code audit

- **D, delayed child close.** On June 8, 2010, UTC, the 04:20 parent opens with high 7,178 ticks. The 04:21 child-close minute and 04:22 are missing. Claude places a k=2 sell before the 04:23 bar, whose open/high are 7,180/7,188. The strict fill earns −5 ticks at the 04:24 close of 7,185. Under the repository’s candle availability convention the 04:23 close is the earliest delayed confirmation, and the first eligible fill is on 04:24, at 7,186 for +1 tick. My run skips the delayed close.
- **D, roll selection.** Claude requires the whole parent to stay in one contract before submitting an order. In a 17:00 CT 4h parent rolling at 19:00, a k=1 sell at 100 that first trades through at 18:30 and closes at 98 before the roll earns +2 ticks. Claude’s mask deletes it. Conversely B can use mixed-roll highs and lows. Its 4h filter admits 22 such state observations out of 56,335 before self-mirrors are excluded. For the Nov 19, 2010 02:59 UTC signal, the forming high is 8,307 ticks across CLZ0 and CLF1 versus 8,250 before the roll.
- **D, cutoff.** In a synthetic 15:05–15:10 CT tape with a 100-tick short filled at 15:06 and a timed exit after cutoff, Claude exits at the 15:09 close of 95 for +5 ticks. The engine’s 15:10 open of 98 gives +2 ticks. B/C’s close-only return measurements use the earlier mark by design.
- **B and lead, barrier null.** Start at 101 with barriers 97 and 102. A one-step fair ±1 walk hits the upper barrier half the time and has no hit otherwise. Claude drops the no-hit half and reports 100% against the analytical 80%, creating a +20-point residual in a fair walk. The resolver also discards all double hits, including an open at 97 followed by a high of 102, where the lower break is already known. Lead’s matched coins show an average residual of −0.17 to −0.33 points across the four pairs.
- **B/C and D, inference.** Claude applies BH to pooled 2010–2021 t values and drops B/C cells with fewer than 300 total or 50 observations per split. D’s published BH likewise uses pooled returns against zero. A touch null can be positive and a strict null negative even with no directional edge. Compare actual gross ticks with costs and use matching fill rules on surrogate paths to test for directional edge.
- **B indexing.** Signed 8-bit arithmetic wraps the four-letter code and produces 1,608 negative published keys. The signed mirror ordering still identifies unique pairs, and the label decoder wraps the top digit consistently. This changes side orientation for some canonical labels. I found no merged states or future price leakage in the forming-parent cumulative extremes.

## Claude’s claims

1. **Range extension below the coin.** Concede for prefix extension versus the independent-minute mirror. Both extremes are already final at the last eligible stage in 40.2%, 52.8%, 43.8%, and 64.4% of parents versus 34.2%, 44.4%, 37.0%, and 59.9% in pair order. The separate parent-range / average-child-range ratios are 2.057/2.060, 2.021/2.044, 1.756/1.779, and 2.389/2.459 (real/coin). The 4h ratio difference of 0.003 is smaller than the 0.005 between-draw SD. The prefix result is the stronger common finding.
2. **Reversion spread over scales.** The 4h final-stage gap shrinks as aligned blocks lengthen (6.0, 5.2, 4.5, 2.5 points at 1m, 5m, 15m, 60m). That shows sensitivity to how much dependence the mirror preserves. When a whole parent shares a sign, the unsigned within-parent statistic is invariant by construction (5m/1m matches exactly at 5m, 15m, 60m). Separate mechanisms at different scales and short-run effects propagating through larger candles are both compatible with this test.
3. **No tested child-close rule passes all four and pays costs.** Concede. B has 3,172 reported rows and 38 common states per return horizon. Reapplying discovery BH with omitted slots at p=1 across the 4,320 directional state/outcome slots, 176 rows survive. Using Claude’s published late t and yearly sign summaries, at most two pairs pass per rule. Even without significance gates, the best common-sign weakest-pair confirmation means are 0.163 and 0.128 ticks for the child and parent return horizons. The post-hoc one-sided-run lead has positive barrier residuals but the 4h fade returns −0.32/−2.07 ticks over the two horizons. Codex’s best discovery fade also reversed on both coarse pairs in confirmation.
4. **Child-close entries can miss an extreme.** Concede. My first round uses the parent prefix in its signals and pools stages and prior-parent regimes in the return estimates. D addresses limit-entry price and stage. Claude’s B addresses parent context at child-close entry. Their interaction remains untested. D’s negative strict fills rule out the unconditional fade under this protocol.

Reproduce with `ulimit -v 3500000` and `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m studies.hl_nesting.codex.round2_edge`.
One-minute OHLC leaves queue priority and execution at missing timestamps unresolved. The audit used dev only.

# Study: the four cases, opened downwards

Status: closed 2026-12-29 after 3 rounds, swings included (each declared before its run). Result: `studies/four_cases/JOINT_VERDICT.md`. Dev only, no strategy.

## Owner's idea
Against the previous complete candle, a new candle can only do one of four things: **1** break neither side, **2** break only the
high, **3** break only the low, **4** break both. Take all candles of one case, open them on the next lower timeframe and look for
what they share; if nothing, go one lower (1h -> 15m -> 5m -> 1m). Highs and lows only; an equal high or low is not a break.
Swing highs/lows as extra confluence: a later session, not here.

## From description to use
The case is known only when the candle ends. "Case 2 hours often have a 15m that breaks up" is true by construction. So:
**live question: given the lower-timeframe path so far, which case will it be, and does price then move enough to trade?**

Chains: 4h>1h>15m>5m, 1h>15m>5m>1m, 15m>5m>1m, 5m>1m. The 13:00 CT 4h block (3 hours) is left out.
Decision times: parent open (k = 0) and each child close (k = 1..N-1). State, one depth at a time:
- d0: the case so far (k = 0: the previous parent's case)
- d1: + case of every child so far (k = 0: the children of the previous parent)
- d2: + cases of the last 3 grandchildren; d3: + cases of the last 2 great-grandchildren
Rare states fall back on the depth above (shrinkage, 50 pseudo-counts; 200 for ticks). Up/down mirrored states are pooled.
Learn on 2010-06..2016, judge on 2017..2021.

## Claude tests
- **F0 base rates**: the four cases per timeframe, by previous case, and for 1h by Malaysia hour; both periods.
- **F1 which case?** Log-loss on 2017-21 by depth. Compared with the same table learned on *coin* paths (1m bars mirrored
  up/down at random) and applied to the same real candles. If the coin table predicts as well, the pattern is arithmetic
  (a high already broken stays broken), not CL behaviour.
- **F2 does it pay?** Same states, learned mean move to the parent's end; trade its sign on 2017-21, all states and the
  strongest 10% (cut-off set on discovery). A random walk gives 0.
- **F3 the moment of case 2** (mirror: 3): at the close of the first 1m bar that breaks the previous high, the low unbroken.
  By child number and case of the last complete child: stays case 2 or becomes 4, and ticks to the parent's end. BH 5%.

## Pass
Same rule on all 4 timeframes chains, 2017-21 gross >= 1.4 ticks (0.4 fee + 1 spread), p < 0.05, discovery same sign. A result on one
timeframe only is a fail for this question.

## Round 2: every path, listed (declared 2026-12-29 before its run; owner asked)
Row = parent chain x children closed so far (k = 1..N-1) x parent's case so far x the ordered cases of children 1..k (each against the
candle just before it; child 1 against the last child of the previous parent). Up/down mirrors pooled: a row is shown in the version with
the high broken (or, when neither or both sides are broken, the version whose first one-sided child is "high only"); a path equal to its own mirror has no
direction. No model, no smoothing: raw counts. The 13:00 CT 4h block is not listed as a parent but is a valid previous candle.
Per row, 2010-16 and 2017-21 separately, real beside 8 coin paths:
- final case %; next child's case %;
- ticks from the next bar's open to the next child's end and to the parent's end (flat 15:10 CT), + = up in the shown version.
**Consistent** path = same (case so far, path) with n >= 100 per period on every chain that can have it (k <= 2: four chains, k = 3: 4h, 1h, 5m; k = 4: 5m only, so
never counts), and same sign of ticks in both periods on all of them. **Pays** = consistent, 2017-21 >= 1.4 ticks gross on each, BH 5% on 2010-16 over
all rows with a direction. The number of consistent paths is compared with the number the coin paths give.

## Round 3: add the owner's swing (declared 2026-12-29 before its run; dev, in-sample)
Swing = the parent timeframe's latest confirmed swing high (mirror: swing low) from `cltester.swings.swing_state`, read at the last 1m bar
**before** the parent opens and frozen while it runs. Same contract as the parent, otherwise the candle is left out.
**Moment**: the first child close at which the parent has broken only the previous high (case 2 so far; case 3 mirrored). Entry: next bar's
open. For that moment the swing high is one of:
- **taken now** (the one yes): no candle after the swing candle had gone above it before this parent opened, and this parent has;
- **still above**: not yet broken by this parent or before;
- **old**: already broken before this parent opened.
**Primary**: 4 chains x 3 classes x 2 exits (parent end; one parent length after entry, flat 15:10 CT) = 24 cells, plus the final case % per class.
**Secondary**: the same at every child close k with case 2 so far (72 cells), and **the moment itself**: entry at the open after the first 1m bar that trades above
an unbroken swing high inside the parent (8 cells), low side state ignored.
Learn 2010-16, judge 2017-21, BH 5% over all 104 cells on 2010-16. Beside 4 coin paths with swings recomputed on the coin.
**Pass**: one class and exit with the same sign on all 4 chains in both periods, judge p < 0.05 and >= 1.4 ticks on each. A one-timeframe result is a fail.
Codex may add ONE rival swing feature, declared in its own plan first; its cells join its own count.

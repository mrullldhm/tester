# M03: result (2026-12-30)

Map of 70 cells, US hours (next moves inside 08:30-14:30 CT), 2010-06..2017, in-sample. Codex and Claude coded it separately: same
counts and correlations, intervals within 0.0024. Table: `../results/M03.csv`. Codex's reading: `../codex/M03/interpretation.md`.

| Next move | Pairs | Largest abs(r), single past window | Verdict of the 9 single windows |
|---|---|---|---|
| 5 minutes | 136,219 | 0.027, reversal | all CLOSED |
| 15 minutes | 45,432 | 0.020, reversal | all CLOSED |
| 30 minutes | 22,708 | 0.017 | all CLOSED |
| 60 minutes | 11,334 | 0.018 | all CLOSED |
| 120 minutes | 5,647 | 0.047 (last day's move) | all CLOSED |
| 240 minutes | 1,879 | 0.040 (last day's move) | 8 CLOSED, last day UNRESOLVED |
| 360 minutes | 1,848 | 0.038 (last day's move) | 7 CLOSED, 1 day and 5 days UNRESOLVED |

Limit: 0.10. A trader needs about that much to reach the wall when betting only on the strongest fifth of signals.

## The one LEAD was made by our ruler

All past moves together -> next 240 minutes gave r = -0.116: the forecast was right backwards. `measurements.csv` keeps the verdict
MAP-LEAD as the code wrote it, but the lead is **withdrawn**. Each year was predicted from all other years; a year with a high average
leaves a low average in its training years, so noise alone gives a negative correlation. Test D02 (`../diagnosis/d02_loyo_bias.py`), rule
set before running: with the link broken by shifts of 60 days or more, r <= -0.116 comes up in 3.7% of cases, limit 0.7%; noise averages
-0.04. The intervals of the "all together" cells at 240 and 360 minutes are therefore not usable. Neither agent saw this in review.
M02 used the same scheme; at 30 minutes the bias is only about -0.006.

## The three questions

1. **Why nothing, structurally?** In US hours CL's own past, in a straight line, explains at most about 0.2% of the next move (r = 0.047).
   Betting on more history or another window length does not change the order of size.
2. **Which belief is disproved?** "We only picked the wrong window." No window from 5 minutes to 20 days is near the need for the next 5 to
   120 minutes.
3. **What is structurally different next?** See M05: not another window, but the three quarters of the day never looked at.

## A belief nobody had questioned: US hours

All 16 models, M01, M02 and M03 cover 08:30-14:30 CT. "Edges sit in US hours" came from older pattern studies. Yet moves of 2 to 4 hours
outside US hours have the size the wall likes best, 25-48 ticks, at about the same spread (`../results/session_moves.csv`).

## M05: terms fixed now, before it is written

- One map for the hours before 08:30 CT, clock blocks frozen first, next to a US benchmark scored the same way. Forecasts that combine windows are
  fitted forward only, and the ruler is run on shifted data before it is run on real data.
- The skill needed is worked out for these hours (cost, frequency, loss limit), not copied.
- If every upper bound lies below it: research on direction from CL's own past price ends for good. If it is not precise enough: it ends too, recorded as
  INCONCLUSIVE. No second try with other hours.
- Only a lower bound above the need, with the same sign across years, may lead to a strategy, and that is developed on data not used here.

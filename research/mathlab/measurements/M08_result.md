# M08: result (2026-12-30). Deep combinations, extremes, order of events, hidden regimes

**No LEAD among 140,376 numbers. Overall INCONCLUSIVE**, because many deep combinations cannot be judged on seven years. Ordered by the owner. 2010-2017, in-sample; 2018-2021 was not opened. Codex and
Claude coded it separately: all counts, skills and standard errors agree to 1e-6. Tables: `../results/M08_verdicts.csv`, `M08_top.csv` (60 most unusual); everything in `data/mathlab/M08_full.parquet`
(local, rebuilt by `measure_deep.py`). Codex's reading: `../codex/M08/interpretation.md`.

| Family | Judged | Most unusual result, standard errors | Typical for pure luck | Needed for a LEAD |
|---|---|---|---|---|
| Four conditions (30 minutes only) | 90,040 | 6.1 | 5.6 | 7.3 |
| Three conditions | 41,305 | 5.5 | 5.1 | 7.1 |
| Simply buy or sell under one or two conditions | 1,722 | 3.0 | 3.6 | 5.0 |
| Extremes of a condition | 1,036 | 4.4 | 4.0 | 5.4 |
| Order of events | 144 | 2.8 | 3.0 | 4.4 |
| Hidden regimes (hidden Markov model) | 24 | 1.8 | 2.2 | 3.8 |

"Typical for pure luck" = the median of the most unusual result in 400 histories without any link.

## What is settled and what is not, share of judged numbers that are CLOSED

| Family | 30-minute moves | 2-4 hour moves |
|---|---|---|
| Hidden regimes | 100% | 58% |
| Extremes | 534 of 536 | 45% |
| Buy or sell, one or two conditions | 100% | 36% |
| Three conditions | 51% | 0% |
| Order of events | 34% | 0% |
| Four conditions | 6% | not measured |

- 30 minutes: planted effects of 0.25 were found in 60-100% of tries (three and four conditions) and 100% (hidden regimes of 20 days). An effect of 0.16 in three or four conditions could have been missed.
- 2-4 hours: three conditions and most hidden regimes could not be judged. CLOSED for a hidden-regime model there means the model earns too little, not that no regime exists.

## The three questions

1. **Why nothing?** The best of 140,376 is as unusual as the best of a history in which nothing is linked. That is what luck looks like when one searches this widely.
2. **Which belief is damaged?** "The rule is there but needs more conditions or a hidden regime", for half-hour moves. For 2-4 hours it is untested in effect, not disproved.
3. **What is structurally different next?** Not more depth. Each added condition halves the rows, and slow states (stocks, volatility) change only a few times in seven years, so a deep corner holds a handful of
   separate episodes. Depth asks for data this sample does not have.

## A warning worth keeping

The most unusual rule was: Europe session, 30 minutes, fade the move since 17:00 when stock volatility is high, the front month is cheap against the next, stocks are high and news is due. 1,297 cases, skill 0.11, 6.1 standard errors. Tested alone it
would look like a certainty. In a search this wide, luck produces about 5.6 as a matter of course.

## End

By the spec, 2010-2017 is now spent for the subject "CL's next move from its own past and these twelve states", whatever the outcome.

# M07: result (2026-12-30). The four gaps, covered in one look

**CLOSED: all 1,446 numbers.** Ordered by the owner. 2010-2017, in-sample; 2018-2021 was not opened. Codex and Claude coded it separately: same counts and skills, intervals within 0.004.
Table: `../results/M07.csv`. Codex's reading: `../codex/M07/interpretation.md`.

| Gap | Numbers | Largest skill found | Furthest any interval reaches | Needed |
|---|---|---|---|---|
| Two conditions combined (66 pairs of 12 states) | 1,188 | 0.052 | 0.134 | 0.16 |
| Regimes marked by outside information | 1,026 | 0.052 | 0.134 | 0.16 |
| Nights (Asia, Europe) | 964 | 0.043 | 0.128 | 0.16 |
| 2-4 hour moves | 723 | 0.052 | 0.134 | 0.16 |
| Slow regimes there too ("what paid in 20 / 60 days") | 24 | 0.031 | 0.099 | 0.16 |

(The rows overlap.) No interval excludes zero. 96% of them stay even inside 0.10.
Outside information used: oil and stock volatility indexes, the dollar, the gap between contract months, crude stocks against normal, scheduled news days.

## How much this "no" is worth

- Effects of 0.16 planted into the data as a pair or a single state were seen in all six groups, every time.
- The first design failed exactly this test (a planted 0.25 came out as 0.05) and was thrown away before the look.
- The interval width comes from 200 histories without a link, so that only 5% of such maps show anything. It was set before two definitions were tidied up (rounding of ties, windows without
  bars); the largest change in any skill from that was 0.004.

## The three questions

1. **Why nothing?** Following or fading the past move pays about the same, close to nothing, on both sides of every state and pair of states we could name.
2. **Which belief is damaged?** "A dynamic model that reads volatility, regime or conditions will find when to follow and when to fade", for these twelve states.
3. **What is structurally different next?** Only something that is not yet in the inputs: another observable, or other account terms.

## Not covered, and why it stays so

Three or more conditions at once; effects at both extremes of a state with the opposite in the middle (they cancel in a split at the median); hidden regimes that depend on the
order of events; opposite effects at 2 and 4 hours. A hidden-regime, tree or neural model could look for these on the same inputs. We do not run it: not because this
result excludes them, it does not (Codex's correction), but because the budget for these years is spent and such a model has far more freedom to find luck.

# M01 and M02: result (2026-12-30)

Both IMMATERIAL. Codex and Claude coded it separately: same counts and means, intervals within 0.011 ticks. In-sample, 2010-06..2017.
Table: `../results/M01_M02.csv`. Codex's reading: `../codex/M01/interpretation.md`.

| Next half hour, in the direction of the last one | Pairs | Average, ticks | 97.5% interval | Skill | Skill at the upper end |
|---|---|---|---|---|---|
| after a wide half hour | 8,214 | +0.71 | -0.05 to +1.47 | 0.025 | 0.05 |
| after a narrow half hour | 12,134 | +0.15 | -0.39 to +0.69 | 0.006 | 0.03 |
| strongest 20% by six known states | 4,067 | +0.50 | -0.44 to +1.43 | 0.019 | 0.05 |

Break-even is 2.4 ticks. The wall for a 1 CL strategy is a skill of about 0.16.

## The three questions

1. **Why nothing, structurally?** The average was near zero because the effect is small in every state, not because two large effects
   cancel. Even the most favourable end of the intervals is a third of the wall.
2. **Which belief is disproved?** "A filter will bring out the hidden trend or reversal in half-hour moves", for the filters measured:
   range, volume, spread, straightness of the move, direction of the day, oil report, block of the day.
3. **What is structurally different next?** Two questions about information, not about rules: at which horizon could CL's own past carry
   enough skill at all, and does information from outside the price (what the market expected of the oil report) carry any?

## What this does not show (Codex)

- Curved relations, combinations of states, buying and selling apart, or an effect at a single clock time could still exist.
- The M02 interval leaves out the uncertainty of fitting and ranking, so it is too narrow.
- At a cost of 1.4 ticks the upper ends (1.47 and 1.43) just reach break-even. They do not reach the wall.

## Outside check

Baltussen et al. (2021), full samples: the day's return explains 2.45% of the last half hour in stock index futures and 0.15% in
commodity futures. As a correlation, the same scale as skill for small effects, that is about 0.16 and 0.04. So the skill this
account demands of CL is about what the best published intraday effect has in stock indexes, and four times what it has in commodities.

## Dispute: what comes next

| | |
|---|---|
| Claude | M03: a map of skill from CL's own past at every horizon, from 5 minutes to 20 days |
| Codex | the oil report surprise first; a map rewards imprecise cells and may be a disguised search |
| Settled by | arithmetic: with one observation a day there are about 1,940, standard error of skill 0.023, so even daily cells can exclude 0.10-0.16. The search danger is real |
| Outcome | M03 is worth doing because it is free and precise enough, on Codex's terms: it speaks only for the listed predictors, and an open cell may be developed only on data not used for the map. At the same time, check without cost whether forecasts for the oil report can be had |

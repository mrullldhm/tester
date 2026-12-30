# Blind plan — ordered paths and persistence across scales

Dev only, in-sample. Fit on CME trading days from June 2010 through 2016. Open the
2017–2021 score once with the rules below frozen. Keep Claude's code and output
closed until the scores are saved.

**Hypothesis.** Sequence and persistence matter beyond the parent case so far.
Two parents can have the same broken sides after two children, yet reach that
state by different paths. A lingering one-sided state may be more likely to
stay one-sided on CL than on independently sign-mirrored minutes. Its final
case can be easier to predict without yielding enough directional ticks.

| Parent | Walk down by one timeframe at a time |
|---|---|
| 4h | 1h → 15m → 5m |
| 1h | 15m → 5m → 1m |
| 15m | 5m → 1m |
| 5m | 1m |

Every frame uses the same strict high/low comparison to its immediately
preceding clock candle (inside, high only, low only, outside). Use the 17:00 CT
session grid, omit the 13:00 CT shortened 4h block, and never form a case across
contracts or a missing scheduled predecessor. At parent open and each
nonfinal direct-child close, predict the final parent case:

- D0 uses the two previous parent cases in order and, after the open, the
  current parent's case so far. Fit each decision age separately.
- D1 adds the complete ordered direct-child case path, with the entire previous
  parent as the path at open. D2 adds the last two grandchildren inside the last
  included child, and D3 the last two great-grandchildren inside the last of
  those grandchildren. For common samples require the path to be observable at
  maximum depth. No close, open, swing, or volume is a predictor.
- Pool up/down reflections. Use multinomial counts with 50 pseudo-observations
  at each depth from the shallower estimate and 200 for mean ticks. At D0 use
  zero ticks and uniform probabilities over mechanically reachable cases
  (all four at open) as priors. Feed the same information to the real and coin
  fits. Unseen keys inherit the prior.
- Coin: fixed seed 29122026. Independently multiply each 1m OHLC displacement
  from the preceding close by +1 or −1, swapping high/low on reflection.
  Rebase at session and contract boundaries with the opening print as anchor.
  Use the same timestamps and eligibility. Fit on discovery coin candles and
  predict real 2017–21 candles, alongside the discovery-real fit. Compare
  reachable-uniform, real and coin log loss. Compare real versus coin remaining
  outside probability conditional on a one-sided parent at the first direct
  child close. For this last comparison score each tape's own one-sided rows,
  using the same information and equal weight per row on each tape.
- Use observed scheduled start and end minutes for parents and case references
  and an observed scheduled decision close. Interior minutes with no prints
  are allowed. For an evaluable outcome require the parent end on the same
  contract. Count complete-case attrition by decision age. At the open use the
  print at the open as the entry mark. At child close use the immediately
  following minute's open, requiring that print for the return. Exit at the
  scheduled parent-close print. Score return marks only for parents closing by
  15:10 CT. These are overlapping opportunity marks without a limit fill
  simulation. Deduct 1.4 ticks round trip for the economic screen.
- At each depth take the sign of discovery mean ticks for every nonzero score
  and separately for scores at or above the discovery 90th percentile of
  absolute score at that age (ties included, zeros skipped). Report discovery
  fit marks as an in-sample sign check. Pass only if the same depth and
  selection earn at least 1.4 gross ticks, discovery mean is positive, and
  2017–21 day-clustered two-sided p and BH q are below 0.05 on all four chains.
- Freeze four BH families at 5% on the 2017–21 score: 13 real/coin loss
  comparisons, 9 adjacent-depth loss comparisons, 4 one-sided outside-rate
  differences, and 26 gross-return cells versus zero. No per-key claims.
  Report day-clustered SE with a normal approximation. The sign-mirror
  comparison is conditional on the shared tape and fixed draw.

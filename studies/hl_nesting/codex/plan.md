# Frozen test plan

CL 1-minute data via load_period("dev"). Split by CME trading day. Discovery is June 2010 through
December 2016. Confirmation is January 2017 through December 2021, run once with the same cells and
the signs fixed by discovery. No strategy orders.

## Observations

Build the 4h/1h, 1h/15m, 15m/5m and 5m/1m candles with build_candles. Ignore the 13:00 CT
4h block. At each on-time child close, use the prefix starting at the scheduled parent open.
Require exact scheduled first and last 1m timestamps for each child in that prefix, with no
missing child slots or trading-day/contract change. Missing minutes inside those endpoints are
allowed. Exclude delay-confirmed children. Future children never determine eligibility.
A prefix's high and low are the extremes of its children. All takes use strict inequalities.

| Rule | Eligible stage | Positive direction (short is the high/low mirror) |
|---|---|---|
| New record | 2 onward | Latest child raises the prefix high without lowering the low |
| Low before high | 2 onward | First occurrence of the running low precedes first occurrence of the running high, in different children |
| Failed extension | 3 onward | Penultimate child made a new low only vs its earlier prefix. Latest child raises the penultimate high without lowering its low |
| Inside compression | 3 onward | Penultimate child made a new high only vs its earlier prefix. Latest child stays within the penultimate range, at most half as wide. Penultimate range must be positive |

Same-child extreme order is neutral, even when the minute bars could establish order. Signs
specify continuation or reversal as stated. Conditions may overlap. A negative common discovery
sign can nominate the opposite direction without adding a test because the tests are two-sided.

## Tests and decision rules

- **32 directional cells.** Four rules × four pairs × two close-to-close horizons, one child and
  one parent in wall-clock minutes. Entry is the 1m close at the child's avail. Enter before
  15:10 CT. Exit at the last available bar close at or before the horizon and 15:10 CT, within
  the same CME day and contract run. If none follows entry, score zero. Measure signed ticks
  against the zero-return martingale null. Cluster by trading day, including overlapping signals.
- **16 geometry cells.** Four rules × four pairs. Test unsigned firing rates among eligible
  stages vs 64 independent 1m sign-mirrored paths per split, with seed 29122026 for discovery and
  29122027 for confirmation. Reflect each minute's high, low and close around the previous
  original close, then stitch its signed increments to the simulated previous close. Reset at
  trading-day and contract changes, using the first minute's close as the initial origin.
  Keep candle membership, clock and eligibility fixed. Compare the observed rate minus the mean
  surrogate rate, in percentage points. Cluster by trading day using paired day-level differences.
- **48 cells per split.** Two-sided cluster t tests with G−1 degrees of freedom and CR1 factor
  G/(G−1), G = days contributing observations. BH at 5% over all 48 discovery cells. Also report
  BH over all 48 confirmation cells; nominal confirmation p < .05 is the replication gate.
  An untestable cell counts in its BH family with p = 1. Report all fixed cells, including misses.
- A consistent effect requires the same discovery sign, discovery q ≤ .05, same confirmation
  sign and confirmation p < .05 in each of the four pairs. Also require each pair to have at least
  300 signals in each split (eligible prefixes for incidence) and the same sign in at least
  9 of the 12 calendar years, counted separately by pair and combining the splits for this gate.
  Geometry alone is supported when an incidence effect meets the gates and neither directional
  horizon for that rule does. A directional rule clears the cost screen only with at least
  1.4 gross ticks per pair in confirmation (0.4 tick fee plus about 1 tick spread).
- Report the best candidate among survivors by weakest-pair confirmation gross ticks. For context
  if none survives, show the directional rule/horizon with the largest weakest-pair discovery
  mean in its common direction, among rows with a common discovery sign. No candidate if none
  shares a discovery sign. This descriptive ranking adds no test.

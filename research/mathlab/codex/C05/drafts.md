# C05 breaker draft

## Sample audit

In UTC, OHLCV `ts_event` labels the minute open. BBO `ts_recv` labels the minute end. For bar t, use only the unique same-`raw_symbol` snapshot with `ts_recv = open(t)+60s`, after both aggregates arrive. Apply that join to every feature minute. Never use the next snapshot or fill at the signal snapshot. BBO `ts_event` timestamps the last sale. A trade-only minute can carry the prior quote, and a quote-only minute can carry the prior sale. In the sample, 8,331 last-sale timestamps lagged the snapshot by more than 60 seconds. That measures sale age. Quote age is unidentified. [BBO schema](https://databento.com/docs/schemas/bbo) · [OHLCV schema](https://databento.com/docs/schemas/ohlcv)

160,000 quotes, zero crossed, 906 locked, one missing side. Eight of 151,273 overlapping front bars lacked an exact same-contract quote. Reject missing, duplicate, locked/crossed or zero-size snapshots. Across six Chicago clock buckets from 08:31 through 13:30, valid weekday spreads had median 1 and 95th percentile 2 ticks. Single-second sizes can flicker with cancellations and replenishment. This sample has minute snapshots only. Average minutes to test persistence.

Six of 138 overlapping UTC dates had a nonadjacent pair, including CLQ0/CLN0 on June 21. Require the next consecutive delivery month, including December–January. Join bars by exact UTC open and keep each leg's contract constant throughout the window. Reject gaps and rolls.

## Ranked candidates

Use C03 timing, ticks, stops, one-lot limit and exit conventions. Evaluate once at 10:29 CT using 10:00–10:29. Require all inputs. Trigger on `abs(X) > past Q80(abs(X))` using C03's previous 60 trading days, minimum 40 valid. Sides below are fixed by mechanism. Each targets roughly 50 trades/year (30–100), with at least 120 discovery fills required. Gross means below are conjectures. Check counts and unsigned move sizes before freeze.

1. **Next-month lead**, 90 minutes, 9 ticks. `S(t)=C(t)-C_next(t)`, `D=C(10:29)-C(10:00)`, `N=C_next(10:29)-C_next(10:00)`. Set `X=S(10:00)-S(10:29)` if `abs(D)<=abs(N)/2`, else zero. Side `sign(X)`. Deferred repricing can lead the front on shared supply news. Front bars omit the deferred price.
2. **Persistent displayed depth**, 60 minutes, 8 ticks. `X=mean_t[(bid_sz(t)-ask_sz(t))/(bid_sz(t)+ask_sz(t))]`. Side `sign(X)`. Persistent depth can absorb selling on the thick side and leave less resistance on the thin side. Trade bars omit resting size.
3. **Order-count disagreement**, 30 minutes, 7 ticks. `X=mean_t[(bid_ct(t)-ask_ct(t))/(bid_ct(t)+ask_ct(t))-(bid_sz(t)-ask_sz(t))/(bid_sz(t)+ask_sz(t))]`. Require positive count denominators. Side `sign(X)`. Broader displayed participation may outlast concentrated size. Bars omit both counts and size. Refuse: snapshots cannot identify independent orders' owners or persistence, and the horizon magnifies execution risk.

## Quote stress

Keep legacy stress binding. With owner approval, freeze an additional adverse quote check. For side `s=±1`, let `q(+1)=ask`, `q(-1)=bid`. For engine entry/exit prices `E,Z` in ticks use `E'=s·max(sE,sq_entry(s))+s`, `Z'=s·min(sZ,sq_exit(-s))-s`. Use the execution bar's opening-boundary quote for open or intrabar events and its closing-boundary quote for close exits. These snapshots price a surcharge on the engine fill. They cannot establish an executable intraminute quote or queue position. Enforce the original limit and expiry. Invalid quotes on legacy-stressed fills block quote clearance.

Keep the $4.04 fee, both one-tick penalties, execution timing and stops, trade/year and best-five-day gates, block/Holm thresholds, trial ledger and phase budget. Discovery still needs ≥120 fills, ≥5/7 positive full years, positive net excluding the best five days and Holm-adjusted p ≤0.10 with 10-day blocks. Confirmation retains the existing minimums and cohort alpha schedule. Require both results to pass. Keep C01–C04 closed.

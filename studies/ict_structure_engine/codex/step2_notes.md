# Step 2 setup replay

## Pine differences

- **Warmup and ATR** (619–628). Arming starts at zero-based bar 50. Before ATR(50) is seeded, zone logic uses true range, so early pools, blocks and gaps can survive into warmup completion. The risk ATR fallback is zero before its seed.
- **Order blocks and breakers** (877–905, 1428–1445, 1498–1523). Breakers are excluded from overlap suppression. A flip changes the side used by the pending setup’s opposite-CHoCH check and resets zone birth while preserving queue position. Expiry still wins. A flip without a veto clears the setup as broken. The CSV side is the side at arming.
- **Retests** (1019–1046, 1498–1523). A first FVG touch that closes through the distal edge clears the setup as broken. A qualifying touch can still reach the location check on the bar that fills or evicts its gap.
- **4h timing and price precision** (614, 638, 779–780, 1437–1444). Pine maps the previous 4h block into the first 5m bar of the new block, including a shared boundary. ATR-capped OB edges can be fractional ticks. Stops use Pine’s tick-floor/tick-ceil tolerance (357–358, 1707–1718).

## Port choices

- Used the README’s working pivot tie rule (older ties allowed, newer ties rejected). The owner variant uses one structure for external and internal events, remembers broken marks by pivot candle, and adds pools only for a new latest pivot on each side. Owner 4h reads the prior available minute at the 5m open.
- Used CME trading days and Monday-start trading weeks for local levels, New York killzone membership transitions, and 17:00 CT-based 4h blocks. TradingView pivot tie behavior, feed rolls and holiday/session alignment remain unverified.
- Output times are the 5m clock-bucket opens in UTC. The last completed candle timestamps any still-open setup. Evaluated signals at candle availability and compared raw symbols at the sweep and signal availability minutes. Included rolled and next-session signals. Stopped at Pine’s setup signal layer, before trade-plan and position gating.

## Counts by UTC arming year

| Version | Year | Signal | Location | Expired | Opposite | Broken | Replaced | Open |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| owner | 2010 | 63 | 68 | 13 | 68 | 17 | 0 | 0 |
| owner | 2011 | 126 | 104 | 19 | 190 | 37 | 0 | 0 |
| owner | 2012 | 121 | 109 | 24 | 188 | 34 | 0 | 0 |
| owner | 2013 | 94 | 111 | 30 | 177 | 25 | 0 | 0 |
| owner | 2014 | 111 | 106 | 30 | 161 | 34 | 0 | 0 |
| owner | 2015 | 95 | 86 | 23 | 155 | 30 | 0 | 0 |
| owner | 2016 | 100 | 96 | 24 | 179 | 22 | 0 | 0 |
| owner | 2017 | 92 | 93 | 18 | 143 | 17 | 0 | 1 |
| script | 2010 | 29 | 38 | 18 | 33 | 15 | 0 | 0 |
| script | 2011 | 57 | 72 | 47 | 55 | 16 | 0 | 0 |
| script | 2012 | 69 | 73 | 36 | 60 | 22 | 0 | 0 |
| script | 2013 | 73 | 51 | 38 | 52 | 11 | 0 | 0 |
| script | 2014 | 66 | 62 | 39 | 48 | 16 | 0 | 0 |
| script | 2015 | 62 | 54 | 52 | 46 | 14 | 0 | 0 |
| script | 2016 | 56 | 59 | 41 | 54 | 11 | 0 | 0 |
| script | 2017 | 53 | 37 | 37 | 50 | 15 | 0 | 0 |

One signal per version had `roll=1`. No signal completed in the next session.

## Look-ahead tests

`step2_setups.py --check` rebuilds indicators, swings and setups from each minute prefix. It compares every field with the full replay at that cutoff, with a still-pending row marked `open` as of the last completed 5m candle.

All four cutoffs matched in both versions. Cutoffs are inclusive 1m bar opens in UTC.

| Cutoff | Owner rows | Script rows |
|---|---:|---:|
| 2010-06-07 06:39 | 1 | 1 |
| 2011-03-07 09:35 | 310 | 172 |
| 2014-04-08 08:55 | 1,747 | 931 |
| 2016-07-13 02:07 | 2,691 | 1,448 |

The full replay and prefix checks ran in one Python process with peak RSS of 1,245,056 KiB.

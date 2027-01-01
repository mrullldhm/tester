# Step 4 blind replay

The ruler used control trades for the full setup of each version. The null gate is 30–70 alarms and the planted gate is at least 800 detections per 1,000 trials.

| Version | Matched sets | Null alarms | Planted detections | Gate |
|---|---:|---:|---:|---|
| owner | 781 | 47/1000 | 993/1000 | Pass |
| script | 454 | 48/1000 | 871/1000 | Pass |

| Version | Run | Signals with fewer than five filled controls |
|---|---|---:|
| owner | full | 12 |
| owner | sweep | 30 |
| owner | killzone | 29 |
| owner | displacement | 29 |
| owner | location | 20 |
| script | full | 6 |
| script | sweep | 21 |
| script | killzone | 12 |
| script | displacement | 7 |
| script | location | 13 |

## Interpretations

- The frozen 1m trade rules take precedence over the README’s original Pine exits. The availability timestamp is the 1m bar open written as `end_ts`. The next observed minute must be in the candle’s session and before 1330. The first five clock minutes after availability are eligible for entry, with the engine’s contract and day boundaries.
- For sweep removal the anchor is exactly 20 observed 5m candles before CHoCH. The original gap rule still excludes the anchor bar, the zone rule includes it, and the roll check uses its contract at availability. The killzone removal only lifts the arming gate.
- Controls use the New York clock slot of the 5m candle and count trading days with discovery bars. ATR bounds are inclusive. Same-side signals in any run of the same version are excluded, including signals rejected by the session or roll rule. Controls have no sweep anchor to roll check. Same version, candle, side and risk reuse a seeded draw.
- The trades CSV keeps every session-usable, roll-zero signal. Under-five sets are counted above and dropped from the ruler and look. Full membership for extras is decided by side and 5m candle before the partner cutoff. The look counts `n` and `filled` after the partner cutoff, and `used` counts the filled signals used for the estimates. An exit within one tick of C is break-even for the shares even when it also meets another exit definition.
- The ruler uses every full-run set with at least five filled controls regardless of the real signal’s fill. It draws one filled partner per set, leaves it out of its own benchmark, and adds 4R to the nearest whole number to one sixteenth of the sets in the planted trials. The two-sided cutoffs are 1.96 and 2.24 standard errors, with positive detection required for the planting. The look uses a day-clustered standard error with a cluster-count correction. Ablation comparisons use the joint day scores for full minus extra.

## Limits

- Clock time and ATR matching can leave directional regime, contract, liquidity and news differences. Conditioning on fills and dropping thin control sets can change the sample. Gap-open price improvement and stop-first ordering can favor or penalize groups differently when their 1m ranges differ.
- The replay permits overlapping trades and recycled controls. Clustering within a signal’s day cannot account for all dependence across dates caused by reused controls and shared market regimes. The ruler calibrates its specified randomized experiment only. Planting adds to returns directly and does not model an effect on fill probability.
- Removing a condition can change which setups replace or cancel each other. Full versus extra is a comparison of the resulting signal populations and can reflect this path dependence.

The full replays were checked against the Step 2 setup CSV, field for field. Synthetic tests cover the trade rules without using real-signal returns. The look remains sealed.

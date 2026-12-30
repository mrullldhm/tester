# High/low nesting across timeframes

All four high/low patterns showed consistent differences in **how often they formed** across all four pairs.
No directional rule passed on all four pairs. No rule cleared the 1.4-tick gross cost screen across all four.

Dev discovery used June 2010–December 2016 and was in-sample. The frozen confirmation ran once on
January 2017–December 2021, also within dev. There were **48 cells per split** (32 return, 16 firing rate).
Discovery BH at 5% retained 26 cells, including all 16 firing rates. Confirmation BH retained 22.
Validation and holdout were never loaded.

## Firing rates

Observed minus the average of 64 sign-mirrored minute paths, in percentage points. Each cell gives discovery / confirmation.

| Pattern, both directions | 4h/1h | 1h/15m | 15m/5m | 5m/1m |
|---|---:|---:|---:|---:|
| New one-sided prefix record | −5.04 / −5.19 | −6.28 / −6.45 | −4.75 / −5.52 | −4.06 / −4.69 |
| Prefix extremes first printed in separate children | −2.37 / −3.56 | −2.83 / −3.41 | −3.12 / −4.21 | −2.64 / −4.21 |
| Failed extension | −0.93 / −1.87 | −1.35 / −1.89 | −0.95 / −1.82 | −1.56 / −2.20 |
| Inside compression after a one-sided record | +1.65 / +1.56 | +1.59 / +1.90 | +1.45 / +1.97 | +0.64 / +0.65 |

All 16 passed the discovery, confirmation, sample size and yearly sign gates. The 4h/1h failed extension
matched in 9 of 12 years. The other 15 matched in all 12. The smallest eligible count was 12,482 in confirmation.
The mirrored paths preserve the minute ranges and clock, so that version of candle geometry alone does
not explain these frequencies. The cross-timeframe result concerns the shapes of candle prefixes.
The null also randomizes directional dependence, so this test does not isolate the cause of the differences.

## Forward returns

Gross signed ticks, discovery / confirmation. The sign follows the rule as defined in the plan.
**✓** marks an individual pair that passed the discovery, confirmation, size and yearly sign gates.

| Pattern | Horizon | 4h/1h | 1h/15m | 15m/5m | 5m/1m |
|---|---|---:|---:|---:|---:|
| New record | Child | −0.062 / +0.214 | −0.045 / −0.054 | −0.120 / −0.058 ✓ | −0.077 / −0.047 ✓ |
| New record | Parent | −0.328 / +0.309 | −0.210 / +0.092 | −0.173 / −0.043 | −0.159 / −0.112 ✓ |
| Low before high | Child | −0.101 / +0.106 | +0.044 / <0.001¹ | −0.087 / −0.050 ✓ | −0.036 / −0.030 ✓ |
| Low before high | Parent | −0.342 / +0.022 | −0.125 / +0.132 | −0.155 / −0.047 | −0.116 / −0.072 ✓ |
| Failed extension | Child | −0.417 / +0.274 | −0.299 / −0.187 | −0.079 / −0.055 | −0.057 / +0.006 |
| Failed extension | Parent | −0.894 / −0.117 | −0.146 / −0.470 | +0.065 / −0.026 | −0.050 / −0.001 |
| Inside compression | Child | −1.339 / −1.181 | +0.166 / +0.138 | +0.044 / +0.010 | −0.005 / −0.008 |
| Inside compression | Parent | −0.456 / −2.396 | +0.203 / −0.157 | −0.040 / +0.013 | −0.069 / −0.035 |

¹ Slightly negative in confirmation.

The highest-ranked discovery lead was to **fade a child's new one-sided prefix record** for one parent-length
window, starting at the child close. It was best of the eight rule/horizon combinations under the frozen
ranking. Discovery gross ticks in pair order were +0.328, +0.210, +0.173 and +0.159. Confirmation in the
same direction returned **−0.309, −0.092, +0.043 and +0.112**. The two coarsest pairs reversed sign.
The 5m/1m pair had the expected sign in all 12 years and 595,914 confirmation signals, but its confirmation
mean was just 0.112 ticks gross (day-cluster SE 0.013), about −1.29 ticks after the 1.4-tick cost assumption.
There is no surviving candidate.

## What would change the conclusion

A frozen rule with the same direction in all four pairs on fresh sessions, clearing the statistical and yearly
gates and earning at least 1.4 ticks gross on each pair, would justify testing actual limit fills. A second
surrogate that preserves short-run dependence, for example by mirroring blocks of minutes, could show whether
that dependence explains the firing-rate differences. Close-to-close returns here measure a signal, and no
orders or fills were simulated.

## Reproducibility

The [frozen plan](codex/plan.md), [runner](codex/run.py), [discovery cells](codex/discovery.csv) and
[confirmation cells](codex/confirmation.csv) include the exact tests and all results. The CSVs include counts,
day-cluster SEs, p and q values, and yearly signs. Values of zero for very small p or q reflect floating-point
underflow. The runner checks signal reflection and spot-checks candle extremes against raw minutes.
It excludes delayed children and prefixes crossing a contract roll, uses only known child highs/lows for signals,
and clips forward returns at 15:10 CT, the trading-day end or the roll, whichever comes first.

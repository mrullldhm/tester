# XAUUSD CBR confirmation pilot

Freeze this plan before scoring. Use the two complete calendar weeks after the August 7 course example, August 11–22, 2025, weekdays only. Neither week was used in the course examples we reviewed or in developing the test. Use separate 05:00–06:00 and 12:00–13:00 UTC signal windows, the UTC hours containing the reviewed morning and midday markers. Download the preceding and following hour for each window. Source is Dukascopy XAUUSD bid/ask ticks. The aim is to estimate whether the confirmation is worth a larger gold study.

- Shared setup: one-minute Type 3 shift, existing CBR e20 extension filter, rebalance context without a mandatory reference-hour sweep, and no directional bias. Apply both to long and short. Require the baseline bracket to have positive risk and its target beyond its limit. Price in 0.001 units.
- Shared execution: the existing halfway retracement limit and swing-extreme stop, with the extension midpoint as target. Use the same bracket in both arms. Cancel if the exit-side quote touches the target before the limit fills, including while the variant waits. Both orders expire 15 minutes after the one-minute confirmation. Flatten open positions one hour after the signal window ends.
- Baseline: make the limit eligible on the first quote at or after the one-minute confirmation.
- Variant: make the same limit eligible only after a subsequent same-direction five-second Type 3 break and another five-second close beyond the broken level. The break candle must start at or after the minute confirmation, and the follow-through candle must be the next consecutive five-second bar. Use the first qualifying confirmation. No order if the original expiry or target cancellation comes first.
- Bid prices supply chart bars in both directions. Buy orders execute on ask and sell orders on bid. For a limit touch, use the limit price and grant no improvement. Exits use the triggering executable quote for stops and time exits, and the target price for target fills. Model the observed spread plus an assumed flat 0.05 USD per ounce round trip. Use baseline planned price risk as 1R for both arms. Assume quoted liquidity is available.
- Score each eligible setup in isolation. Positions can overlap across setups. This is a paired entry-rule study. Include skipped or unfilled opportunities as zero in R per setup and the paired difference. Also report fills, R per fill, confirmation delays, expectancy and a session-block bootstrap interval. No portfolio metrics or capital constraints.
- Budget: one baseline and one variant, with fixed hours and rules. Check one matched fill or missed entry against source quotes before reporting. A favorable pilot requires positive net R per setup for the variant and a positive paired difference. Even a favorable result requires a larger untouched sample before drawing a trading conclusion.

## Results

The 20 windows contained seven eligible setups, six longs and one short. Both arms filled the same long. The target was reached before a fill on the other six setups.

| Entry rule | Fills | Total net R | Net R per setup | Net R per fill |
|---|---:|---:|---:|---:|
| One-minute baseline | 1 | −1.0702 | −0.1529 | −1.0702 |
| Five-second confirmation | 1 | −1.1287 | −0.1612 | −1.1287 |

The paired difference was **−0.00835 R per setup** (variant minus baseline). The descriptive 95% session bootstrap interval was **[−0.02924, 0.00000] R per setup**. All seven had a five-second confirmation within the original expiry, with a median delay of **235 seconds**. The sole matched fill occurred **102.599 seconds later** with confirmation. Both stopped out. The sample is too sparse to estimate whether the confirmation generally helps, and the variant missed both pilot criteria.

The seven baseline signal timestamps and brackets matched the existing CBR implementation run at gold quote precision. A separate quote check verified both fills, both stops, and that the six cancellations preceded a limit touch. This is a gold-only study with no CL strategy changes.

## Reproduce

Use the [Dukascopy bid/ask tick archive](https://github.com/Touhid-HZ/xauusd-tick-data-2025), files `data/tick/XAUUSD_2025_w32.csv.gz` through `w34`. From the repository root, pass the three archives in order.

```bash
.venv/bin/python -m studies.xauusd_cbr.run \
  /tmp/xauusd-cbr-ticks/w32.csv.gz /tmp/xauusd-cbr-ticks/w33.csv.gz \
  /tmp/xauusd-cbr-ticks/w34.csv.gz --out studies/xauusd_cbr/trades.csv
```

The generated [setup ledger](trades.csv) contains both arms, UTC timestamps and the simulated exit prices. The raw tick archives are external inputs.

## September–December 2025 comparison

Freeze before scoring: use every weekday from 2025-09-01 through 2025-12-31, inclusive. The two UTC windows, signal rules, brackets and execution assumptions are identical to the pilot. Keep the August pilot separate. Require all 180 one-minute bars in a window's reference, signal and exit hours, including holiday windows with enough quotes. Log any excluded windows and retain empty but complete sessions in the bootstrap. Neither rule changes in response to coverage, counts or results.

Report net R per eligible setup as the primary comparison, with the same session bootstrap interval. Report each arm's fills and net R per fill, confirmation and fill delays, and how many fills occurred in only one arm. Keep the baseline if the incremental result is unclear or the variant has nonpositive net R per eligible setup.

### Results

174 of the 176 scheduled windows had complete minute coverage. Both December 25 windows had no quotes during the required hours. The scored windows produced 82 eligible setups.

| Entry rule | Fills | Total net R | Net R per setup | Net R per fill |
|---|---:|---:|---:|---:|
| One-minute baseline | 44 | −21.0948 | −0.2573 | −0.4794 |
| Five-second confirmation | 31 | −20.8102 | −0.2538 | −0.6713 |

The paired difference was **+0.00347 R per setup** (95% session bootstrap interval **[−0.14958, +0.16147]**). Confirmation removed 13 baseline fills and added zero. Of the 31 shared fills, 18 came later and 13 had identical timestamps. The median delay across shared fills was 115.344 seconds. 74 setups confirmed within the order window, with a median confirmation time of 250 seconds after the one-minute signal.

The 13 skipped baseline fills included seven targets and six stops and earned +1.2131 R in total. The delayed entry arm improved the aggregate result of the shared fills by +1.4976 R. These effects mostly offset each other. The variant outperformed in November alone, and both arms had negative aggregate net R in each of the four months. Keep the one-minute rule as the research baseline. Neither arm met a positive expectancy criterion for gold.

The August output reproduced byte for byte after adding date-range support. A separate tick-by-tick check covered four September opportunities, including a matched long, matched short, skipped winner, and a paired target cancellation. The existing CBR and swing tests passed.

### Reproduce the comparison

Use archive files `XAUUSD_2025_w35.csv.gz` through `XAUUSD_2025_w53.csv.gz` from the same [tick archive](https://github.com/Touhid-HZ/xauusd-tick-data-2025). The corresponding [setup ledger](trades_sep_dec_2025.csv) excludes the August pilot.

```bash
.venv/bin/python -m studies.xauusd_cbr.run /tmp/xauusd-cbr-ticks/w{35..53}.csv.gz \
  --start 2025-09-01 --end 2025-12-31 --out studies/xauusd_cbr/trades_sep_dec_2025.csv
```

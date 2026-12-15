# XAUUSD first-15-minute continuation

Frozen before scoring. Compare three interpretations of the Candle Behavior Handbook on XAUUSD, using the same September–December 2025 Dukascopy tick archives as the reversal study. Those dates are new to this continuation rule and were already used for reversal research. The study compares mechanical interpretations of the notes. It cannot establish the instructor's intended timing rule.

## Shared rules

- Use 01:00–02:00 UTC (second hour of Asia using 00:00 UTC as the session anchor). Download coverage is already available. Require all 180 one-minute bars from 00:00 through 02:59 UTC on each weekday. Log dates without full coverage.
- Use the completed 00:00 hourly bid candle's body direction as the bias. Skip a flat body. Inside the next hour, use a counter-direction wick that moves beyond the new hour's open and reaches the prior hour's close. Use the first occurrence of the most extreme counter-direction price visible through the signal close. The wick's bar must precede the signal bar. Require that the latest swing on a one-minute Type 3 break is the wick's extreme in price. The break close is the confirmation. The Type 3 requirement and prior close as the qualifying level are operational choices. The final hourly close, an intrahour flip through the open and a separate volume regime filter are absent from this test.
- Use the first setup per day with a valid bracket under those shared rules. The minute bar must open within the signal hour. The order becomes active on its close. Use a limit halfway between the shift extreme and the furthest price in the continuation direction during the shift through confirmation. Stop one 0.001 quote increment beyond the preceding hourly extreme. The stop must also lie beyond the observed wick. Target 2R from the limit. These entry and exit settings are test choices, with the stop reference from the handbook.
- Use the same tick execution as the gold reversal study. Chart bars are bids. Buy at ask touch and sell at bid touch at the limit price, cancel on a prefill target quote, model stops at the triggering exit-side quote, and include observed spread and 0.05 USD/oz round-trip fee. Expire the limit 15 minutes after the signal across all arms unless the entry cutoff expires it earlier. Flatten before 03:00 UTC. Score the outcomes in units of initial planned risk.

## Timing arms

A first-15-minute event must occur before 01:15:00 UTC.

| Arm | Wick extreme | First executable limit fill |
|---|---|---|
| Wick only | In a bar starting before 01:15 | Usual order expiry |
| Entry only | Any eligible pre-signal wick | Before 01:15 |
| Both | In a bar starting before 01:15 | Before 01:15 |

A qualifying wick is already known when the order becomes active. Entry-only and both therefore produce identical trades under these definitions. Check that equality explicitly. A later wick extreme is never used to reclassify an earlier trade.

## Scoring

Report complete sessions, common eligible setups, fills, net R, R per common setup and R per fill. Skips count as zero per common setup. Report the difference between the two distinct timing rules with a 95% session bootstrap interval, along with the results of any after-cutoff fills. The trial budget is the three specified arms, with no parameter grid. A timing rule needs positive net R and further untouched evaluation before it can be treated as a candidate. Spot-check fills against source quotes and confirm the timing arm equality.

## Results

87 of 88 scheduled weekdays were complete. December 25 lacked the required quotes. The shared setup rules found 26 opportunities, 18 with a wick before minute 15.

| Timing arm | Fills | Total net R | Net R per common setup | Net R per fill |
|---|---:|---:|---:|---:|
| Wick only | 10 | +2.4279 | +0.0934 | +0.2428 |
| Entry only | 5 | +2.3523 | +0.0905 | +0.4705 |
| Both | 5 | +2.3523 | +0.0905 | +0.4705 |

All five entry-only trades matched the both-cutoff arm in fill and exit timestamps and net R. The wick-only arm added five later fills, which netted +0.0756 R together. The paired wick-only advantage was **+0.00291 R per common setup**, with a descriptive 95% session bootstrap interval of **[−0.20864, +0.24396] R per setup**. The sample does not distinguish the two rules. Four opportunities were independently spot-checked against source quotes, covering an early fill, later fill, wick cutoff and prefill target cancellation.

## Reproduce

Use files `XAUUSD_2025_w35.csv.gz` through `XAUUSD_2025_w53.csv.gz` from the [Dukascopy tick archive](https://github.com/Touhid-HZ/xauusd-tick-data-2025). The [trade ledger](trades.csv) includes each common setup and the results of all three timing arms.

```bash
.venv/bin/python -m studies.xauusd_continuation.run /tmp/xauusd-cbr-ticks/w{35..53}.csv.gz \
  --out studies/xauusd_continuation/trades.csv
```

## 2024 validation

Declared before scoring: run all weekdays from January 1 through December 31, 2024. Keep the shared setup, UTC hours, timing arms, quote execution and costs fixed. Use the same full-minute coverage rule and log excluded sessions. Keep validation separate from the September–December 2025 sample.

Wick-only is primary because its timing matches the handbook's description of wick formation. Report the two stricter arms as comparisons. Advance the setup only if the primary estimate is positive and its 95% session bootstrap interval for net R per common setup is above zero. The 2025 sample is retrospective development evidence and is not pooled into the 2024 interval.

### Validation results

257 of 262 scheduled weekdays were complete, yielding 67 common setups. January 1, March 29 and December 25 had no quotes in the required hours. October 10 and December 12 had 169 and 171 of the required 180 minute bars, respectively.

| Timing arm | Fills | Total net R | Net R per common setup | Net R per fill |
|---|---:|---:|---:|---:|
| Wick only | 30 | +0.3995 | +0.0060 | +0.0133 |
| Entry only | 17 | −6.1128 | −0.0912 | −0.3596 |
| Both | 17 | −6.1128 | −0.0912 | −0.3596 |

Wick-only's 95% session bootstrap interval was **[−0.1796, +0.2005] R per setup**. Its net result was close to flat and did not meet the validation criterion. Its 13 extra fills beyond the entry cutoff earned +6.5123 R, so the apparent wick-only advantage over the entry cutoff was +0.0972 R per setup. The paired interval [−0.0171, +0.2271] still included zero. The entry-only and both-cutoff fills and exits matched throughout.

A separate tick replay checked four opportunities, covering a shared early fill, a later wick-only fill, a wick cutoff and a target cancellation. The 2025 trade ledger reproduced byte for byte after adding date-range support. All 54 CBR and swing tests passed.

### Reproduce validation

Use `XAUUSD_2024_w01.csv.gz` through `XAUUSD_2024_w53.csv.gz` from the [2024 Dukascopy tick archive](https://github.com/Touhid-HZ/xauusd-tick-data-2024). The [validation ledger](trades_2024.csv) is separate from the 2025 results.

```bash
.venv/bin/python -m studies.xauusd_continuation.run /tmp/xauusd-continuation-2024/w{01..53}.csv.gz \
  --start 2024-01-01 --end 2024-12-31 --out studies/xauusd_continuation/trades_2024.csv
```

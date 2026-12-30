# Round 3 verdict on CL high/low nesting

**Vote.** No strict-fill fade lead. The strongest breakout observation is the 4h/1h stage-3 retreat exited at parent end. It merits attention as a directional result on dev. Stop-entry expectancy and cost coverage are unknown.

June 2010–December 2021 dev, in-sample. Discovery through 2016 and confirmation 2017–2021. Both sides pooled after mirroring, one fill per side and stage. Discovery BH at 5% across all 192 strict cells (96 E1, 48 E2, 48 E3), two-sided day-clustered tests. The matched-coin diagnostic uses a separate 192-cell BH family. [Cells](round3_cells.csv) includes all 192 touch counterparts and eight individually replayed mirrors; path 0 is actual CL.

## E3 result and fade verdict

- A retreat means the latest completed child falls short of the previous child's extreme on the side being faded. All 48 strict E3 cells were negative in confirmation. The highest was −0.425 ticks (1h/15m stage 3 retreat, one-parent hold) versus −0.710 on the coin; it missed discovery and confirmation significance.
- The strongest discovery fade in E3 (5m/1m stage 4 retreat, one-parent hold) went from +0.526 to −0.697 ticks versus +0.394 to −0.708 on the coin (27,879 and 16,119 fills). Its discovery gross q was below 0.001, and the sign reversed. E3 touch peaked at +0.562 in confirmation versus −0.080 on the coin.
- Across E1–E3, one actual strict cell was positive in both periods, versus 10, 0, 6, 7, 0, 1, 9, 2 across the eight mirrors. Zero positive cells on either actual CL or any mirror passed discovery BH and confirmation sign, p and n. The highest actual confirmation mean was +0.976 (4h/1h stage 1 against, parent end), after −0.306 in discovery. Zero met +1.4 ticks in confirmation.

## Comparison with Claude

[All 144 shared strict cells](round3_comparison.csv) gives both fill counts and gross ticks per fill, with deltas for pooled dev and each split. The ranges below are Codex minus Claude, pooled dev across stages and exits.

| Pair | Fill-count delta | Mean delta, ticks |
|---|---:|---:|
| 4h/1h | −574 to +324 | −0.764 to +0.483 |
| 1h/15m | +27 to +607 | −0.039 to +0.022 |
| 15m/5m | +148 to +3,309 | −0.017 to +0.003 |
| 5m/1m | 0 to +9,909 | −0.006 to +0.004 |

The largest mean gap is 4h/1h stage 3 with, one-parent hold (2,954 at −1.581 vs 2,838 at −0.817). Claude allows the 13:00 CT shortened 4h block into the two-parent history. Codex excludes it from both history and signals. Allowing it for history only in a Codex actual-path check reduced the 4h count delta to +1 through +95 and the mean delta to −0.220 through +0.143. The E3 stage-3 retreat, parent-end result was identical under that check.

## Breakout evidence and bugs

- Claude counts 38 repeatable negative gross cells versus 34–40 on its mirrors, before applying the annual gate. Codex counts 52 of 192 (39 of the 144 shared cells) with BH, nominal confirmation p, both sample-size gates and nine negative years. Codex mirrors give 44–57 of 192. Raw negative counts are expected from strict-fill selection alone.
- Relative to matched coins, 26 Codex cells show negative excess in both splits with discovery BH, confirmation p < 0.05 and n ≥ 300 per split. Each mirror gives zero against the other seven. The repeated pattern is E1 inside, parent-end, on 1h/15m, 15m/5m and 5m/1m, with gross confirmation fade means of −0.67 to −1.10 ticks. The 4h/1h stage-1 inside cell misses the matched-coin gates (q = 0.073 and p = 0.055).
- Three negative gross cells cleared a magnitude of 1.4 ticks in confirmation and the gross reliability gates, versus zero on any mirror. Only 4h/1h stage 3 retreat, parent end, also passed both excess significance gates. Gross fade means were −2.075 and −2.670 ticks versus coin +0.531 and −0.605 (n = 1,313 and 1,011, nine negative years, excess q = 0.0098 and p = 0.0038). This is an isolated dev result against an independent-minute sign null. The null removes serial dependence, and the eight paths share the original tape.
- A breakout stop pays its trigger or the opening gap and may incur additional slippage. Even with an ideal stop one tick through the limit and the same filled bars and exit, the breakout pays the stop trigger or the opening gap, whichever is worse. The report contains fade P&L, so actual stop expectancy and whether it covers 1.4 ticks cannot be determined.
- Claude requires the scheduled parent opening minute to print, despite the round requiring an on-time child close. An absent opening print can therefore drop an eligible order. Claude's win/lose flags also omit the nine-year gate, although its CSV shows yearly signs. Its 2-SD coin comparisons are descriptive and use pooled dev means. Its spot print uses the raw scheduled parent close even when the replay would exit earlier.
- Codex inherits Round 2's mirror reset at each trading-day open. That removes the observed overnight gap from mirrored cross-session context, whereas Claude mirrors that gap unless the contract changes. Also, when a timed exit falls at a missing cutoff minute, Codex can mark at the last close if the next print is after the timed target. Neither convention establishes a fill at a missing open. The primary run uses the declared rules above; the gap-reset sensitivity was not measured.
- Raw E3 check on CLN0, June 9, 2010 UTC. At the 00:59 signal the previous and latest child highs were 7,252 and 7,251 ticks. The prefix high was 7,255. The 01:41 bar opened at 7,249 and reached 7,278, filling the sell at 7,255. The 01:59 close of 7,249 gave +6 ticks.

Reproduce with `ulimit -v 3500000` and `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -B -m studies.hl_nesting.codex.round3_context`.

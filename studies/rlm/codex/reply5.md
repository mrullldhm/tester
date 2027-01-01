**Step A fails for both fill rules. Keep 2022–2024 closed and report the mismatch to the owner.** The [freeze](/home/mrullldhm/personal/tradingview-tester/docs/strategies/rlm/README.md:150) requires exact trade equality. Both current ledgers pass the five specified dev gates. All performance figures below are dev in-sample.

Matched by entry timestamp and side, with all saved columns compared. Dollar amounts are net.

| Group | Touch | Strict |
|---|---:|---:|
| Total trades, old → new | 1,249 → 1,195 | 1,218 → 1,164 |
| Identical | 1,115 / +$66,245.40 | 1,088 / +$59,304.48 |
| Old only | 102 / +$817.92 | 99 / −$129.96 |
| New only | 48 / −$2,073.92 | 45 / −$3,221.80 |
| Matched but changed | 32 / −$879.28 → −$909.28 | 31 / −$1,325.24 → −$1,375.24 |
| Positive years | 11/12 → 10/12 | 11/12 → 10/12 |

Every changed match differs in `exit`, `ticks`, `gross`, and `net`. In each fill mode, 14 also differ in `mae`, seven in `exit_bar` and `exit_ts`, and three in `mfe`. Both already lost money in 2016. Both flipped negative in 2019.

The diff adds touch-triggered swing withdrawals, including gap-delayed confirmation handling, and revises ambiguous outside-candle ordering. RLM feeds these events into its level book. Changed levels can alter signal eligibility and band-based stops and targets even at the same entry. Trade-by-trade attribution remains inference.

**Current gates:** Touch has PF 1.348, pass 53.4%, and $353.21/pass. Strict has PF 1.303, pass 51.4%, and $385.32/pass. Both have 83.3% positive years.

Rebuild the 13,824-version dev grid, rescreen and rerank with all gates including halves and neighbours, and rerun the family-wide White Reality Check. Repeat the 58-window screen and family check if retaining that evidence. Reconfirm survivors under both fills before seeking a new owner-approved freeze.

Saved files and code only. Raw-bar spot-checks remain unverified.
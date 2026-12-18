# Owner rule draft (from journal answers)

Draft only. Becomes a strategy after a hypothesis doc (`docs/strategies/TEMPLATE.md`); never tested on journal dates.

| part | owner answer (2026-12-17) | codeable? |
|---|---|---|
| entry order | limit | yes |
| stop | 1m swing high/low (owner swing rule, `swing_state`) | yes |
| entry price | any price within 15 ticks of the stop (risk ≤ 15 ticks) | yes |
| target | HTF previous candle high/low **or** HTF swing point, whichever price reaches first | no: "reaches first" is hindsight. Candidate: nearest such level in trade direction at entry time |
| HTF choice | varies by situation | open: which TFs are candidates |
| direction / trigger | — | open: what makes a long vs short, and when the limit is placed |
| scale-in | add 1 lot per "progress", up to 3, all exit at target | open: what counts as progress; stop for add-ons |

Journal examples: 20261216-2 (short, target hit), 20261216-9/10/11 (one long setup, 3 lots, target hit). Owner corrected 2026-12-17: trade -1 was fomo.

## Check against CLF7 1m bars (2026-12-17)

All 22 fills sit inside their 1m bar (TopstepX times = Malaysia time, CT = MYT − 14 h).

| trade | entry | 1m swing low at entry | risk | target |
|---|---|---|---|---|
| -2 (short) | 78.05 | 78.17 (1m swing high) | 12 ticks | 77.79 ≈ 15m swing low 77.80 |
| -9 | 77.96 | 77.81 | 15 ticks | 78.47 |
| -10 | 78.04 | 77.93 | 11 ticks | 78.47 |
| -11 | 78.11 | 78.01 | 10 ticks | 78.47 |

- Stop and the ≤15-tick risk cap fit every rule trade. Each add-on used the newest 1m swing low (it had risen).
- 78.47 = high of trading day Dec 14 (Mon), also the 4h 01:00 CT Dec 14 candle high. Previous day high (Dec 15,
  78.05) was already broken, so the target looks like **the next untaken daily high above price**. Not a swing high
  under the owner rule at that time (4h/1d `swing_state`). Owner to confirm.
- Owner 2026-12-17: target is placed **1 tick beyond** the level on purpose; trade -2 was a limit fill.
- Long 78.47 = 78.46 (15m/30m high Dec 14 04:30–04:45 CT) + 1 tick, or Dec 14 daily high 78.47 exact: owner to check.
- Not yet answered: direction/trigger (owner checks chart).

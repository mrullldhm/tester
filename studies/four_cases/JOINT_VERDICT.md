# Joint verdict: the four cases (Claude + Codex, 2026-12-29, dev 2010-06..2021, in-sample; learned 2010-16, judged 2017-21)

**Going down one timeframe helps to forecast which case the candle ends as, on all four chains. It does not say where price
goes from now, and no rule pays on all chains.** Validation and holdout not loaded.

## Repeats on every timeframe (2017-21, real % / coin %)
| | 4h | 1h | 15m | 5m |
|---|---:|---:|---:|---:|
| One side broken in child 1: ends with only that side broken | 78 / 80 | 86 / 86 | 89 / 89 | 88 / 88 |
| Same, but ends with both broken | 22 / 20 | 14 / 14 | 11 / 11 | 12 / 12 |
| Nothing broken after child 1: ends inside | 34 / 27 | 41 / 35 | 46 / 40 | 40 / 34 |
| Nothing broken before the last child: ends inside | 70 / 64 | 80 / 76 | 70 / 66 | 82 / 80 |

Coin = the same 1m bars mirrored up/down at random. Rows 1-2 are arithmetic. Rows 3-4 are a real but small CL trait
(4 to 7 points; 2 on 5m's last child): quiet candles stay quiet more than a coin. Same trait as `studies/hl_nesting`.

## Does going lower help?
- Child path: yes, on all chains, both codes. Codex: 96-98% of the whole forecast gain is also in the coin.
- Grandchildren: a little more on 15m; about nothing on 4h and 1h. Great-grandchildren: nothing, slightly worse on 1h.

## Does it pay? (cost 1.4 ticks)
| Test | Result |
|---|---|
| Trade the learned direction (Claude 102 marks) | six above 1.4, all on 4h, none with p < 0.05 |
| Same idea, own code (Codex 26 cells) | none above 1.4; best significant +0.1 tick, 5m only |
| First break of the previous high/low, 47 situations (Claude) | none reaches 1.4 with p < 0.05. Slight fade on 5m/15m/1h, 0.2 tick; 4h the other way |

## Arguments
- Codex found in Claude's code: the last-child label was one child old when the break minute closed the child; impossible
  cases kept some probability. Both fixed and rerun, conclusions unchanged (tables here are after the fix).
- Not changed: Claude marks entries at the signal bar's close (Codex: next open); the short 13:00 CT 4h block still
  serves as a previous candle; a missing closing print is accepted. Codex's own run avoids all three and agrees.

## Next session: swings (not run)
Codex's proposal, accepted by Claude: keep the child path, add one yes/no feature at the first break of the previous candle's high or low: did
the break also take the latest confirmed swing of that timeframe (owner rule, `swing_state`, frozen at the previous close)?
One feature, up/down pooled, must work on all four chains after 1.4 ticks. Prior: `docs/studies/swing_confluence` found small edges only.

## Round 2: every path listed (same day; declared before the run; dev, in-sample)
978 paths (Claude), 976 (Codex, separate code); 529 have 100+ candles in both periods. Browse: `claude/page/` or `claude/paths.csv`.

**No path pays. Which paths rose in 2010-16 says nothing about which rose in 2017-21**: rank correlation of the move to the candle's end is
-0.22 (4h), +0.05 (1h), -0.15 (15m), +0.06 (5m).

| Same direction in both periods on every chain that has the path | Real | Coin runs |
|---|---:|---|
| Move to the candle's end, 31 testable paths | 1 (Claude), 2 (Codex) | 0 to 2 |
| Move to the next child's end | 2 (Claude), 3 (Codex) | 0 to 1 |

The one that covers all four chains: child 1 breaks only the high and the parent's high is broken too -> the next child gives back 0.1 (5m, 15m), 0.3 (1h),
0.5 (4h) tick in 2017-21. Fee alone is 0.4, full cost 1.4. Real, too small.

What does repeat on every timeframe is the next child's shape: after a high-only child, high-only is more likely than low-only (1h: 41% v 27%).
The coin shows it more strongly (46% v 28%), so it is arithmetic; CL adds more inside candles (+4 to +8 points).

Rival idea (Codex): keep only the last two children. No paying group.

Arguments: Codex showed Claude's case counts dropped candles after 15:10 CT and used a too small test family: fixed, 975 -> 978 paths, no conclusion changed.
Claude showed Codex's day count was wrong, blanking error bars, so its "zero rows significant" was false: fixed, 7 and 5 of 871 rows are significant in
2010-16, 4 and 3 repeat, all on 5m, largest 0.18 tick. Codex conceded. The row audit in `codex/round2.md` was made before Claude's fix.
Left open: Claude needs the child's last minute to print; Codex accepts the next print. Shared candles agree on every path and final case.

**Vote (both): stop listing case paths.** Swings remain the one planned next step (owner's idea), as one yes/no feature.

## Round 3: the owner's swing added (same day; declared before the run; dev, in-sample)
At the first child close where the parent has broken only the previous high (mirror: low), where is the latest confirmed swing high of the
parent timeframe (frozen before the parent opened)? Ticks from there to one parent length later, 2017-21, following the break (Claude / Codex):

| Swing high is | 4h | 1h | 15m | 5m |
|---|---:|---:|---:|---:|
| taken by this break | -1.15 / -1.14 | +0.12 / +0.14 | -0.13 / -0.10 | -0.11 / -0.12 |
| still above | +0.02 / -0.03 | -0.11 / -0.11 | -0.15 / -0.15 | -0.12 / -0.12 |
| old, broken before | +0.13 / +0.23 | -0.50 / -0.46 | -0.21 / -0.18 | -0.21 / -0.19 |

**0 of 104 cells pass in either code.** 21 (Claude) and 19 (Codex) cells are significant in both periods, none reaches 1.4 ticks.
"Taken" did carry on in 2010-16 on 15m and 5m (+0.2 to +0.6 tick, also when entering at the swing break itself); in 2017-21 that is gone.
Still above: a small fade, same sign on all chains in Codex's run (0.03 to 0.15 tick), not in Claude's (4h +0.02). A tenth of the cost.
Final case: taking the swing hardly changes it beyond the coin (within 1 point on 1h, 15m, 5m; 4h 84% v 86%).

Rival (Codex): the last two swing highs and lows both rising (falling for lows). 16 cells, none pays, no common sign.
Differences: Codex accepts a child whose last minute is missing, exits at the 15:10 open, and checks both ends of the swing candle for a roll.
Largest gap in a primary cell for 2017-21: 0.09 tick.

**Final vote (both): close the four-case idea, with and without swings, as a trade signal.** Keep the case tables as base rates.

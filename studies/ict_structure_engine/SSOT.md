# ICT Structure Engine on CL: single source of truth

Task and order of work: `PROMPT.md`. Exact rules: `docs/strategies/ict_structure_engine/README.md`.
Codex's independent reading: `codex/step1_rules.md` (brief: `codex/STEP1_BRIEF.md`).

## 1. State and next action
- 2027-01-01: steps 1 to 4 done. **Verdict: no edge seen, and any edge is too small to pay. CLOSED: dropped by the owner.** Step 5
  (backtest) and step 6 (confirm) are not allowed by the plan: steps 3 and 4 both failed. 2018 and later stay unused.
- Next: nothing. Do not reopen on 2010-2017.
- Never done: the owner's TradingView check of `charts/` (decision 10) and the owner's word on the `owner` swing reading. The
  result is for our port of the code.

## 2. Rules of work
Roles, data years, stop points and the "never" list: `PROMPT.md`. Each step adds to sections 4 to 8 here.

## 3. Owner decisions
Owner 2027-01-01: **1 = test both versions**. 2 to 9: told to change what they disagree with, changed only 1, so used as
Claude recommends; not confirmed one by one. **10 OPEN.**

| # | Question | Claude | Codex | What it changes |
|---|---|---|---|---|
| 1 | Swing points | script swings, written exception | owner rule; exception if the exact Pine setup is the goal | with the owner rule external, internal and pool swings on 5m become one and the same, so this script is no longer what is tested |
| 2 | Timeframe | 5m with 4h | same | every bar count and swing delay |
| 3 | Entry | limit at the signal close, from the next minute, 5 minutes | same | misses trades that run away at once; keeps the ones that come back |
| 4 | Signal while in a trade | ignore until flat | same | the script would reverse. Opposite signals during a trade will be counted |
| 5 | Holding | flat 15:10 CT and at a contract change | same | cuts NY PM trades short: that killzone ends 15:00 CT |
| 6 | Size | 1 CL, no partial exits | same | TP1 only moves the stop, TP2 does nothing |
| 7 | Stop and target in one minute | stop first | same | removes the script's favourable order |
| 8 | **New.** Contract change: the price jump can fake a sweep, break or gap | keep the script's memory running, skip a signal when the contract changed between its sweep and its entry | must be fixed before the replay, no vote | 91 changes in 1,942 discovery days. Old-contract levels can still survive for days: known limit |
| 9 | **New.** When does the stop move to break-even? | at the close of the 5m bar that touched TP1, as the script; until then the first stop works. If that close is beyond entry on the losing side, exit at the next minute's open | "next bar" of the 1m engine | 1m moves it up to 4 minutes earlier |
| 10 | **New.** How to compare with TradingView: a 5m chart holds only about 5,000 to 40,000 bars by plan, so 2010-2017 is not on a normal chart | Bar Replay on discovery dates if the owner's plan reaches them; else a short recent window for marks only, no profit, with the owner's yes | not raised | decides whether step 2 can be checked by eye |

## 4. Where PROMPT.md's summary was incomplete
Both agents, from the code:
- A plain swing low counts like equal lows.
- Only the newest sweep is remembered, not which level it was.
- The displacement gap and the entry gap may be different gaps; the first may already be filled.
- The order block needs an external break (CHoCH or plain BOS) on that bar. An internal CHoCH alone has none.
- A failed arming keeps the sweep usable. A successful one spends it, whatever happens later.
- The killzone applies to the CHoCH bar only. Sweep and entry can be at any hour.
- A setup can die because 5 newer gaps push its gap out of the list.
- The 4h middle uses the newest confirmed 4h pivot high and low, which may be days old and from different moves.
- After TP1, a close on the losing side of entry exits at that close, and the dashboard still counts a win.

## 4a. Step 2: setups found (discovery 2010-06..2017, no results)
| | `script` | `owner` |
|---|---|---|
| Armed setups | 1,737 | 3,234 |
| Refused: wrong half of the 4h range | 446 | 773 |
| Tradable signals | **464, about 61 a year** | **801, about 106 a year** |
| Long / short | 220 / 244 | 415 / 386 |
| Entry in a gap / order block | 437 / 27 | 539 / 262 |

- Matched: `run.py match`, Claude against Codex: 0 rows missing, 0 fields different, in both versions. Both cut-the-data tests
  for look-ahead pass. This proves the two readings agree, not that TradingView draws the same.
- One more signal per version is dropped because of a contract change. None completes in the next session.
- Signals are orders, not trades: unfilled orders and signals during a trade still come off. Opposite signals during a
  trade are counted in step 4, when exits exist.
- `charts/`: 10 per version, seed 20270101, end at the entry. Rebuild: `python -m studies.ict_structure_engine.run
  setups`, then `charts`. Charts and lists stay local (paid prices).

## 4b. Step 3: arithmetic
Spec fixed before the numbers: `step3_spec.md`. Code: `step3.py`, `codex/step3.py`; same signals, same needed values.

| Stress cost $24.04, 1 CL | `script` | `owner` |
|---|---|---|
| Usable signals | 460, 61 a year | 793, 105 a year |
| Stop, mean / median | 9.8 / 8 ticks | 9.0 / 7 ticks |
| Mean stop in 2011 and in 2017 | 13.2, 5.0 | 13.2, 5.3 |
| Cost as share of the average stop | 25% | 27% |
| Skill to break even | 0.16 | 0.19 |
| Skill to pass half, at any price | 0.21 ($2,266 a pass) | 0.24 ($1,451 a pass) |
| **Skill to pass half at $500 a pass or less** | **0.50** | **0.41** |
| The same in money | $102 gross a trade | $72 gross a trade |

Skill = average gross move / typical move. Measured on CL before: average 0.02, best 0.12 (+/- 0.07). Limit set in advance: above
0.30 cannot work. Fee only, no slippage: 0.41 and 0.31, also above. Measured in dollars as D01 does, values are about 20% lower
(Codex): stress stays above 0.30, the fee-only `owner` case falls to about 0.25.

Extra, added after the verdict (`step3_size.py`): 2, 3 or 5 contracts need at best 0.33 and 0.31. Size is not the way out.

**Why:** the stop hangs on one 5m candle, so it is tiny and the fixed cost takes a quarter of it. Few trades with small wins
make $3,000 slow. Stops shrank to about 5 ticks by 2017, so cost weighed about half of the stop then.

## 4c. Step 4: the one look (discovery 2010-06..2017, before costs)
Spec frozen first: `step4_spec.md`. Code: `step4.py`, `codex/step4.py`. All trades of all ten runs matched, except one unfilled
holiday signal per version. Ruler passed (Claude / Codex): false alarms 4.8 / 4.8% `script`, 5.8 / 4.7% `owner`; planted +0.25R
found 82 / 87% and 99 / 99%.

| | `script` | `owner` |
|---|---|---|
| Filled trades | 441 of 460 | 755 of 793 |
| Average of the setup | -0.09 R | -0.07 R |
| Average of random partners (same hour, side, stop, volatility) | -0.07 R | -0.06 R |
| **Setup minus random** | **-0.015 R**, range -0.155 to +0.125 | **-0.015 R**, range -0.130 to +0.099 |
| Same by Codex, own partners | -0.020 R | -0.004 R |
| Needed just to pay stress cost | +0.245 R | +0.266 R |
| Verdict by the rule set before | **TOO SMALL TO PAY** | **TOO SMALL TO PAY** |
| First stop / break-even / 3R target | 53 / 31 / 13% | 53 / 30 / 14% |

Value of each condition (full minus what it kept out; needs 2.73 standard errors): none shown. Largest: displacement in `script`,
+0.34 R at 2.0 standard errors, from 54 trades; in `owner` the same condition gives 0.00 R from 1,669. Treat as luck.

**Why it failed:** after sweep, break, gap and return, CL moves like it does at any other time of that hour. The chart pattern
is real, its meaning is not. Random and setup trades are both slightly below zero because stop-first and the 15:10 exit cost a little.
**Not proven:** an edge of up to about +0.1 R can hide here. It would not pay.

## 5. Beliefs
| Belief | Status |
|---|---|
| The order sweep, break with a gap, first return, low in the 4h range predicts CL better than a random entry of the same time, side and stop | **not supported**: no gain over random entries, both swing versions (step 4) |
| Its single parts carry an edge on CL | mostly no, see section 6 |
| The way out creates an edge by itself | false by arithmetic: fair coin and exact fills give 1/2 lose 1R, 1/3 get 0, 1/6 get 3R, average 0. The dashboard would show 50% wins |

## 6. What earlier studies already said
| Study | Overlap | Result |
|---|---|---|
| `cbr` | sweep or long move, 1m shift, pullback entry: the closest | its sweep version was among the worst; best version failed 2022-24 (PF 1.02) |
| `purple_pa` | first test of yesterday's high or low, then a gap, limit at the gap edge | dev PF 1.20 and 1.24, failed the gates, leaned on touch fills |
| `purple_levels` | first tests of day, week and swing levels with gap confirmation | dev gains, failed 2022-24 |
| `ict_ea` | gaps, order blocks, discount, structure | lost before fees; its sweep test never fired |
| `ghost_box` | failed push out of the overnight range | failed; the wick was a negative sign |
| `rlm` | same author, rejection at swing levels | unproven after 13,882 versions |
| `juda`, `swing_point_*` | stop-run ideas on owner swings | all fail the gates |

**Really new here:** the full order, the wait for a first return after the break, and the 4h location. The parts are not new.

## 7. Trials
2 frozen versions (`script`, `owner`), each plus 4 with one condition removed: 10 runs, one look, 2027-01-01. No backtest after costs.

## 8. Traps for the port
- 4h values reach a 5m bar only if the 4h bar closed before that 5m bar opened. `swing_state`/`avail` timing is one bar earlier.
- 5m bars without trades do not exist; never invent them. All windows count bars, so they run across the halt and weekends.
- Before September 2015 our bars run to 16:15 CT. TradingView's session, holiday days and roll dates may differ.
- Killzones leave out 09:00-12:30 CT for arming, which holds the usual oil report time (09:30 CT).

## 9. Case against (Codex, Claude agrees it is open)
By the entry the trade has waited for a reclaim, a break, a gap, a return and a close: the move may be over. Settled by
step 3 (is the needed edge reachable at 1 CL?) and step 4 (does it beat matched random entries?).

## 10. Dead ends
- The setup itself, both swing versions, and each of its four conditions on these years (step 4). Do not look again at 2010-2017 with
  other filters, sides or hours.
- This plan at 1 to 5 CL with the script's default stop and targets: needed skill out of reach (step 3). A wider stop or other
  targets would be a new idea with its own budget, not a repair.

## 11. Decision log
| Date | What |
|---|---|
| 2027-01-01 | Owner: study closed, strategy dropped |
| 2027-01-01 | Owner: step 4 for knowledge only. Trades matched, one look, both agents agree |
| 2027-01-01 | Step 3: Codex first dropped all evening signals (read 15:10 as clock time; the spec was loose). It checked, agreed and fixed. Verdict was the same before and after |
| 2027-01-01 | 44 rows had another cancel reason in Claude's port (Pine flips a broken block before the opposite-CHoCH check). Codex was right; fixed. No signal changed |
| 2027-01-01 | Owner: test both swing versions. Doubles the trials; limits must allow for two |
| 2027-01-01 | Both readings compared: no conflict that changes a signal. Taken from Codex: tie rule, age of flipped order blocks, exact return test. Missed by Codex: TradingView history limit, `purple_pa`. Missed by Claude at first: `purple_levels` as close overlap |

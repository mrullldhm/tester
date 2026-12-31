# ICT Structure Engine on CL: single source of truth

Task and order of work: `PROMPT.md`. Exact rules: `docs/strategies/ict_structure_engine/README.md`.
Codex's independent reading: `codex/step1_rules.md` (brief: `codex/STEP1_BRIEF.md`).

## 1. State and next action
- 2027-01-01: step 1 done and committed. Step 2 done: both ports match on every setup and signal. **Waiting for
  the owner's chart check.**
- No result or price path after an entry seen.
- Next: owner compares `charts/` with TradingView (decision 10) and confirms the reading of the `owner` version. Then step 3.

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

## 5. Beliefs
| Belief | Status |
|---|---|
| The order sweep, break with a gap, first return, low in the 4h range predicts CL better than a random entry of the same time, side and stop | untested as a whole |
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
0 versions run. Planned: 2 frozen versions (`script`, `owner`), each plus 4 with one condition removed (step 4).

## 8. Traps for the port
- 4h values reach a 5m bar only if the 4h bar closed before that 5m bar opened. `swing_state`/`avail` timing is one bar earlier.
- 5m bars without trades do not exist; never invent them. All windows count bars, so they run across the halt and weekends.
- Before September 2015 our bars run to 16:15 CT. TradingView's session, holiday days and roll dates may differ.
- Killzones leave out 09:00-12:30 CT for arming, which holds the usual oil report time (09:30 CT).

## 9. Case against (Codex, Claude agrees it is open)
By the entry the trade has waited for a reclaim, a break, a gap, a return and a close: the move may be over. Settled by
step 3 (is the needed edge reachable at 1 CL?) and step 4 (does it beat matched random entries?).

## 10. Dead ends
None yet.

## 11. Decision log
| Date | What |
|---|---|
| 2027-01-01 | 44 rows had another cancel reason in Claude's port (Pine flips a broken block before the opposite-CHoCH check). Codex was right; fixed. No signal changed |
| 2027-01-01 | Owner: test both swing versions. Doubles the trials; limits must allow for two |
| 2027-01-01 | Both readings compared: no conflict that changes a signal. Taken from Codex: tie rule, age of flipped order blocks, exact return test. Missed by Codex: TradingView history limit, `purple_pa`. Missed by Claude at first: `purple_levels` as close overlap |

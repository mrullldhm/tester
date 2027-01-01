# TwinFrame Confluence on CL: single source of truth

Task and order of work: `PROMPT.md`. Exact rules: `docs/strategies/twinframe_confluence/README.md`.
Codex's independent reading: `codex/step1_rules.md`; debate: `codex/STEP1_DEBATE.md`, `codex/step1_reply.md`.

## 1. State and next action
- 2027-01-01: steps 1, 2 and 3 done. Step 3: **not stopped by arithmetic, but demanding.** No price path after an entry was looked at yet.
- **Next: the owner's OK for step 4 (does it matter?).** Spec and limits are frozen first, then the ruler test, then one look.
- Later: fix what a trade skipped because one is already open means for the counts (step 4, needs exits).

## 2. Rules of work
Roles, data years, stop points and the "never" list: `PROMPT.md`. Each step adds to this file.

## 3. Owner decisions
Owner 2027-01-01: **1 = both. 3 = both. 11 = both (with and without liquidity). 12 = cannot, no TradingView check.** Rows 2 and 4 to 10:
both agents agree, confirmed by the owner ("Proceed").

**8 versions** = swings (`script`, `owner`) x orders (`all`, `best`) x liquidity point (`liq`, `noliq`). Names: `script_all_liq` and so on.

| # | Question | Claude | Codex | What it changes |
|---|---|---|---|---|
| 1 | Swing points | **script swings**, written exception: only that is this script, and only that can be compared with TradingView | **owner swings**, the repo rule; script swings only to check the port | breaks of structure, order blocks, trend points, liquidity. Gaps stay the same. Both versions = double trials |
| 2 | Timeframe | 5m with 1h and 4h | same | everything |
| 3 | Entry | limit at the near edge of **every** allowed zone in the list (max 3), 5 minutes, first one reached cancels the rest | **only the highest score** gets an order: simple, and the repo engine can do it | Codex's way loses trades when the best score is far away and price reaches another zone. Claude's way needs a small own simulator |
| 4 | Stop | 1 tick beyond the far edge of the overlap, with a minimum from step 3 | same | the overlap can be very thin, so the minimum may often decide |
| 5 | Target | 1R | same | fair first test of "does it bounce"; 15:10 CT cuts longer targets |
| 6 | First touch | near-edge zone never touched before; one trade at a time | same, gave up its own version | see README; a touch while busy uses the zone up |
| 7 | Holding | flat 15:10 CT and at a contract change | same | cuts slow 4h moves |
| 8 | Contract change | memory runs on; skip if any contributing zone used old-contract candles | same | 4h zones can live about 25 trading days and CL rolls about monthly: may remove many. Step 2 reports how many; the rule does not change after |
| 9 | Size | 1 CL, no partial exits | same | |
| 10 | Stop and target in one minute | stop first | same | |
| 11 | **New.** Step 4 removals: `PROMPT.md` lists liquidity as a condition, but it is none | drop it, keep two: both timeframes, zone score | same | 1 trial less per version |
| 12 | **New.** TradingView check | Bar Replay with at least 10,000 5m bars loaded before the date, if the owner's plan allows; else no check by eye, and we say so | at least 7,200 bars plus start-up history; an exact match is never certain | whether step 2 can be checked against the real script |

## 4. Where PROMPT.md's first reading was incomplete
Both agents, from the code. Nothing in it was plainly wrong except the first point.
- **Liquidity is not a condition.** It adds 1 point to a score that only ranks. The final score has no minimum.
- **The score limit of 4 is weak.** An untouched zone with its trend has about 6 points before its impulse counts. The limit
  mostly rejects touched, old or against-trend zones.
- A closed 1h or 4h candle is known one 5m bar late; the day's last one only after the reopen.
- The overlap depends on the order of the list and can become very thin. **So "larger stops" is not given**; step 2 measures it.
- Flipped gaps (iFVG) are not in confluence but take places among the 80, so they must be ported.
- The best 3 are also cleaned: a zone closer than 0.25 ATR(1h) to a better one is dropped, also of the other side.
- Only zones inside the last 30 candles' range count. An old zone below the 5-day low is invisible until price is already in it.
- The event has no first-touch rule: the same zone can fire many times. A bar falling straight through is an event too.
- An order block can be a candle of the "wrong" color, and can lie before the broken swing.
- A new overlapping zone resets the touches to 0.
- A pierced level still counts as untouched for one bar.

## 4a. Step 2: entries found (discovery 2010-06..2017, no results)
| Version | Entries | A year | Height of the area, ticks: median / mean | 1 in 10 is under or at |
|---|---|---|---|---|
| `script_liq_all` | 1,045 | 138 | 18 / 24 | 5 |
| `script_liq_best` | 752 | 99 | 18 / 25 | 5 |
| `script_noliq_all` | 1,008 | 133 | 17 / 24 | 5 |
| `script_noliq_best` | 688 | 91 | 18 / 25 | 5 |
| `owner_liq_all` | 1,199 | 158 | 16 / 23 | 5 |
| `owner_liq_best` | 820 | 108 | 17 / 23 | 5 |
| `owner_noliq_all` | 1,083 | 143 | 16 / 23 | 5 |
| `owner_noliq_best` | 689 | 91 | 17 / 24 | 6 |

- Entries, not trades: one that comes while a trade is open still falls away.
- Heights shrink: median 25 to 33 ticks in 2011, 10 to 13 in 2017. The stop is the height plus 1 tick, or the minimum from step 3.
- The script's own event fires about 700 times a year; "first touch", the contract rule, the 15:10 CT cut and the day change leave about 1 in 5.
- The contract rule blocks 18% of the listed areas, the first-touch rule about half.
- 1,524 different entries in all; 395 are in all 8 versions. Long and short are even. Never both sides in one minute.
- Matched: `run.py match`, 21,841 events and 7,284 entries, 0 missing, 0 different in price or score. Codex did not open Claude's files (its log was
  checked). Look-ahead: both ports give the same rows when the data is cut. Six random entries checked on raw bars: prices right, both zones found in
  five, in the sixth only the 1h one (the check looks for gaps and candles on the area's edges, so a wider 4h block can escape it).
- This proves that two readings of the code agree, not that TradingView draws the same.
- `charts/`: 10 per version, seed 20270101, end at the entry. Rebuild: `python -m studies.twinframe_confluence.run port`, then `charts`. Lists and
  charts stay local (paid prices).

## 4b. Step 3: arithmetic
Spec fixed before the numbers: `step3_spec.md`. Code: `step3.py`, `codex/step3.py`. Both agents need the same skill in all 8 versions (stress, all entries).
**Minimum stop: 20 ticks**, so that stress cost (2.4 ticks) is at most 0.12 of the stop. Target 1R.

| Stress cost $24.04, 1 CL | Mean stop, ticks | Break-even win rate | Needed win rate | Needed skill | Days to a pass | Cost a pass |
|---|---|---|---|---|---|---|
| `script_liq_all` | 29.9 | 54.0% | 59% | 0.15 | 76 | $405 |
| `script_liq_best` | 30.8 | 53.9% | 60% | 0.17 | 93 | $467 |
| `script_noliq_all` | 29.8 | 54.0% | 59% | 0.15 | 77 | $411 |
| `script_noliq_best` | 30.5 | 53.9% | 61% | 0.18 | 106 | $470 |
| `owner_liq_all` | 28.8 | 54.2% | 59% | 0.15 | 71 | $385 |
| `owner_liq_best` | 29.2 | 54.1% | 60% | 0.17 | 97 | $471 |
| `owner_noliq_all` | 29.1 | 54.1% | 59% | 0.15 | 76 | $415 |
| `owner_noliq_best` | 29.4 | 54.1% | 61% | 0.19 | 111 | $491 |

Needed = half of the attempts pass and a pass costs at most $500. Median days of passing attempts; cost includes the failed ones.
Limit set before: stop if no version is at 0.22 or less. All 8 are "demanding" (0.12 to 0.22). Measured on CL before: average 0.02, best 0.12 (+/- 0.07).
- A fair coin passes 11 to 15% of first attempts. Fee only, no slippage: needed skill 0.08 to 0.14.
- **The minimum raises 51 to 56% of the stops**, about 3 of 4 in 2017. More than half of the trades then no longer have the zone's own stop.
  Without the minimum Codex finds needed skill 0.15 to 0.21: same verdict, but it costs more per pass.
- Only the first entry of a day: 0.15 to 0.22. Trades in the last hour counted as 0: needed win rate the same (Codex).
- Flattering: all entries fill, none falls away for an open trade, open losses do not touch the loss limit, 15:10 CT close ignored.
- What step 4 can see: an edge above 0.079 to 0.104 (2.73 standard errors). That is about break-even (0.078 to 0.083), so a small edge can stay
  hidden. The needed 0.18 to 0.22 is well above it.

## 5. Beliefs
| Belief | Status |
|---|---|
| A 1h and a 4h zone at the same price stop CL more often than a random entry of the same time, side and stop | untested |
| Two timeframes are two independent reasons | doubtful: both are built from the same prices, one move often makes both zones |
| Zones on 1h / 4h give stops large enough for the cost | open: median 16 to 18 ticks, about twice `ict_structure_engine` (7 to 8), but 1 in 10 is 5 or less. Only with a 20-tick minimum, which decides more than half of the stops (step 3) |

## 6. What earlier studies already said
| Study | Overlap | Result |
|---|---|---|
| `ict_structure_engine` | same author; first return to a gap or order block on 5m: the closest | same as random entries, -0.015 R |
| `level_regime` | first touch of a fixed level | coin flip |
| `swing_confluence` | several timeframes agreeing | small gain, died at a resting limit entry |
| `ict_ea` | gaps, order blocks, scores added up | lost before fees |
| `purple_levels`, `purple_pa` | levels, then a gap, limit at its edge | gains on dev, `purple_levels` failed 2022-24 |
| `hl_nesting`, `four_cases` | higher and lower timeframe nesting | shape yes, direction no |

**Really new here:** zones from the 1h and 4h themselves, their overlap as the place, and an order that waits there before price comes. The
idea behind it (an old fast move marks a place that holds) is not new and has failed here before.

## 7. Trials
None yet. Planned for step 4: **16 runs** = the 8 versions + 8 removal runs (without "both timeframes" and without the zone score, for each of the 4
`liq` versions). Liquidity needs no extra removal run: `noliq` is that run. Limits must allow for 8 versions. The versions share many
trades, so 8 good results would not be 8 proofs.

## 8. Traps for the port
- Use the bar order of the README. `cltester` candles are ready one 5m bar earlier than the script's: shift them.
- Keep list order and both effects of one adding pass (delete, then refuse). Use whole ticks; equal scores: first in list.
- Memory from the first bar. Our data starts June 2010; TradingView starts where its chart starts, so its zones can differ.
- Bars until 16:15 CT before September 2015; TradingView's session, holidays, roll dates and daily highs may differ.
- Equal highs or lows in `ta.pivothigh/low`: assumed older may be equal, newer not. Not proven.
- Two orders reached in one minute: same side, the nearer first; opposite sides, take the worse. Count how often.

## 9. Case against (Codex, Claude agrees it is open)
Both timeframes repeat the same move, so the overlap may add nothing; a limit there fills most surely when price goes straight through. Settled by
step 3 (can the stop and the number of trades work at 1 CL?) and step 4 (better than matched random resting orders, better than one timeframe?).

## 10. Dead ends
None yet.

## 11. Decision log
| Date | What |
|---|---|
| 2027-01-01 | Step 3: both agents agree, all 8 versions demanding, no stop by the rule. Both would go on to step 4. Minimum stop 20 ticks, fixed from cost alone |
| 2027-01-01 | Step 2: the first full comparison of the ports matched in every entry. Claude then changed one owner-swing detail without need and got it wrong: about 2% of the owner entries no longer matched. Fixed, test added, full match again |
| 2027-01-01 | Both readings compared: no conflict on a rule that changes an event. Codex's review of Claude's README found missing details (buffer, start-up, merge and touch clock, pool limits); added |
| 2027-01-01 | First touch: Codex took Claude's rule, because its own gave a new try each time a 1h zone was swapped at the same price |
| 2027-01-01 | Agents split on swings (1) and which order rests (3). Owner: test both of each, and with and without liquidity: 8 versions |
| 2027-01-01 | Owner: TradingView cannot replay that far. No check by eye: every result is for our port of the code, not proven equal to TradingView |

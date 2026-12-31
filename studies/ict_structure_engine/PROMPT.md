# Task: research the ICT Structure Engine on CL

This is a rule-based chart strategy from an open-source TradingView indicator, NOT a math model. Do not turn it into a formula, a regression or a forecast model. Test it as the script trades it.

## Strategy

- Name: `ict_structure_engine`
- Source: `studies/ict_structure_engine/source.pine`, ICT Structure Engine v6.3.0 by WillyAlgoTrader, https://www.tradingview.com/script/4Y1T9TrB-ICT-Structure-Engine-WillyAlgoTrader/ . Read all of it. The code is the rule; tooltips are only comments.
- Default behaviour, long side (short is the mirror):
  1. **Sweep**: price trades strictly below a sell-side level and closes back above it. Levels: swing pools, equal lows, previous day and week low, low of a finished session.
  2. **CHoCH up**, internal or external, by close, within 20 bars of the sweep (same bar allowed), on a bar inside a killzone (New York time). CHoCH both ways on one bar: no setup.
  3. **Displacement**: the leg must hold a bullish fair value gap of at least 0.2 x ATR(50), measured when the gap formed. Required even if the entry zone is an order block.
  4. **Zone**: the newest untouched bullish gap confirmed since the sweep, else a fresh order block made on this CHoCH.
  5. **First touch** of the zone within 30 bars. The bar must not close beyond the far side of the zone, and must close below the middle of the last closed 4h swing range. If this check fails, the attempt is used up.
  6. **Entry** at the close of that bar. Stop: below its low by 0.25 x ATR(14), at least 0.5 x ATR(14) from entry.
  7. TP1, TP2, TP3 = 1R, 2R, 3R. The stop goes to break-even after TP1. The whole position closes at TP3. A valid opposite signal reverses.
  8. One setup at a time; a new one replaces the old. An opposite CHoCH, expiry or a broken zone cancels it.
- Not part of the signal by default: Judas swing, rejection and propulsion blocks, SD projections, daily bias, score, RSI, premium/discount drawing. Do not port or test them. The limits on active zones (4 order blocks, 5 gaps, 6 pools a side) DO change signals.

## Traps already found

- The script's "win" only means TP1 was touched. If TP1 and the stop are hit in one bar, TP1 counts first, and a break-even exit is a "win". A pure coin flip shows about 50% wins on its dashboard while earning nothing before fees. Judge by money after fees, never by its win rate.
- Signals depend on hidden state and on where history starts: replay from the first bar of the data.
- Swings are known only some bars after they form. The 4h, day and week values must come from closed bars.
- Closest earlier studies: `cbr` (sweep, structure shift, pullback: failed validation), `ict_ea` (lost before fees), `rlm` (same author, unproven). Say what is really different here.

## Owner decisions (ask me to confirm each one in step 1; these are the recommendations)

| Question | Recommendation |
|---|---|
| Swing points: the script uses 10 / 3 / 5 / 5 bars each side; my own swing rule is mandatory in this repo | Script swings, as a written exception for this study, because other swings make it another strategy. Codex prefers my swing rule |
| Chart timeframe: the script leaves it open | 5 minutes, with 4h as higher timeframe |
| Entry: the script fills at the close, this repo uses limit orders | Limit at that close, from the next minute, for 5 minutes |
| Position while in a trade: the script reverses | One trade at a time, ignore signals until flat |
| Holding: the script holds overnight | Flat at 15:10 CT and at the contract roll |
| Size | 1 CL, no partial exits |
| Stop and target in one bar | Stop first, as `docs/ENGINE.md` says |

## Read first

`CLAUDE.md`, `docs/PROTOCOL.md`, `docs/ENGINE.md`, `docs/TOPSTEP.md`, `docs/SWINGS.md`, `docs/strategies/TEMPLATE.md`. For the research METHOD only: `research/mathlab/SSOT.md` sections 2 and 5, and `research/mathlab/diagnosis/D01.md`. Its models and verdicts are about other ideas and do not decide this one. Change nothing in `research/mathlab`.

## Files

- `studies/ict_structure_engine/SSOT.md`: single source of truth: state, next action, rules, beliefs, measurements, trials, dead ends, decision log. Any session must be able to continue from it and the files it links to.
- `docs/strategies/ict_structure_engine/README.md`: hypothesis, from the template, before any run.
- `strategies/ict_structure_engine.py`: the strategy, run with the normal cltester engine.
- `studies/ict_structure_engine/codex/`: Codex only.

## Roles

Claude is the BUILDER. Codex is the BREAKER: it codes the setup again from the written rules and the Pine source, without reading Claude's code, and tries to kill the idea. Results stay hidden until both find the same setups and trades. One claim, one reply, then one test decides. Data beats opinion. If undecided, the more pessimistic side stands. Only the owner decides about money, opening closed years, and paper or live trading.

## Data (CME trading days)

- Discovery: 2010-06-01 up to, not including, 2018-01-01.
- Confirm: 2018-01-01 up to, not including, 2022-01-01. Once, only if discovery passed, only with the owner's yes.
- 2022 and later: closed until the owner says so.
- `cltester.cli test --period dev` runs 2010-2021 in one go and would use up the confirm years. Write a small runner in `studies/ict_structure_engine/` that uses the same engine, refuses closed years and logs every run. Do not use the CLI test before confirm is done.
- Older studies here already used some of these years, so only new forward bars are truly clean. Say so in results.

## Order of work. Stop for the owner's OK after each step

1. **Understand.** Restate the rules so exactly that two people would mark the same setups. Get the decisions above confirmed. Name the belief about CL that must be true, and whether a past study already tested it.
2. **Show.** Find setups in discovery by code. Show 10 picked at random by seed, not the best ones, as charts that stop at the entry, so the owner can compare them with TradingView. Fix the port until they agree. Count setups a year. No results or profit yet.
3. **Arithmetic.** Setups a year, stop and target size, real cost, the results needed to break even and to pass the Combine at 1 CL. Say plainly if it cannot work.
4. **Does the setup matter?** Freeze spec and limits first. Compare with random entries of the same time of day, side, stop and targets. Then remove one condition at a time (sweep, killzone, displacement, premium/discount) to see which part does the work. Test the ruler first: a fake setup must show nothing, a planted effect must be found. Then one look.
5. **Backtest** only if step 4 shows a real advantage, large enough for step 3. One frozen version with the script's defaults. Match trade lists with Codex before showing profit. Show the owner's fill rules next to strict fills (price must trade 1 tick through) and a stressed cost, both fixed in advance. Check trades against raw bars. Then the Combine simulation.
6. **Confirm:** the same frozen version, once.

Every version tried counts as a trial, also the failed ones.

## Never

- Tune, flip or filter after seeing a result. The script has more than 50 settings: that is a trap, not an opportunity.
- Look again at the same question on the same data.
- Call something real because it is the best of many.
- Go straight from one failed test to the next. First answer: why did it happen, which belief did it damage, and how is the next step really different?

## Report

Plain words, short, verdict first. Say what is not proven, and when Claude or Codex were wrong. Give the commit command at the end of each step. The owner commits.

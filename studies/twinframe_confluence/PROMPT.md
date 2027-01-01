# Task: research TwinFrame Confluence HTF on CL

Rule-based chart script, NOT a math model. Do not turn it into a formula or a forecast model.

## Strategy

- Name: `twinframe_confluence`
- Source: `studies/twinframe_confluence/source.pine`, TwinFrame Confluence HTF v1.2.0 by WillyAlgoTrader,
  https://www.tradingview.com/script/nycYFSGU-TwinFrame-Confluence-HTF-WillyAlgoTrader/ . Read all of it. The code is the rule; tooltips are comments.
- First reading by Claude, **to be checked line by line in step 1**. Defaults, long side (short mirrors):
  1. Two engines build 1h and 4h candles from chart bars and keep their own zones.
  2. **Zones**: order block after a break of structure (OB+), early order block before it (OB), three-candle gap (FVG). An FVG that price
     closes through flips to the other side (iFVG), but iFVG takes no part in confluence.
  3. **Zone score** 0-10: impulse 0-4, freshness 3 minus 1 per touch, agreement with that timeframe's trend 0-2, age 0-1, early block
     minus 1. Zones under 4 do not count.
  4. **Confluence zone**: bullish zones of BOTH timeframes overlap. Score = 0.6 x best zone, +2 both timeframes, +1 order block and gap,
     +1 untouched liquidity near (chart swing low, previous day or week low, Asia or London low). Best 3 kept, both sides together.
  5. **Event** (the script's only entry-like alert): the low reaches the top of a confluence zone known on the bar before, and the
     low of the bar before was above it.
- **The script has no entry, stop or target.** Its own tooltip says the location is "not an entry signal". Everything after the event is
  our choice and must be fixed before any result.
- Not part of the confluence: SWP marks, reversal triangles, moving averages, iFVG, drawing. Do not port or test them, unless the owner
  asks for one as confirmation before step 3.

## Traps already found

- Confluence zones are built only on the last bar (`barstate.islast`, L1583). On history the script shows no past events. The
  port must rebuild them on every bar as if live. TradingView can only be compared in Bar Replay, date by date.
- The Stats section tests single zones, not confluence, and counts a move of one zone height (at least 0.5 ATR) before fees. The
  author says random gives about 45%. It proves nothing about money.
- Touches, zones and scores are hidden state: replay from the first bar. The unfinished 1h and 4h candle takes part in touches and in the
  view range; only closed candles may make zones.
- The chart timeframe changes the events: it sets the liquidity swings, the bar that touches and when the list is rebuilt.
- Sessions are in London time here, not New York.
- Closest earlier work: `swing_confluence` (several timeframes agreeing: small gain that died at a real limit entry), `level_regime`
  (first touch of a fixed level: a coin flip), `purple_levels` and
  `purple_pa` (levels and gaps, touch fills), `ict_ea` (gaps and order blocks, lost before fees), `ict_structure_engine` (first return to
  a gap or order block: same as random). Say what is really different here. Candidate answer: 1h and 4h zones, so larger stops.

## Owner decisions (ask in step 1; recommendations are only a start, argue them with Codex)

| Question | Recommendation |
|---|---|
| Swing points: script uses 3 bars each side on 1h / 4h and 8 on the chart; my rule is mandatory in this repo | Ask me. Last time I wanted both versions; that doubles the trials |
| Chart timeframe | 5 minutes, with 1h and 4h |
| Entry | Limit at the near edge of the zone, placed when the zone is known on the bar before |
| Stop | Beyond the far edge of the confluence zone, with a minimum size. Fix it from arithmetic, not from results |
| Target | One fixed multiple, chosen before any result |
| Which events | First touch of a zone only; one trade at a time |
| Holding | Flat at 15:10 CT and at the contract roll |
| Contract change | Memory runs on; skip a trade whose zone was made on another contract |
| Size | 1 CL, no partial exits |
| Stop and target in one minute | Stop first, as `docs/ENGINE.md` says |

## Read first

`CLAUDE.md`, `docs/PROTOCOL.md`, `docs/ENGINE.md`, `docs/TOPSTEP.md`, `docs/SWINGS.md`, `docs/strategies/TEMPLATE.md`. Method and lessons:
`studies/ict_structure_engine/SSOT.md`, its `step3_spec.md` and `step4_spec.md`, and its code for reuse (runner with year guard, trade simulator equal to
the engine, matched random partners, ruler test). Change nothing in `research/mathlab` or in closed studies.

## Files

- `studies/twinframe_confluence/SSOT.md`: single source of truth: state, next action, rules, beliefs, measurements, trials, dead ends, decisions.
- `docs/strategies/twinframe_confluence/README.md`: hypothesis and exact rules, before any run.
- `strategies/twinframe_confluence.py`: the strategy.
- `studies/twinframe_confluence/codex/`: Codex only.

## Roles

Claude is the BUILDER. Codex is the BREAKER: it codes everything again from the written rules and the Pine source, without reading Claude's code,
and tries to kill the idea. Results stay hidden until trades match. One claim, one reply, then one test decides. If undecided, the more
pessimistic side stands. Only the owner decides about money, closed years, and paper or live trading.

## Data (CME trading days)

- Discovery: 2010-06-01 up to, not including, 2018-01-01. Older studies used these years often: say so in results.
- Confirm: 2018-01-01 up to, not including, 2022-01-01. Once, only if discovery passed, only with the owner's yes.
- 2022 and later: closed until the owner says so.
- Do not use `cltester.cli test --period dev`: it would use up the confirm years.

## Order of work. Stop for the owner's OK after each step

1. **Understand.** Exact rules, so two people mark the same events. Decisions confirmed. The belief about CL that must be true, and whether an
   earlier study already tested it.
2. **Port and count.** Both agents, matched. Events a year, zone heights. 10 random charts that stop at the entry. No results.
3. **Arithmetic.** Stop size, cost, skill needed to break even and to pass the Combine at 1 CL. Limits fixed before the numbers. **If it
   cannot work, say so and recommend to stop.**
4. **Does it matter?** Freeze spec and limits. Ruler test first. Then one look against matched random entries, and with one
   condition removed at a time: both timeframes, zone score, liquidity.
5. **Backtest** only if step 4 shows an edge large enough for step 3. One frozen version, trades matched, strict fills and stressed cost next to the
   owner's rules, then the Combine simulation.
6. **Confirm:** same frozen version, once.

## Never

- Tune, flip or filter after seeing a result. Every version counts as a trial, also the failed ones.
- Look again at the same question on the same data, or call the best of many real.
- Go from a failed test to the next before answering: why, which belief did it damage, how is the next step really different?

## Report

Plain words, short, verdict first. Say what is not proven, and when Claude or Codex were wrong. Give the commit command after each step. The owner commits.

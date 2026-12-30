# Study: high/low nesting across timeframes

Status: closed 2026-12-29 after 3 rounds (each declared before its run). Result: `studies/hl_nesting/JOINT_VERDICT.md`. A study, not a strategy: no orders, no ledger row.

## Owner's question
A 4h candle holds only 4 1h candles, a 1h only 4 15m, a 15m only 3 5m, a 5m only 5 1m. Using only candle highs and
lows (open and close ignored), is there a pattern that is consistent across every timeframe alignment?

## Language (same on every timeframe)
Each candle against the candle before it, by which extremes it took: **U** high only (H > pH), **D** low only
(L < pL), **O** both, **I** neither. Works for a forming candle too (it can only add takes). Up/down mirrored.
Pairs: 4h/1h, 1h/15m, 15m/5m, 5m/1m. Candles: `cltester.swings.build_candles`. The 4h block from 13:00 CT has only
3 hours: left out of the 4h pair. No swing points are used.

The close is used only as the price at which the outcome starts (you must enter somewhere), never in a pattern.

## Two traps
1. **Geometry.** The high of 4 candles is in the first or last one more often than in the middle, in a coin-flip
   market too. Descriptive counts are therefore compared with *surrogates*: the same 1m bars, each mirrored up/down
   at random around the previous close. Volatility, bar size and time of day are kept; direction is destroyed.
2. **Hindsight.** "The parent's low is in child 1" is known only when the parent ends. Every pattern below uses only
   complete children plus the forming parent so far.

## Claude tests (dev only)
- **A anatomy**: which child holds the parent's high / low / both, against 20 surrogates.
- **B one pair**: at each child close, state = previous parent's letter x forming parent's letter so far x last two
  child letters x stage (first, middle, last child), mirrored = at most 384 cells. Outcomes: move to the next child's end;
  move to the end of the next parent-length window; does the last child's high break before its low (against fair
  (c-L)/(H-L)). Outcomes stop at 15:10 CT / roll, so a random walk scores exactly 0.
- **C full stack**: at each 15m close, letters of forming (or just completed) 4h, 1h and completed 15m, 5m, 1m =
  1,024 states, 512 after mirroring. Outcomes: move over the next 15m, 1h, 4h. Also the alignment score (U = +1, D = -1).

## A pattern counts only if
Same sign in all 4 pairs (B); BH 5% over every cell counted; discovered on 2010-06..2016 and same sign with p < 0.05
on 2017..2021; >= 9 of 12 years; n >= 300; and >= 1.4 ticks gross (fee 0.4 + 1 tick spread) for "tradable".
A survivor becomes a strategy only through docs/PROTOCOL.md. Validation and holdout are not loaded.

## Teamwork
Codex gets the question and the traps, not Claude's code or numbers, and picks its own method. Then each side attacks
the other's result; `studies/hl_nesting/JOINT_VERDICT.md` holds what survives.

## Round 2, declared 2026-12-29 after round 1 and before its run (post-hoc idea, dev, in-sample)
Round 1 showed less range extension than a coin flip on all pairs. Both sides entered at a child close; the natural
trade is a limit at the extreme itself. **D edge fade**: after child k (k = 1..N-1) closes, sell limit at the forming
parent's high and buy limit at its low, each side separate, live until the parent ends. One fill per side per k.
Exit: parent end, or one parent length after the fill. Fills: touch (owner rule) and strict (price must trade 1 tick through).
12 (pair, k) x 2 exits x 2 fills = 48 cells, next to 8 mirrored surrogates (they carry the fill-rule bias).
Same gates as above; "tradable" here = strict fill gross >= 1.4 ticks, or touch >= 1.4 AND strict > 0.4.

## Round 3, declared 2026-12-29 before its run (owner asked for the untested idea; dev, in-sample)
**E edge fade split by the previous parent.** Same order as D: after child k closes on time, sell limit at the forming
parent's high, buy limit at its low; live until parent end, roll or 15:10 CT. Exits: parent end or one parent length
after the fill, always flat at the 15:10 open. Child k and both earlier parents in the same contract.
Context, read in the direction of the level (for the buy at the low everything is mirrored):
- **E1 (primary)** previous parent's letter against the parent before it: *with* (U for a sell at the high), *against* (D), *inside*,
  *outside*. 4 contexts x 12 (pair, k) x 2 exits = 96 cells.
- **E2 (secondary)** is the forming extreme already *beyond* the previous parent's same extreme, or still *short* of it.
  2 x 24 = 48 cells.
Codex may add one rival context (E3), declared in its own plan before running; its cells join its count.
Only **strict** fills decide (touch is shown, with the coin beside it). BH 5% on discovery 2010-16 over all strict cells, two-sided.
**Pass**: one context and exit rule with, in all 4 pairs (at one or more k), discovery BH, 2017-21 same sign with p < 0.05,
>= 9 of 12 years, n >= 300 in each period, and strict >= 1.4 ticks in 2017-21. Partial success (some pairs) is reported as a lead only,
after comparing with how many such cells the coin paths produce. A reliably *negative* cell means a breakout, which
needs a stop entry: outside the owner's limit-only rule, so reported but not a candidate.

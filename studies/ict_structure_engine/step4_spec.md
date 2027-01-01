# Step 4: does the setup matter? Frozen 2027-01-01, before any outcome was seen

For knowledge only (owner). Step 3 already says it cannot pass the Combine; nothing here can change that. Discovery
years only (2010-06..2017). One look. Results stay hidden until both agents have the same trades.

## 1. Trade
Signal as in `docs/strategies/ict_structure_engine/README.md`: usable = outcome `signal`, roll 0, completes in its own session, next
minute at `sess_minute` < 1330. C = signal close, R = |C - stop| in ticks. Long written, short mirrors. Every signal is its own trade;
overlaps are ignored. Bars are 1m from the one after the signal bar (`avail`). Rules of `cltester/engine.py`:
- Limit at C for 5 clock minutes (`expire_min` 5), a touch fills, fill = min(open, C). Not filled: no trade.
- Fill minute: low <= stop is a stop at min(fill, stop). No target on that minute.
- Each later minute in this order: `sess_minute` >= 1330: out at the open. Break-even close (below): out at the open. Open <= stop: out at the
  open. Open >= target: out at the open. Low <= stop: out at the stop. High >= target: out at the target. Last minute of the contract or the
  trading day: out at the close.
- Target C + 3R. TP1 = C + 1R. Break-even: at the first minute of each new 5m clock slot, look at the minutes after the fill minute
  that are over. If one reached TP1 for the first time: when the last close is below C, out at this minute's open; else the stop is C from
  this minute on. Done once.
- Result r = (exit - fill) / R, before costs.

## 2. Random partner entries (controls)
For every signal: 5m candles of the same clock slot in New York, 1 to 60 discovery trading days before or after, ATR(14)
between 0.8 and 1.25 times the signal's, usable by the same session rule, and not a signal of that version on that side. Draw 20 at
random without replacement (all if fewer). Same side, same R in ticks, C = that candle's close, same trade rules. Under 5 filled partners: the
signal is left out and counted.

## 3. Number
d = r of the signal - average r of its filled partners, over filled signals. Main number: average d, with a standard error that
groups signals of one trading day. Also: average r, average ticks, fill share, outcome shares. Nothing else is looked at.

## 4. Conditions removed, one at a time (each version)
- **sweep**: no sweep needed or used up; the leg starts 20 bars before the CHoCH bar (that bar stands for the sweep bar in
  the gap, zone and roll rules).
- **killzone**: a setup may arm at any hour.
- **displacement**: no gap needed in the leg; zone choice unchanged.
- **location**: no 4h check.
Look at the **extra** signals: usable in the run without the condition, absent from the full run (same side and candle). Their average d says what
the condition kept out. Value of a condition = average d of the full run - average d of the extras.

## 5. Ruler test, before the look
- Fake setup: each signal is replaced by one of its own partners, judged against the others, 1,000 times. Two-sided 5% alarms must
  be between 3% and 7%.
- Planted effect: in the same fakes, 1 of 16 trades at random goes up by 4R (+0.25R on average). It must be found at the 2.5% level in at
  least 80% of 1,000 fakes.
If either fails: stop, no look.

## 6. Verdicts, fixed now
Two versions, so each is tested two-sided at 2.5% (2.24 standard errors).
- **MATTERS**: average d above 0 by more than 2.24 standard errors.
- **HARMS**: below 0 by as much.
- **TOO SMALL TO PAY**: not MATTERS, and the upper end is below the stress break-even (0.245 `script`, 0.266 `owner`).
- **UNCLEAR**: everything else.
Conditions: 8 comparisons, each needs 2.73 standard errors to count. Anything less is "not shown".
No filter, side, hour or year split is looked at, and no follow-up run on these years whatever the result.

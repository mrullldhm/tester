# ict_structure_engine (ICT Structure Engine v6.3.0, WillyAlgoTrader)

Status: dropped, pending the owner's word (2027-01-01: no gain over random entries, and the Combine is out of reach by arithmetic)
Source: `studies/ict_structure_engine/source.pine` (Pine line numbers below as L123). State and log:
`studies/ict_structure_engine/SSOT.md`. Code (later): `strategies/ict_structure_engine.py`.

## Hypothesis
Stops rest beyond obvious lows. When CL trades through such a low and closes back above it, the sellers who joined
are trapped. If price then breaks a small swing high with a fast leg that leaves a gap, real buyers have arrived.
Their unfilled interest sits in that gap, so the first return to it, low in the 4h range, goes up further than a
random entry of the same time, side and stop. Other side: late breakout sellers and stopped-out longs.

**The belief that must be true:** the ORDER sweep, break, gap, first return tells something about CL's direction
over roughly the next 1 to 3 stop distances that time of day alone does not. If the setup equals a random entry
there, nothing is left to trade.

## Rules (long; short is the exact mirror)
Bars are 5m. Everything happens once per bar, at its close. "Above/below" is strict; "at" is written out.
Prices are in $; levels are whole ticks. One bar runs these stages in this order (order changes signals):

**0. Indicators.** ATR(n) = Wilder average of true range (first value = plain mean of n), n = 50 for zones, 14 for
risk (L619-620). Confirmed pivots of length n: a high with n lower highs on each side, known n bars later;
three separate sets: external n = 10, internal n = 3, liquidity n = 5 (L631-636). Ties: see Open facts.

**1. Key levels** (L1283-1319). On the first bar of a CME trading day PDH/PDL become the last finished day's high and
low; same for PWH/PWL at a new week. Sessions, New York time, by bar open, end excluded: Asia 20:00-00:00, London
02:00-05:00, NY AM 07:00-10:00, NY PM 13:30-16:00. On the first bar after a session its high and low become levels.
A new level replaces the old one of the same name, taken or not. Max 12 levels, no other cap.

**2. Sweeps** (L1091-1130, 1149-1174, 1322-1334). For every live level, on this bar:
- low < level and close > level: **sell-side sweep**. The level is gone.
- low < level and close <= level: level taken, no sweep. The level is gone.
Only the bar of the newest sell-side sweep is remembered, with no memory of which level it was. After this, a
liquidity pivot low confirmed on this bar becomes a pool (so it can be swept from the next bar on). If an existing
sell-side pool is within 0.1 x ATR(50), the oldest such pool absorbs it (keeps the lower price and its age); else it
is added and only the newest 6 per side stay.
**A plain swing low counts exactly like equal lows** (L145): equal lows only change the label.

**3. Structure** (L515-545, 1392-1393). External and internal each hold the newest confirmed pivot high and low and a
trend that starts at 0. A newer pivot always replaces the older, even a lower high. Close above a pivot high not
broken before: break up, trend becomes up; it is a **CHoCH up** if the trend was down, else (up or 0) a BOS. If one
close is above the high and below the low (possible when the newest low lies above the newest high), up wins and both
are used.

**4. May a setup arm?** (L1422-1425) All of:
- CHoCH up, external or internal, and no CHoCH down of either kind on this bar;
- the bar opens inside one of the four sessions;
- the newest sell-side sweep is 0 to 20 bars old and has not yet armed a setup;
- at least 50 bars of history.

**5. Order blocks (OB)** (L762-795, 890-940, 1428-1445). First update the old ones, then maybe add one.
- Update, from the bar after birth: close below the bottom: broken, becomes a bearish "breaker" (never an entry
  zone, but it takes a place on the other side and keeps its old age in the queue); a broken breaker is deleted. Else first overlap with the bar's range:
  touched.
- New one only on an **external** break up on this bar, BOS or CHoCH. An internal CHoCH alone makes none.
  Search the bars from the one before this bar back to the broken pivot high's bar (max 300): lowest low (newest wins
  ties). From that bar and up to 2 older ones inside the search, the first with close < open; none: no OB.
  Bottom = lowest low. Top = max(open, close) of that red bar; if the height is under 0.1 x ATR(50), its high; if over
  1.5 x ATR(50), cut to 1.5 x ATR(50) above the bottom.
  Born touched if, after the lowest bar, some low was above the top and a later low (this bar included) was at or
  below the top.
  Not made if under 1 tick high, or if it overlaps an untouched bullish OB by more than half of the smaller one.
- Newest 4 per side stay, touched ones and breakers count.

**6. Gaps (FVG)** (L755-757, 1019-1046, 1483-1492). First update old ones, then maybe add one.
- Update, from the bar after birth: bar range overlaps the gap: touched (this is the only touch that can enter).
  low <= bottom: deleted. Else the top shrinks to the low.
- New bullish gap on this bar (third of three): low > high two bars ago, the middle bar closes above that high, and
  the gap >= 0.2 x ATR(50) of this bar. Bottom = high two bars ago, top = this low.
- Newest 5 per side stay, touched ones count. **A waiting setup dies if its gap is pushed out.**

**7. The waiting setup** (L1498-1523). At most one, either side. In this order:
1. more than 30 bars since arming: dropped;
2. CHoCH the other way (external or internal, any time of day): dropped;
3. its zone was touched on this bar and the close is at or above the zone's bottom: the attempt is used up now.
   **Signal** only if close < middle of the 4h range; else skipped;
4. zone deleted, broken or pushed out: dropped.

4h range (L555-614, L638): newest confirmed 4h pivot high and pivot low (length 5 each side) from the last 4h bar that
closed **before this 5m bar opened**. The last 5m bar of a 4h block does not see that block yet. 4h blocks start at
17:00 CT. Not widened by newer prices. Missing, or high <= low: skipped.

**8. Arming** (L1525-1554). If stage 4 allows:
- displacement: a bullish gap (rule 6 size) completed on one of the bars after the sweep bar up to this bar; when the
  sweep is on this bar, this bar. The gap may already be touched or filled. None: no setup, and the sweep stays
  usable for a later CHoCH;
- zone: newest untouched bullish gap completed on the sweep bar or later; none: the untouched OB made on this bar;
  none: no setup, the sweep stays usable;
- the new setup replaces a waiting one. The sweep is used. It waits through the next 30 bars; this bar cannot enter.

**9. Trade** (L1571-1807). C = close of the signal bar, L = its low.
- Stop = min(L - 0.25 x ATR(14), C - 0.5 x ATR(14)), rounded down to a tick. R = C - stop.
- TP1, TP2, TP3 = C + 1R, 2R, 3R. TP1 and TP2 close nothing. Only TP3 closes the whole position.
- Script: exits are checked from the next bar. After the bar that first touches TP1 the stop moves to C; if that bar
  closes below C the position closes at that close, unless it also reached TP3 (then TP3). A bar that touches TP1 and the stop counts TP1. A signal the
  same way during a trade is ignored; an opposite one closes and reverses.
- Repo version: owner decisions below.

## Two versions (owner, 2027-01-01)
**`script`**: the pivots above (10 / 3 / 5 on 5m, 5 on 4h). Written exception to docs/SWINGS.md, for this study only.

**`owner`**: every pivot comes from `cltester.swings.swing_state` (docs/SWINGS.md). All other rules stay the same.
- 5m owner swings feed external, internal and pools alike, so there is one structure instead of two. Claude's reading: it adds no new
  setting. Owner to confirm.
- State is read at the 1m bar where the 5m candle is complete (`avail`). When the current swing high is a candle
  newer than every swing high shown before: it is a new pivot high (not broken yet, and it goes to the pools in stage 2).
  When an older one comes back because the newest was removed: it is current again, keeps its broken mark, and is not
  added to the pools again. Lows mirror. A side without a swing has no level. Pools already added stay.
- 4h range: 4h owner swing high and low, read at the last 1m bar before the 5m bar opened.

## Decisions 2 to 9 as used
Section 3 of `studies/ict_structure_engine/SSOT.md`. For the port:
- 5m candles from `cltester.indicators.tf_candles` (clock aligned; no candle where no trade). Signal bar = `avail`.
- Prices in whole ticks. ATR on 5m candles over the whole series, contract jumps included.
- Day = `trading_day`; its high and low come from all its 1m bars; "previous" = the last day with bars. Week = Monday to
  Friday trading days. Levels exist from the second day and week on.
- 4h blocks: trading day plus `sess_minute // 240`. The block before the one holding this 5m bar is the last closed.
- Contract change: state runs on. A signal is marked `roll` and not traded when `raw_symbol` differs between the sweep
  bar and the signal bar. Also not traded: a candle that completes only in the next session.

## Open facts (settle against TradingView in step 2, not by choice)
1. Ties in `ta.pivothigh/low`. Working rule: older bars may be equal, newer bars must be strictly lower, so the last of
   equal highs counts (Codex, from a community copy of the function; no official statement found).
2. TradingView's own roll dates for CL1! against our volume roll.
3. Its day and week boundaries on holidays, and its CL session before September 2015 (our bars then run to 16:15 CT).

## Parameters and trial budget
Script defaults only. **2 versions** (`script`, `owner`), each with 4 one-condition-removed runs in step 4. Every one counts, and
each limit in steps 4 and 5 must allow for two tries. No choosing the better one and reporting it alone.

## Pass criteria
Step 4 and 5 limits are frozen before those steps. Gates from docs/PROTOCOL.md apply on top.

## Results
No backtest after costs. Setup against matched random entries, 2010-06..2017, in-sample, before costs, 2 versions: -0.015 R for both
(`studies/ict_structure_engine/SSOT.md`, section 4c).

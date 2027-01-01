# twinframe_confluence (TwinFrame Confluence HTF v1.2.0, WillyAlgoTrader)

Status: hypothesis (step 3, 2027-01-01: arithmetic demanding but not impossible; nothing tested).
Source: `studies/twinframe_confluence/source.pine` (line numbers below as L123). State and log:
`studies/twinframe_confluence/SSOT.md`. Code: `strategies/twinframe_confluence.py`.

## Hypothesis
A fast move on the 1h and on the 4h chart leaves a price area where buying was stronger than selling. Where both areas
overlap, unfilled buyers of two horizons wait. When price falls back to that overlap, it turns up more often than after a
random long entry at the same time of day, with the same stop. Other side: short-term sellers who sell into the area.

**The belief that must be true:** the PLACE (1h and 4h zone at the same price) tells something about CL's direction over the
next 1 to 3 stop distances. If an entry there equals a random entry, nothing is left to trade.

## Rules (long; short is the exact mirror)
Script defaults, 5m chart. One pass per 5m bar, at its close, in this order (order changes events):

**1. Build 1h and 4h candles** (L752-764, 1437). The first 5m bar of a new 1h / 4h block closes the old candle. So a closed
candle is known only at the close of the **first 5m bar of the next block**, normally 5 minutes late; after a gap, at the first bar that exists;
the day's last candle only after the 17:00 CT reopen. Until the first block change there is no candle at all. The newest 120 closed candles are
kept; the new one is added before any zone work, and all searches below stop at the oldest kept one. 1h and 4h run the same code, each with its own memory. 1h goes first.

**2. When a candle closes** (L686-715), in this order. `ATR` here = the value before this candle.
ATR: first value = first true range, then the plain mean until 14 candles, then Wilder 14. No zone without ATR > 0 and height > 0.
1. **Remove** bullish zones with close < bottom, and zones more than 150 candles older than their source candle (L620-638).
   A gap closed through becomes an inverted zone of the other side: never in confluence, but it takes one of the 80 places,
   counts its age from this candle, and never flips again. Flipped even when it also expires on this candle. Added in old list order.
2. **Gap (FVG)** (L640-660): low of this candle > high two candles ago, by at least 0.1 ATR. Zone = between the two. Source =
   the middle candle. Impulse = body of the middle candle / ATR, whatever its color.
3. **Swings** (L662-684): 3 candles each side; older ones may be equal, newer ones must be strictly lower (high). Known 3 candles later.
   A new swing replaces the old one, broken or not, higher or not.
4. **Early order block (OB)** (L580-611): this candle is green. Source = newest red candle among the 3 before it. This is the
   first close above the source's high since the source. The lowest low from the source to now is strictly below the lows of the 10
   candles before the source (fewer at the start of the data, at least 1). Distance from that low to this close >= 0.5 ATR = impulse. Zone = that low up to the source's
   high, at most 1.5 ATR high.
5. **Break up (BOS)** (L703-708): close above the swing high, once per swing. Trend = up. Every bullish order block whose source is
   the swing candle or newer becomes confirmed. Then one **confirmed block (OB+)** is searched (L545-577): lowest candle from the
   swing high to now (newest wins ties); from it back up to 5 more candles, also before the swing, the first red one is the
   source; **no red one: the lowest candle itself, whatever its color**. Zone = lower of both lows up to the source's high.
   Needs: source older than this candle, close > top, height <= 1.5 ATR, largest green body from the lowest candle on >= 0.7 ATR (= impulse).
6. Break down: mirror, after the break up.

**3. Adding a zone** (L495-520). Checked against zones of the same timeframe, side and kind, newest first:
- same source candle: no new zone. The old one keeps its bounds, impulse and touches; it becomes confirmed if the new one is.
- overlap >= 70% (of the smaller for blocks, of the larger for gaps): the **old one is deleted** and the new one starts with 0
  touches. Exception: a confirmed block replacing early ones takes the highest touch count, and the last-hit
  time of the one deleted last.
- Both can happen in one pass: an overlapping zone is deleted, then a same-source zone stops the new one. Keep this.
- More than 80 zones: the one longest in the list goes, inverted ones counted.

**4. Touches** (L731-750), every 5m bar, after 2 and 3. low <= top is a hit. It counts as a new touch only if at least one whole 1h (4h)
candle since the last hit had none; every hit renews that clock, counted or not. Long contact is one touch. A zone can be touched by the very bar that reveals it.

**5. Zone score** (L488-493), 0 to 10: impulse 0 at 0.5 ATR to 4 at 2 ATR; 3 minus touches, not below 0; trend of its own
timeframe with it 2, none yet 1, against 0; age 1 falling to 0 at 150 candles; early block minus 1. Never below 0.

**6. Liquidity**, 5m bars (L828-880, 1464-1493, 1548-1571).
- Pool: 5m swing low, 8 bars each side, known 8 bars later. Within 0.15 ATR(14, 5m), edge included, of one never pierced: merged into the
  newest such pool, lower price and old age kept. Broken: gone at once. Any other: gone after more than 1,000 bars since its first swing. At most 120, both sides, swept ones counted.
- Key lows: previous trading day, previous week, last finished Asia (00:00-08:00 London) and London session (08:00-13:00 London). Each
  new one replaces the old one and starts untouched.
- Trade below the level: pierced. A close at or above it on that bar or the next: swept. Else broken. Both no longer count. **Pierced
  but not yet decided still counts as untouched** (one bar).

**7. Event test** (L1573-1582), against the list made at the **previous** bar: low <= top of a bullish confluence zone and the low of
the bar before > its top. The first hit in list order (highest score) is the event; one per bar, long or short. Nothing is asked about the bar's
close: a bar that falls straight through the zone is an event too.

**8. Rebuild the confluence list** (L1065-1119). The script does this only on the last bar; our port does it on every closed bar, as live. All zones that are not inverted: 1h in list order, then 4h in list order.
Each zone with score >= 4, close >= its bottom, and at least partly inside the view is a start. Walk through the list once: every other zone of the same
side with score >= 4 that overlaps the **current** area by more than 0 and at least 20% of the smaller height cuts the area down to the overlap.
So the result depends on list order, and the area can become very thin.
- Keep it if both timeframes took part, close >= its bottom, and it is partly inside the view. The others that only cut the area need no close or view test.
- View: highest high to lowest low of the last 29 closed candles plus the open one, on both timeframes (about 5 days).
- Score = 0.6 x best zone score + 2 + 1 if a block and a gap took part (any timeframe) + 1 if untouched liquidity (pool or key low) lies inside the area
  widened by 0.25 ATR(1h), edges included.
- Take the highest score first (tie: first in list), skip any that overlaps or lies closer than 0.25 ATR(1h) to one already taken, also of
  the other side (a gap of exactly that size is allowed). Stop at 3.

Start: first bar of the data. No event in the first 50 bars; memory fills from bar 1.

## What we add (numbers = SSOT section 3)
Owner: 1, 3 and 11 both ways = 8 versions; all other rows confirmed 2027-01-01.
- **Liquidity (11):** `liq` = as the script. `noliq` = the 1 point for liquidity is never given; nothing else changes.
- **Order (3):** `all`, described here; `best` = only the allowed zone with the highest score gets an order.
  At each 5m close, a limit at the near edge of each listed zone, good for the next 5 minutes, then renewed from the new
  list. Only if that bar's low is above the top, so an order that is reached equals an event.
- **First touch (6):** only if every contributing zone whose top IS the area's top has 0 touches at that close. The other zone, with the higher
  top, is normally reached first, so "all untouched" would exclude nearly everything. Known hole: a zone replaced by a 70% overlap
  starts at 0 again.
- **Stop (4):** 1 tick below the area's bottom, but at least 20 ticks from the limit (fixed in step 3 from cost alone). **Target (5):** 1R from the planned limit and stop.
- **Contract (8):** no order if any contributing zone used a candle of another contract, from its first searched candle to the candle that made it.
- No order from the last bar of a trading day into the next (docs/ENGINE.md). Flat 15:10 CT.

**Swings (1):** `script` = the rules above, a written exception to docs/SWINGS.md for this study only. `owner` = every swing comes from `cltester.swings`: 1h, 4h, and 5m for pools. A swing counts as new when its
candle is newer than every earlier one of that side; only then it can be broken again or become a pool. Read at the same bar on which the script
closes the candle. All other rules stay.

## Port notes (fixed 2027-01-01, before the code)
Shared by both agents, so that a difference means a wrong reading and not another choice.
- **Bars.** 5m candles of `cltester.indicators.tf_candles`, no candle where no trade. 1h block = clock hour; 4h block = trading day plus
  `sess_minute // 240`. The first, partial block of the data makes no candle; the next one is number 1. Day = `trading_day`, week = Monday to Friday
  trading days; "previous" = the last one with bars.
- **Numbers.** Prices in whole ticks. Every comparison with an ATR, a share or a score uses a tolerance of 1e-9. 5m ATR = Wilder 14, 0 until it exists.
  Equal 5m swings: older may be equal, newer must be strictly beyond.
- **Contract number** goes up by 1 at every change of `raw_symbol`. First searched candle of a zone: gap = first of the three; early block = oldest of
  the up to 10 candles before its source; confirmed block = the older of the broken swing candle (or the oldest kept) and the source. A zone that stays when a
  duplicate is refused keeps its own. A zone fits an order if the first minute of that candle has the order's contract number.
- **Allowed zone** at the close of candle B (long): in the list built at B; low of B > top; every contributing zone whose top is the area's top has
  0 touches; every contributing zone fits the contract of B's last minute. `best` = the allowed zone that comes first in the list.
- **Order** from B works on the 1m bars after `avail` of B, up to and including `avail` of the next candle. Only bars of B's own trading day and contract, and
  before 15:10 CT. Reached = 1m low <= limit.
- **Entry** of a version = the first 1m bar that reaches one of its orders. Same side: the order nearer to price. Both sides in one
  minute: both are listed with `both = 1`. Open trades are not looked at yet: that needs exits (step 4).
- **Owner swings.** 1h and 4h: `swing_state` at the last 1m bar of the 5m candle that closes the block. 5m: at `avail` of the 5m candle. New swing = its
  candle is newer than every one shown before on that side, at these reading points: it can be broken, and on 5m it becomes a pool (high first).
  If an older swing is current again, it is the level again and keeps its broken mark. No swing: no level.

## Parameters and trial budget
Script defaults only. **8 versions.** Step 4: these 8, plus the 4 `liq` versions without "both timeframes" and without the zone score: 16 runs,
all counted. Limits in steps 4 and 5 must allow for 8 versions. No choosing the best one and reporting it alone.

## Pass criteria
Step 3 and step 4 limits are frozen before their numbers. Gates of docs/PROTOCOL.md on top.

## Results
None. Entry counts: `studies/twinframe_confluence/SSOT.md`, section 4a.

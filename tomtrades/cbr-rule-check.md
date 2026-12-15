# CBR / 30m Reverse rule check

**Result.** Lessons 16–20 support looking for a reversal after a directional extension into a relevant area of interest, with a structure break and evidence of follow-through. Lesson 20 demonstrates a nested lower-timeframe shift, a stop beyond a local extreme, and a target near the midpoint of the preceding move. The reviewed material does not establish a reproducible timer start, a universal one-minute confirmation rule, or a single order-placement rule for every CBR / 30m Reverse trade.

Video timestamps below are playback positions. Chart times are separately identified. This is a targeted review of visible charts, slides and sampled English captions. Lesson 19 is a PDF.

## What the lessons establish

| Question | Evidence | What remains unclear |
|---|---|---|
| **When does the extension timer start?** | **L19, Trade Setups** labels the setup **30m Reverse** and associates reversals with more rangebound, lower-volume conditions. **L20 4:50** draws the extension from a local swing high down to the ensuing low. **L20 10:35** distinguishes a directional stretch from price chopping into the area. | The drawing establishes the example's **price-leg anchors**. I could not verify which bar starts a **timer**. The hour open, swing-origin bar, first displacement bar, and AOI touch are distinct possible timestamps. The material also leaves open whether 30m denotes a minimum extension duration, a point in the hour, or an entry window, and how to handle interruptions or resets. |
| **What confirms the one-minute shift?** | **L17 0:48 and 1:53** show a bearish shift as a move through the prior higher low, then a return toward a horizontal zone and downside follow-through. **L17 4:29** shows a smaller shift within the larger shift. **L19, Candle Behavior** illustrates a bullish change from temporary lower highs and lows to higher highs and lows at support or an AOI. **L20 6:21** calls out price taking a prior low as it approaches the reversal area. **L20 7:52–8:31** looks at five-second detail, cautions against treating a marginal break as enough, and identifies a shift within a shift. | Which one-minute swing qualifies, whether candle close or wick penetration is enough, whether a new swing in the opposite direction must be confirmed, and whether the nested shift or a retest is mandatory. The five-second walkthrough does not establish that a five-second trigger is required on every one-minute setup. |
| **Where is entry?** | **L16 ~5:03 and 8:35** shows that candidate levels are selected relative to condition and the previous move. One example references a zone near 50%. **L17 1:53 and 4:29** draws a short entry at a shaded zone on the pullback, with a finer shift in the second diagram. **L20 8:31–8:40** marks an illustrative long after a nested turn and a rebound into a local marked band. | First break, retest, nested confirmation, or close as the precise fill trigger. Market versus limit order, allowed slippage, entry at a particular zone boundary, and signal expiration are unverified. |
| **Where is the stop?** | **L17 1:53** draws a wider short stop above the larger swing region. **L17 4:29** draws a tighter short stop above the smaller structure. **L20 8:40–8:50** places the illustrative long stop beneath the local low of the reversal structure. **L19, Example** puts the stop behind the prior hourly high in a bearish **continuation** example. | Which structural extreme governs each reversal variant and the buffer in ticks or price units. The handbook continuation example cannot supply the reversal stop rule. |
| **Where is the target?** | **L20 8:50** explicitly targets toward 50% of the preceding move and places the tool near the upper shaded band. The tool shows **7.812** of target distance against **4.061** of risk, or **1.92R**. At **9:10**, the replay shows price pushing through that band. | The universal leg anchors, whether 50% is a fixed target or an AOI used with discretion, minimum reward-to-risk, partials, and exit handling. L16's 50% entry-area example and L20's 50% target refer to different decisions. |

**Candle context.** L18 **10:31** discusses price relative to the previous candle close. At **22:23**, the slide lists 1m, 5m and 15m for market structure and a different set of timeframes for candle behavior, including 30m and 1h. Treat candle clock, extension elapsed time, and entry chart timeframe as separate variables. L19's bearish continuation chart has chart labels 12:00, 12:05, 12:10 and 12:32. Its 12:32 flip does not identify a reversal timer start.

## Worked XAUUSD replay example

The clearest **price-labeled XAUUSD example** is supplemental to the requested lesson range. It comes from **L35, 81% Winrate Backtesting Session, 30:20**, on one-minute OANDA XAU/USD in FX Replay. L20 supplies the model walkthrough above. The L35 example illustrates how the short was annotated and why a premature entry matters. Its exact CBR classification and timer anchors are unverified.

1. **Context.** A sharp upward run approaches a shaded upper region. The instructor annotates a short and says he probably should have waited. The visible frame does not establish which one-minute break or retest he required before the fill.
2. **Entry marker:** **3,330.832**. **Stop marker:** **3,332.302**, above the entry. **Target marker:** **3,327.765**, in the lower marked region.
3. **Payoff.** Initial risk is **1.470** in price units. Planned reward is **3.067**, or **2.09R**. The annotation reports a loss equal to the stop distance, approximately **−1R** before costs.
4. **Replay check.** Record the origin of the up-leg, the first AOI touch, the last confirmed one-minute higher low, its first downside break or close, and any retest as separate events. Score this example as **annotated loss, setup eligibility unverified** until the timer and confirmation event are established. The visible price markers are chart annotations.

L20's comparable bullish sequence is at **4:50** (high-to-low extension drawn), **6:21–6:31** (prior low taken and local reversal area marked), **7:52–8:31** (finer structure and nested shift), **8:40–8:50** (entry, stop and target drawn), and **9:10** (subsequent move). The **7.812 ÷ 4.061 = 1.92R** in that example is a measured illustration. No absolute price labels were readable in those sampled frames.

## Before backtesting

Record `hour_open`, `extension_origin_bar`, `extension_extreme_bar`, `first_aoi_touch`, `first_1m_swing_break`, `first_1m_close_beyond_swing`, `nested_shift`, `retest` and `fill` independently. Leave the timer-start and eligibility definitions unresolved. If testing a hypothesis, name the chosen timer anchor, swing rule, entry trigger, invalidation buffer and midpoint anchors explicitly in that test version.

## Sources

- [Lesson 16 — AOI's (ER & Levels)](https://whop.com/premium-membership-ba-890f/exp_hjSIpKWGEsioF9/app/courses/cors_m0FbycB7zzx9q/lessons/lesn_HHa9qkb8XeXWy/)
- [Lesson 17 — Entry Model (Shifts)](https://whop.com/premium-membership-ba-890f/exp_hjSIpKWGEsioF9/app/courses/cors_m0FbycB7zzx9q/lessons/lesn_tRnLEVAJmkg4V/)
- [Lesson 18 — Candle Behavior](https://whop.com/premium-membership-ba-890f/exp_hjSIpKWGEsioF9/app/courses/cors_m0FbycB7zzx9q/lessons/lesn_WnUSlHVrGo3I9/)
- [Lesson 19 — Candle Behavior Handbook](https://whop.com/premium-membership-ba-890f/exp_hjSIpKWGEsioF9/app/courses/cors_m0FbycB7zzx9q/lessons/lesn_UavfeqoyM74mt/)
- [Lesson 20 — Putting it all together into Models](https://whop.com/premium-membership-ba-890f/exp_hjSIpKWGEsioF9/app/courses/cors_m0FbycB7zzx9q/lessons/lesn_tg5OVPAAG44Ow/)
- [Lesson 35 — 81% Winrate Backtesting Session, supplemental chart](https://whop.com/premium-membership-ba-890f/exp_hjSIpKWGEsioF9/app/courses/cors_m0FbycB7zzx9q/lessons/lesn_DDcfdYnGc7UAk/)

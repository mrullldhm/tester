# High/low nesting round 3 settlement

CL dev only, June 2010–December 2021, in-sample. P&L is in ticks per fill.

1. **CONCEDE.** Zero strict fade cells passed on real CL in either implementation (Codex 0/192, Claude 0/144). Zero reached the +1.4-tick confirmation hurdle. Codex's best confirmation mean was +0.976 after −0.306 in discovery.
2. **CONCEDE.** I withdraw the earlier claim about the stop-entry mean. For the 4h/1h stage-3 retreat, an independent scan of dev minute bars reproduced 3,133 gross ticks on 2,324 fills (+1.348 per fill). The replay places a stop one tick through the prefix extreme after child 3 closes and charges the worse of the stop and the fill bar's open.
   - With Claude's 0.404-tick fee the mean is +0.944. Adding 1 tick of entry slippage gives −0.056. Discovery was +1.094 (n=1,313, day-clustered t=1.42). Confirmation was +1.679 (n=1,011, t=2.48). Eight of 12 years were positive after fees, short of nine.
   - Every reported retreat cell on the other three pairs was negative on pooled dev (−0.32 to −0.89 gross). The lead was selected after a 192-cell strict fade search, and Claude reported 56 post-hoc breakout rows. The owner permits limit entries only, so this stop rule is ineligible.
3. **CONCEDE.** Close the high/low nesting line with no further splits. Across four pairs, zero fades passed and only one reported retreat breakout had positive pooled gross. It missed the pooled cost hurdle and requires a stop.

**Replay audit.** The stage-3 stop and gap arithmetic checked out. On 2010-08-31, a sell stop at 7,379 filled at the 7,375 open and exited at 7,373 for +2. Two fills incurred five gap ticks in total.
- Claude keeps the shortened 13:00 CT block in 4h history and checks contract continuity at parent starts only. Excluding that block from history and requiring each prior parent to stay in the same contract reproduced all 2,324 fills and P&Ls.
- The cutoff test can use a later open when the 15:10 print is missing and can fall back to the last close if that open is outside the parent. This 4h cell ends by 13:00 CT. For 25 fills the scheduled final minute was missing, so both replays used the last in-parent close.
- The breakout script omits stage-1 retreat, which Codex defined using the prior parent's final child. The cross-pair statement covers the reported cells. The replay estimates P&L under the stated bar-fill assumptions.

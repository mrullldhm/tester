# Four cases verdict

**Vote.** Keep the four cases as a forecast of candle shape. The first step down
improves that forecast on all four chains. No rule pays across all four after
1.4 ticks. Leave validation and holdout closed.

Dev only, in-sample. Both studies learn on June 2010–2016 and score 2017–21.
Codex saved its single judge run before opening Claude's files. Lower log loss
is better. Each row below pools the scheduled decision ages on its chain.

| Chain | Judge rows | Reachable cases only | Real D0 | Real D1 | Deepest real / coin | D1 gain, real / coin |
|---|---:|---:|---:|---:|---:|---:|---:|
| 4h→1h→15m→5m | 22,990 | 1.0056 | .7870 | .7714 | .7689 / .7772 | .0156 / .0157 |
| 1h→15m→5m→1m | 111,147 | 1.0312 | .7213 | .6976 | .6941 / .7011 | .0237 / .0250 |
| 15m→5m→1m | 338,836 | 1.0929 | .7795 | .7476 | .7377 / .7479 | .0319 / .0328 |
| 5m→1m | 1,708,755 | 1.0778 | .7071 | .6824 | .6824 / .6930 | .0246 / .0242 |

**What repeats.** The ordered child path improves D1 over D0 on every chain
after day clustering and BH. The mirror gives almost the same gain. Real data
wins all 13 real/coin comparisons after BH, but by just .0070–.0111 log-loss
units. Seven of nine drill-downs improve after BH. The 4h D3 gain is
indistinguishable from zero and 1h D3 worsens the forecast (q=.0016).

**What is arithmetic.** A broken side stays broken. Once both sides break,
the final case is already known. The mirror recovers 96–98% of the total
log-loss gain from reachable-only to deepest real. That includes both barrier
arithmetic and structure kept by the mirror, such as minute ranges and timing.
After the first child is one-sided, the chance of ending outside is real/coin
20.49/18.88%, 14.10/14.56%, 10.73/11.06%, and 11.70/12.03% in chain order.
Only 5m survives BH (q=.022). There is no common sign.

| Parent | Codex best gross / net ticks | Claude F1 BH wins, real / coin | Claude F2 best gross / net ticks |
|---|---:|---:|---:|
| 4h | +.914 / −.486 | 2 / 2 | +2.512 / +1.112 |
| 1h | +.182 / −1.218 | 11 / 2 | +.338 / −1.062 |
| 15m | +.144 / −1.256 | 8 / 0 | +.197 / −1.203 |
| 5m | +.105 / −1.295 | 10 / 0 | +.192 / −1.208 |

**What pays.** Four of 26 Codex return cells beat zero after BH, all on 5m.
Zero pay 1.4 ticks. Claude's six of 102 marks above cost are all 4h and none
reach even nominal p<.05. The +2.512 mark has 441 observations and p=.36.
Of Claude's 55 F3 cells, six survive BH in both splits. They are all fades
on 15m or 5m, earning at most .329 or .257 gross ticks respectively in 2017–21.
Claude's pooled first-break stay rate also goes the other way on 4h
(79.77% real versus 80.73% coin, both splits pooled).

**Claude code audit.** Reapplied BH to all 51 saved F1 cells, 102 F2 cells and
55 late F3 cells. Synthetic checks in [audit.py](audit.py) reproduce these issues.

| Where | What the check shows |
|---|---|
| F1, model fit | At an already-outside prefix, unconditional smoothing can still give 25/51 of the mass to case 1 in a two-row fixture. Some measured loss comes from allowing impossible outcomes. |
| F2, returns | At k=0 the return uses the prior close. At k>0 it credits the close that supplied the signal. A synthetic child-close mark loses 1 tick at that close and 2 at the next open. |
| F3, last child | It uses the previous child even when the break minute closes the current child. On 5m→1m this applies to every emitted event. The fixture reports case 1 while case 2 is already known. |
| Candle selection | Claude accepts a synthetic 5m parent missing its scheduled closing print. The shortened 4h candle is skipped as a target but still serves as a reference. The fixture's next 4h candle is case 1 against the shortened block and case 2 against the last full block. |

Comparison limits. The eligibility and entry conventions differ. Codex omits
short 4h blocks from references too, requires observed boundary prints and a
same-contract outcome, and uses next-open marks after child closes. The marks
overlap and no limit fills were simulated. The blind run used one mirrored
draw. Claude used four. Coverage by age is in [coverage.csv](coverage.csv).

**Next session.** Add one binary feature to D1 at the first one-sided
child close. Ask whether the broken prior-parent extreme also broke the latest
same-side confirmed parent-timeframe swing. Get that swing from the previous
parent close's point-in-time swing_state and freeze its level through the
current parent. Pool mirrors and keep the case-only D1 as the baseline.
Use the same across-chain cost gate. This proposal was left unrun.

[Plan](plan.md) · [Runner](run.py) · [All score cells](results.csv)

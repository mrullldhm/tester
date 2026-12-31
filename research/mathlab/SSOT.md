# Math-model research: Single Source of Truth

Read this file first in every session. If anything elsewhere disagrees with it, this file wins, except numbers:
numbers come only from `trials.csv` and `results/`, which are written by code.

## 1. State and next action

| | |
|---|---|
| Updated | 2026-12-30 |
| Strategy found | **No** |
| Trials used | 16 (C01: 6, C02: 3, C03: 5, C04: 1, C05: 1; none passed). Confirm looks used: 0. Validation looks used: 0 of 3 |
| Now | **Strategy tests are stopped by the owner (2026-12-30)** and blocked in code. Phase: understand, then measure, then build. C01-C05 stay closed |
| Data owned | `data/mathlab/` (local): minute quotes and second-month bars, 2010-06..2017, about $14.60 in total |
| Read next | `diagnosis/D01.md`: why 16 models failed |
| Last result | M06-M08, the owner's question about dynamic models. No LEAD anywhere: single, paired, triple and fourfold conditions, extremes, order of events, slow and hidden regimes. Settled for most half-hour questions; deep combinations and 2-4 hours stay undecided for lack of data (`measurements/M07_result.md`, `M08_result.md`). 2010-2017 is spent for this subject |
| **Next action** | **Paused by the owner on 2027-01-01.** To resume, the owner picks: (a) buyer/seller side of trades, about $63 for 09:30-10:30 CT 2010-06..2017, exact quote first, one frozen measurement of direction beyond price; (b) account terms: pass goal, budget for attempts |

## 2. Mission

Find a **math-model** intraday CL strategy (a formula on price, volume and time; not chart patterns) that passes the
Topstep 50K Combine consistently and keeps passing on data it was not built on.

This is a long pursuit across many sessions, not a queue of backtests. The product of a session is a **belief confirmed, damaged or
sharpened**; a tested strategy is only the last step. After every failure answer three questions here before anything new:

1. Why did it fail, mathematically or structurally? ("Sharpe was negative" is not an answer.)
2. Which belief did that disprove?
3. How is the next step structurally different because of it?

"Never accept a weak result" and "never stop at a dead end" mean: write a new cohort with a new mechanism. They never
mean retuning a failed model, moving a gate, or taking a second look at used data. "No strategy found yet" is a valid,
honest state, and it is better than a false one.

## 3. Resume in five minutes

```bash
.venv/bin/python -m research.mathlab.lab status       # what is frozen, run, matched; trial count
.venv/bin/python -m pytest -q tests/test_mathlab.py   # rules still enforced
```

Then do the "next action" in section 1. Before ending a session: update sections 1, 6, 7 and 9.
Bars are local and paid (`docs/DATA.md`); without `data/cl1` only the documents can be continued.

## 4. Files (strict)

| Path | What | Who writes |
|---|---|---|
| `SSOT.md` | this file | Claude; Codex proposes changes in its review |
| `hypotheses/Cnn.md` | cohort spec, frozen before results | Claude, after Codex's review |
| `models/cnn.py` | the cohort's models | Claude |
| `lab.py`, `grid.py`, `stats.py` | runner, gates, statistics | Claude; any change after a freeze blocks that cohort |
| `codex/Cnn/` | Codex's independent code, trade lists, review | Codex only, and Codex writes nowhere else |
| `registry.csv`, `trials.csv` | freezes, looks, voids; one row per trial | **code only**, append only, never edited |
| `results/` | tables and trade lists | code only |
| `diagnosis/` | why things failed: D01 and its code | Claude; Codex's part in `codex/D01/` |
| `measurements/`, `measure.py` | specs and results of measurements; the runner | Claude; Codex's own code in `codex/Mnn/` |
| `measurements.csv` | verdicts of measurements; opens or blocks strategies | code only |
| `inputs/` | public calendars with the scripts that build them (part of the freeze); `buy.py` buys Databento files with a price cap | Claude |
| `inputs/outside.py` | outside states per day, known the evening before -> `data/mathlab/outside.csv` (local) | Claude |
| `extra.py` | second-month bars and minute quotes on the grid; a cohort that uses it sets `EXTRA = True` | Claude |
| `feasibility.py`, `cost_wall.py` | how much edge the Combine needs, and what costs take | Claude |

No result may come from a notebook, a scratch script or a chat message. If it is not in `trials.csv`, it does not exist.

## 5. Rules

### Roles

| | Claude: BUILDER | Codex: BREAKER |
|---|---|---|
| Job | turn mechanisms into frozen specs and code | assume every edge is false and prove it |
| Wins when | a model survives | a model dies, or a bug is found |
| Must | state in advance what kills the idea | rebuild every model from the spec alone, without reading Claude's code |
| May not | judge its own model, or write in `codex/` | agree without a check it ran itself, or soften a gate |

Both may propose ideas. Whoever proposed one never gives its final verdict: the gates in code do.

### Tie-breakers, in order

1. **Code and data beat opinion.** A claim with no script or number behind it loses.
2. **One round each, then a test.** After one claim and one reply, name one runnable test and what each outcome means,
   before running it. Its result is final. Log it in section 7.
3. **Two codes disagree on trades:** nobody's result counts until the bug is found (`lab match` enforces this).
4. **The test cannot decide:** the more pessimistic number, or the option with fewer trials, stands.
5. **Only the owner decides:** spending money, opening validation, holdout or forward data, live or paper trading,
   changing a fill rule. Agents ask; they never vote on these.

### Data budget

| Slice | Use | Looks | Guard |
|---|---|---|---|
| Discovery 2010-06..2017 | kill or keep a cohort | one per frozen cohort | code |
| Confirm 2018..2021 | only discovery passers, matched again on these years | one per cohort; significance level shrinks as 1/(c(c+1)) | code |
| Validation 2022-24 | a finished portfolio | at most 3 for this whole research line, owner yes each time | not reachable from the lab |
| Holdout 2025..2026-11-11 | final candidate | once, owner yes | not reachable from the lab |
| Forward from 2026-11-12 | paper trading | the only clean data | not reachable from the lab |

Older pattern studies in this repo already used 2010-2021, and three of them used 2022-24. So a pass here can still be
luck; only forward data is proof. Published papers also overlap these years.

### Against fake profit

- One frozen version per model by default. Every version is a trial and is counted, including failed ones.
- Both agents code every cohort separately and `lab match` must agree before profit is shown.
- The stressed result decides: $4.04 fee plus one tick worse at entry and at exit = $24.04 per trade. The owner-rule
  result (touch fill, no slippage) is shown next to it.
- `lab run` cuts the data at real signal bars and recomputes, so a model that sees later bars stops the run.
- Verdicts: PASS (all gates), WEAK (net positive, a gate failed; never retuned, may only be re-tested on fresh data), DEAD.
- A bug after results: `lab void`, fix, freeze again. The old trials stay in the count.

### Path to a strategy

1. **Belief.** Write what must be true about CL for an idea to work (section 5b).
2. **Measurement.** Measure that quantity on all minutes, not on a few hundred trades. Fix before looking: the quantity, sample, precision
   and what each outcome means. Outcomes: MATERIAL, IMMATERIAL (precise and too small) or INCONCLUSIVE (not precise enough).
3. **Arithmetic.** Compare the measured skill with the wall (`diagnosis/D01.md`). If it cannot clear it, no strategy is written.
4. **Strategy.** Only then a cohort: frozen, coded twice, matched, discovery, confirm.
5. Portfolio, then the owner opens validation, holdout, paper trading.

`lab freeze` refuses any new cohort whose spec does not name a measurement with verdict MATERIAL in `measurements.csv`. No
measurement has reached it, so no strategy can run now. The same mechanism may not be measured again on the same sample with a changed definition.

## 5a. Measurements

| Id | Question | Quantity and precision | What each outcome changes |
|---|---|---|---|
| M01 done | Does direction behave differently after a wide than after a narrow half hour? | `measurements/M01_M02.md` | **IMMATERIAL**: +0.7 and +0.1 ticks, upper ends 1.5 and 0.7 |
| M02 done | Does any of six known states change it? | same | **IMMATERIAL**: strongest 20% +0.5 ticks, upper end 1.4 |
| M03 done | At which horizon could CL's own past carry enough skill in US hours? | `measurements/M03.md` | 65 of 70 cells **CLOSED**, 4 UNRESOLVED (shelved), 1 LEAD **withdrawn** as an artefact (D02) |
| M05 done | The same outside US hours, plus drift by clock hour? | `measurements/M05.md` | **INCONCLUSIVE**: 64 of 87 night cells CLOSED, 23 UNRESOLVED, 0 PROVEN. By the rule set in advance the subject is closed |
| M06 done | Does what paid in the last 5, 20 or 60 days pay tomorrow, so that a model could adapt to regimes? | `measurements/M06.md` | **CLOSED**: links -0.04 to 0.00, upper end 0.07; regimes that matter would give 0.28 or more |
| M07 done | Combined conditions, 2-4 hour moves, nights, outside regimes, all in one look | `measurements/M07.md` | **CLOSED**: 1,446 numbers, largest skill 0.05, none away from zero |
| M08 done | Three and four conditions, extremes, order of events, hidden regimes, plain buy or sell under conditions | `measurements/M08.md` | **INCONCLUSIVE**, no LEAD: 140,376 numbers, the best is what luck gives in so wide a search |
| M04 closed | Does the surprise in the oil report predict the move after a feasible entry? | `measurements/M04_audit.md` | **not measured**: forecasts failed the audit; may reopen only with time-stamped forecasts made after the API report |

Specs in `measurements/`, runner `measure.py`. Codex codes every measurement separately and results stay hidden until both agree.
Every ruler must first be run on data whose link is broken by shifts of whole days: it has to find nothing there.

## 5b. Beliefs

| Belief | Status | Evidence | Consequence |
|---|---|---|---|
| The account decides the needed skill before any rule does | supported | needs 0.15-0.22 at 1 CL and full cost, two methods | check the wall first |
| CL direction is close to unpredictable on average at 30 minutes | supported | r = 0.012, 20,504 pairs | stop unconditional momentum and fade rules |
| Direction depends on the volatility state, or on volume, spread, day trend, clock or oil report | **disproved as measured**, half-hour horizon | M01, M02: skill at most about 0.05 | no more filters on half-hour momentum or reversal |
| Some other horizon of CL's own past carries enough skill in US hours | **disproved** for the next 5-120 minutes, straight-line; 4 daily cells unresolved | M03: abs(r) at most 0.047 | no more window lengths |
| Edges sit in US hours | not supported either way | M05: nights are no better, no hour drifts | hours are not the cure |
| A better rule on CL's own past moves can be found by trying more | **given up** | D01, M01, M02, M03, M05 | no more own-price direction work on 2010-2017 |
| Nights reverse and US hours continue the move since 17:00 | idea only, seen after the look | M05: 12 cells, none away from zero | only the owner may revive it, on unused data |
| Our ruler is sound | repaired in M05: 6.7% false alarms on shifted data | leave-one-year-out made a false lead (D02) | run every ruler on shifted data first |
| The edge exists but moves from regime to regime, or needs several conditions at once | damaged for half-hour moves; undecided for 2-4 hours | M01, M02, M06, M07, M08 | no more depth on these years: each condition halves the rows, slow states give only a handful of episodes |
| Information from outside the price carries skill | damaged as a **switch** (M07: volatility indexes, dollar, month gap, stocks, news days); open as a direct signal | M04 stopped at the data audit | trade side is the next candidate |
| The oil surprise is result minus public forecast | damaged | the poll is older than Tuesday's API report | needs a forecast made after it |
| Range is predictable | supported | r = 0.5 | useful only for cost, risk, or as a state |
| Predicting range alone can pay | disproved for one outright future | optional stopping | no "trade the volatility" models without options |
| Published intraday effects survive costs | damaged | H06, H07, H08, H09; the paper's own R2 is 0.15% for commodities against 2.45% for stock indexes | read costs and commodity numbers in the paper first |
| Chasing a finished move is free | damaged | H04 -3.3, H03 -1.9 ticks in 5 minutes | separate the move before from the response after |
| Our proxies measure what their names say | unproven | never checked | validate a proxy before using it |
| Failures share a bad regime | not supported | results almost unrelated, no state stands out | regime filters are not the cure |

## 6. What we know

### The Combine as math (`feasibility.py`, model accounts, no market data)

Pass rate by yearly Sharpe after costs and by daily P&L standard deviation:

| Sharpe | $150/day | $300/day | $500/day | $800/day |
|---|---|---|---|---|
| 0 (no edge) | 25% | 25% | 26% | 25% |
| 1.0 | 62% | 44% | 37% | 33% |
| 1.5 | 77% | 54% | 43% | 37% |
| 2.0 | 87% | 64% | 49% | 41% |
| 3.0 | 97% | 79% | 62% | 49% |

- **An account with no edge and no costs passes about 25% of the time**, at $220-$540 per pass from $300/day up. With our costs it
  is about 14% (D01). So a low cost
  per pass proves nothing, and the old gate "at most $500 per pass" can be met by luck.
- Trading smaller raises the pass rate but takes longer (median about 130 trading days at $150/day, 38 at $300).
- To pass half the time you need a net Sharpe near 1.3 at $300/day or near 0.7 at $150/day.
- Several small independent edges beat one big one: Sharpe grows with the square root of their number.

### The two walls (`cost_wall.py`, discovery bars, size of moves only)

Gross yearly Sharpe (before costs) one model needs to pass half of all Combines with 1 CL:

| Hold | Usual swing | One trade a day | 50 trades a year |
|---|---|---|---|
| 13:00-13:30 | $352 | 2.6 | 1.2 |
| 10:00-10:30 | $304 | 2.5 | 1.3 |
| 12:00-13:30 | $490 | 2.8 | 1.3 |
| 09:35-11:35 | $583 | 3.0 | 1.5 |
| 08:30-13:30 | $945 | 4.1 | 2.0 |

- Short holds lose to cost; long holds swing too much for a $2,000 loss limit, and 1 CL is the smallest allowed size.
- **Trading daily needs Sharpe 2.5 or more whatever the hold. Trading about once a week halves that.**
- In ticks: 1.3 at 50 trades a year and 90 minutes is about 9 gross ticks per trade. Best seen so far: H01 with 4.7.
- Rough: smooth normal days, no stop, 2010-2017 price levels.

### Cohort results

Discovery 2010-06..2017, in-sample, 1 CL, one version each. Numbers from `results/C01/discovery.csv`.

| Model | Trades | Owner-rule net per trade | Stressed net per trade | Years positive | p | Verdict |
|---|---|---|---|---|---|---|
| H01 big move on big volume, 10:00 | 194 | +$43 | +$23 | 3/7 | 0.19 | WEAK: loses $2,064 without its 5 best days |
| H03 follow large overnight move | 340 | -$20 | -$40 | 1/7 | 0.95 | DEAD |
| H04 CUSUM drift change | 409 | -$2 | -$21 | 2/7 | 0.87 | DEAD |
| H06 momentum into settlement | 1,744 | +$13 | -$7 | 2/7 | 0.83 | DEAD |
| H07 first half hour predicts last | 1,706 | -$1 | -$21 | 1/7 | 1.00 | DEAD; the USO paper does not carry over to CL after cost |
| H08 noise area | 1,571 | +$20 | -$1 | 2/7 | 0.51 | DEAD |

- Both agents' code gave the same 5,964 trades, and Codex recomputed the profit figures: same.
- H06 and H08 make 1.7 and 2.4 ticks per trade before costs; costs under stress are 2.4 ticks. Whether that gross gain is
  repeatable is **not** shown.
- H01 passes 46% of finished 1-CL Combine attempts while failing every quality gate. Overlapping attempts; not evidence.
- Lesson for new models: aim well above 2.4 gross ticks per trade.

C02, same period and rules (`results/C02/discovery.csv`). Both codes gave the same 940 trades; Codex recomputed profit: same.

| Model | Trades | Owner-rule net per trade | Stressed net per trade | Years positive | p | Verdict |
|---|---|---|---|---|---|---|
| H09 follow extreme EIA move | 183 | +$42 | +$22 | 5/7 | 0.32 | WEAK: loses $3,369 without its 5 best days |
| H10 momentum into settlement after a volatile day | 376 | +$33 | +$14 | 4/7 | 0.31 | WEAK: loses $5,075 without its 5 best days |
| H11 fade the pre-settlement push | 381 | -$38 | -$58 | 0/7 | 1.00 | DEAD |

- Following a move was gross positive in H01, H06, H08, H09, H10 but negative in H03, H04, H07. A pattern at best, picked
  after the fact.

C03, same period and rules (`results/C03/discovery.csv`). Both codes gave the same 2,006 trades; Codex recomputed profit: same.

| Model | Trades | Owner-rule net per trade | Stressed net per trade | Years positive | p | Verdict |
|---|---|---|---|---|---|---|
| H12 short into settlement on index-roll days | 451 | -$10 | -$30 | 3/7 | 0.93 | DEAD |
| H13 follow an unscheduled 5-minute jump | 296 | +$36 | +$16 | 3/7 | 0.29 | WEAK: loses $4,366 without its 5 best days |
| H14 noon flow disagreement | 378 | -$9 | -$29 | 0/7 | 0.96 | DEAD |
| H15 unwind before the EIA report | 384 | -$3 | -$23 | 1/7 | 0.90 | DEAD |
| H16 opening impact asymmetry | 396 | -$14 | -$36 | 2/7 | 0.93 | DEAD |

- All 4 WEAK models follow a big move, and all 4 lose money without their 5 best days. (An earlier "97% by luck" argument is
  withdrawn, see D01.)

C04, walk-forward: 2013-2017 scored, each year predicted from earlier years (`results/C04/discovery.csv`). Both codes gave the
same 757 trades; Codex recomputed profit: same.

| Model | Trades | Owner-rule net per trade | Stressed net per trade | Years positive | p | Verdict |
|---|---|---|---|---|---|---|
| H17 ridge forecast, 9 features, hourly | 757 | +$14 | -$6 | 3/5 | 0.66 | DEAD |

- Under owner fills it is positive in all 5 years, +$10,542 in total. That is 1.8 gross ticks per trade. With half the stress it
  keeps about $4 a trade, some $600 a year: far from passing a Combine. Even the owner-rule
  gain is only about 1.0 standard errors above zero, so luck can explain it.
- Asked to beat twice the cost, the model found only 42 trades in five years.

**Not shown by these 15 trials:** that minute bars hold no edge at all. The models share one history, and H17 would have missed a
true Sharpe of 0.5 more often than not. What is shown: the tried ideas cannot pay for themselves at 1 CL.

### New data (Databento quotes 2026-12-30, front month CL.v.0 unless noted; nothing bought)

| Data | 2010-06..2017 | 2018..2021 | What it adds |
|---|---|---|---|
| Best bid/ask each minute, `bbo-1m` | $3.59 | $1.91 | the real spread, so real costs instead of a guess; bid/ask size imbalance |
| Second-month 1-minute bars, `CL.v.1` | $7.42 | $4.50 | the spread between months: is a move supply news or noise? |
| Settlement and open interest, `statistics` | $0.04 | $0.03 | daily positioning, coarse |
| Best bid/ask each second, `bbo-1s` | $120.05 | $80.76 | finer imbalance (Codex's first choice, for a 36-minute window; window not quoted) |
| Trades with buyer/seller side | $391.66; only 09:30-10:30 CT each day: about $63, +/- $12 (estimated from 61 sample days) | $224.17 | real aggressive flow |
| Full order book by order, `mbo` | $45.49 (from 2017-05 only) | $357.58 | queues |

Bought: the first two rows, discovery years only. The first two streams broke; the part received was kept and only the rest was
ordered. Rule: buy 2018-2021 only for a discovery passer. First measure the real spread by clock time.
Then C05 with at most 3 models on imbalance and on the month spread. Old models stay closed whatever the real cost turns out to be.

First look (no profit computed): the gap between the front and the next month moves about 1 tick in a typical half hour and 3 on
a big one, while the front month moves 17 and 35. So a trade that waits for the gap to close cannot pay 2.4 ticks of cost. The
second file holds the neighbour month on 90.5% of days at 10:29.

C05 drafts refused on counts:

| Draft | Signals | Reason |
|---|---|---|
| Next month leads the front (Codex) | 80 | below 120 trades |
| Front move confirmed by the gap, followed (Claude) | 354 | same side as dead H08 on 83% of days, limit 70% |
| Front move not confirmed by the gap, faded (Claude) | 124 | needs 12 gross ticks to be detectable |

The fourth draft, size imbalance, became H18.

C05, displayed size, same period and rules (`results/C05/discovery.csv`). Both codes gave the same 385 trades; Codex recomputed
profit: same.

| Model | Trades | Owner-rule net per trade | Stressed net per trade | Years positive | p | Verdict |
|---|---|---|---|---|---|---|
| H18 follow the side with more resting size, 10:00-10:30 | 385 | +$9 | -$11 | 4/7 | 0.70 | DEAD |

**The real spread** (`results/spread_by_year.csv`), average ticks, 09:30-13:30 CT:

| 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 |
|---|---|---|---|---|---|---|---|
| 1.46 | 2.62 | 2.59 | 1.57 | 2.01 | 1.32 | 1.06 | 1.03 |

A market round trip costs one spread. So the 2-tick stress was fair on average, lenient in 2011-2012 and strict by about one tick
in 2016-2017. It stays: changing it now would be a softer gate after 16 failures. A change needs the owner's yes, execution data
only, and a new cohort.

### Dead ends inherited from the rest of the repo (do not repeat)

| Idea | Outcome | Where |
|---|---|---|
| Swing points, multi-timeframe confluence | a coin flip after geometry; best +2 ticks, gone with limit entry | `docs/studies/swing_confluence/` |
| Candle high/low nesting, four candle cases | shape is predictable, direction is not | `studies/hl_nesting`, `studies/four_cases` |
| Fixed levels, first touch | coin flip | `studies/level_regime` |
| purple_levels | failed validation 2022-24; RTH version is in forward test | `studies/purple_levels_improve` |
| CBR, opening-range style brackets | failed validation (PF 1.02) | `studies/cbr_optimize` |
| RLM, 13,882 trials | best p = 0.086 after correction; validation on hold by the owner | `studies/rlm` |
| ICT, supertrend, momentum, gap | no edge before fees or below one fee | `docs/strategies/` |

Lessons: touch fills give about half a tick for free at any extreme, so passive entries need strict fills. Edges, where
seen, sat in US hours. All of them shrank after 2017.

## 7. Decision log

| Date | Question | Claude | Codex | Settled by | Outcome |
|---|---|---|---|---|---|
| 2026-12-30 | Must a single model pass 50% of Combines within 60 days? | no, judge edge first | yes | simulation: $100 mean, $400 sd, 30 trades a year passes 3% with the deadline, 84% without | Combine gate moved to the portfolio stage; Codex accepted |
| 2026-12-30 | When must the two codes match? | after results | before promotion | Codex's first review showed three spec readings that differed | match comes **before** any profit is shown |
| 2026-12-30 | Keep H02 and H05 in C01? | - | - | Codex's counts: 51 and 61 trades, gate is 120 | withdrawn before the freeze, no profit seen |
| 2026-12-30 | Holm in confirm over passers or the whole cohort? | passers | all eight | statistics, not a test: passers were chosen on other data, so adjusting over those tested is valid | passers |
| 2026-12-30 | Is choosing C02 because of C01's results free? | aim at larger moves | it is selection, charge for it | rule | discovery counts as exploration only; proof must come from confirm, where C02's level is 0.05/6 = 0.0083 |
| 2026-12-30 | Keep Codex's overnight breakout in C02? | no, H08 renamed | yes (own draft) | count, limit set before at 70%: 91% same side as H08 | refused; Codex agreed |
| 2026-12-30 | Flip H11, since fading lost? | no | no | arithmetic: at most +$10 per trade, sign chosen after seeing it | not run |
| 2026-12-30 | Bundle the weak continuation models and spend a confirm look? | maybe, once | no | power: needs true Sharpe 1.74 for 80% power at C03's level; parts have -0.3 to 0.3 | rule stays; bundle is an idea for forward data only |
| 2026-12-30 | Next step: passive entries on H10? | no | yes | arithmetic: with zero cost H10's Sharpe is about 0.46; 1.3 is needed | not worth it; see "The two walls" |
| 2026-12-30 | Payroll/CPI follow-through and Friday short covering in C03? | drop own draft | drop own draft | move sizes: 13.6 ticks needed; Friday move too small | both refused |
| 2026-12-30 | Does the H12 spec use a later bar? | code did not | spec text did | the lists differed by exactly that one trade | text fixed before the freeze |
| 2026-12-30 | More single-rule cohorts? | no, one ridge model | no, one ridge with fixes | record: 0 of 14 | C04, see section 6 |
| 2026-12-30 | Where does a C04 passer go next? | confirm 2018-21 | straight to forward data | existing rule stands until the owner changes it | confirm, then owner |
| 2026-12-30 | Buy order-book data now? | after C04 | after C04 | - | not yet; owner decides |
| 2026-12-30 | C04 hurdle: twice the cost or once? | once | acceptable, disclose it | counts only: 42 trades against 757; gate is 120 | once the cost, changed before the freeze |
| 2026-12-30 | Does the stop rule apply, although owner-rule profit is positive every year? | yes | yes | arithmetic: 1.8 gross ticks, about $600 a year at half stress | 1-minute price/volume research ended |
| 2026-12-30 | Which data first? | minute quotes and second month | one-second quotes | price: $11 against $120 for the same years, and minute quotes already show spread and imbalance | cheap set first; owner decides |
| 2026-12-30 | Do real quotes replace the cost stress? | no | no, add a check at most | rule: no softer gate after 15 failures | the $24.04 stress stays; the real spread is reported next to it |
| 2026-12-30 | Next-month lead model? | gap moves too little | ranked first | size and count: 1-3 ticks per half hour, 80 signals | refused |
| 2026-12-30 | Quote order stuck for over 2 hours | wait | - | owner chose to stream it again for about $3.38 more | done in quarterly pieces, at most $3.65. The paid order `GLBX-20261230-4UGULBJQU7` is the same data: ignore it |
| 2026-12-30 | Softer cost stress, since the spread fell to 1 tick by 2016? | no | no | rule | stays, see "The real spread" |
| 2026-12-30 | Go on after 16 trials? | pause testing on owned data | pause | record: 0 of 16; no untested mechanism fits the owned data | paused; owner decides |
| 2026-12-30 | Owner: stop the test-and-discard loop, diagnose | right | right | - | tests stopped and blocked; D01 written; six claims withdrawn or amended, see D01 section 6 |
| 2026-12-30 | M02's definition of the usual next move | keep zero moves | leave them out | text of the spec, before any number was shown | Codex's reading |
| 2026-12-30 | May a look-back result open strategies? | first draft said yes | no | Codex's review | no: RETROSPECTIVE does not open anything |
| 2026-12-30 | M03 map or oil report surprise next? | map | surprise | arithmetic on precision, see `measurements/M01_M02_result.md` | map first on Codex's terms, free check of forecast sources alongside |
| 2026-12-30 | Is M03's only LEAD real? | suspected the ruler | not foreseen by either | D02, limit set before: 0.7%, found 3.7% | withdrawn |
| 2026-12-30 | Is looking outside US hours a new question or one more corner? | new question | real gap, but only one try | - | M05 once, end rule fixed in advance |
| 2026-12-30 | M05 close enough to go on with other hours or cuts? | no | no | end rule fixed before the look | own-price direction closed |
| 2026-12-30 | "CL's past offers a skill of at most 0.05" | said it of everything | true of M01 and M02 only; r is not skill | definitions | corrected |
| 2026-12-30 | Use the free forecasts for one look that can only kill? | yes | no: errors can hide a real effect | rule: the more pessimistic side stands | M04 closed without a look |
| 2026-12-30 | Which years for M06? | 2010-2017 first | unused years only | owner | 2010-2017; 2018-2021 stays sealed |
| 2026-12-30 | "One-size-fits-all did not cause the failure" | said it | overclaim | Codex's review | weakened, not disproved |
| 2026-12-30 | Cover the gaps one by one, or not at all? | one joint look | reopens a closed subject | owner's order | M07, one error budget |
| 2026-12-30 | First M07 design (ridge with all combinations) | built it | - | ruler test: planted 0.25 read as 0.05 | thrown away before the look |
| 2026-12-30 | "No pair at 0.06, so richer models are pointless" | said it | does not follow | logic: effects can cancel inside a median split | withdrawn; not run for budget reasons |
| 2026-12-30 | Three or more conditions, extremes, order, hidden regimes? | advised against | budget spent | owner's order | M08, one joint look, no LEAD |
| 2026-12-30 | "Such a rule could never pass a Combine in time" | said it | not measured | Codex's review | withdrawn |

## 8. Idea queue (not yet tested)

Ideas are not next tests. Each one must first become a belief (5b) and a measurement (5a). Ideas that use only CL's own past price are
closed since M05.

| Idea | Mechanism | Needs |
|---|---|---|
| OPEC meetings, FOMC | large scheduled news | too few events for the 120-trade gate (FOMC 8 a year); payroll and CPI were refused, see section 7 |
| Continuation bundle (H01, H06, H08, H09, H10, equal weight) | moves continue in US hours | forward data only; its parts were picked on discovery |
| H02 low-volume reversal, H05 VWAP dislocation | withdrawn from C01: too few trades | a version that trades at least 120 times in discovery, justified without looking at profit |
| Aggressive flow at noon | concentrated flow persists | trades with side (paid); the minute-bar version falls under the stop rule |
| Volatility forecast (HAR) as a sizing rule for any confirmed model | constant risk per day raises Sharpe | a confirmed model |
| Lead-lag with products (RB, HO) or Brent | common shocks reach CL late | paid data, and owner approval: this repo is CL only |
| Hidden Markov or change-point regime as a filter | edges exist only in some regimes | after M06: only with a confirmed base effect and a state signal known in real time |

Refused (agreed by both): free-form deep nets, reinforcement learning, genetic search, indicator grids, and old
pattern ideas renamed as math.

## 9. Sources

| Source | Claim used | Read |
|---|---|---|
| [Baltussen, Da, Lammers, Martens 2021, JFE](https://www3.nd.edu/~zda/intramom.pdf) | return until the last half hour predicts the last half hour, 60+ futures 1974-2020, CL included (13:00-13:30 CT); linked to gamma hedging. **The authors do not count transaction costs** | full text, searched for costs and CL |
| [Wen, Gong, Ma, Xu 2021, Economic Modelling](https://econpapers.repec.org/RePEc:eee:ecmode:v:95:y:2021:i:c:p:374-384) | first half hour predicts the last one in USO 2006-2018; inventory news adds nothing | search summary |
| [Wen, Indriawan, Lien, Xu 2023, Energy Journal](https://digital.library.adelaide.edu.au/dspace/bitstream/2440/141224/2/hdl_141224.pdf) | on EIA days the release half hour predicts the last one (contradicts the paper above) | search summary |
| [Wen, Wang, Zhang 2021, Economic Modelling](https://ideas.repec.org/a/eee/ecmode/v96y2021icp209-219.html) | Chinese crude futures reverse intraday, mostly when volume and volatility are high | search summary |
| Zarattini, Aziz, Barbon 2024, "Beat the Market" (SPY) | noise-area breakout, 14 days, multiplier 1 | second-hand (indicator descriptions) |
| Holmberg et al., opening-range breakout on US crude 1983-2011 | profitable, mostly in the last decade of the sample | second-hand |
| [Bailey, Lopez de Prado 2014, Deflated Sharpe Ratio](https://papers.ssrn.com/abstract=2460551) | the best of many trials looks good by luck | search summary; the lab uses Holm and alpha spending instead |
| [Mou 2011, Goldman roll](https://papers.ssrn.com/abstract=1716841) | index funds move prices on roll days, mostly the spread between months | search summary |
| [New York Fed staff report 598](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr598.pdf) | oil volatility and volume stay high up to 40 minutes after FOMC | full text, searched |
| [EIA weekly report archive](https://www.eia.gov/petroleum/supply/weekly/archive/) | release dates since 2011-08 | page parsed by `inputs/build_eia.py`; times checked against volume spikes |

Oil report literature (search summaries, 2026-12-30): the reaction comes within minutes, lasts about 25, and partly reverses over the next
hours ([Journal of Energy Markets](https://www.risk.net/journal-of-energy-markets/5728636/an-analysis-of-intraday-market-response-to-crude-oil-inventory-shocks),
[IAEE paper](https://www.iaee.org/en/publications/download-view.aspx?id=3334)). H09 followed the move; its idea is at odds with this.

Depth still missing: full text of the three Wen papers (the library link returned only a web shell), and anything on TAS and settlement flow.

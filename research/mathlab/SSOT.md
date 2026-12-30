# Math-model research: Single Source of Truth

Read this file first in every session. If anything elsewhere disagrees with it, this file wins, except numbers:
numbers come only from `trials.csv` and `results/`, which are written by code.

## 1. State and next action

| | |
|---|---|
| Updated | 2026-12-30 |
| Strategy found | **No** |
| Trials used | 6 (C01, all rejected). Confirm looks used: 0. Validation looks used: 0 of 3 |
| Now | C01 closed: 5 DEAD, 1 WEAK. Do not retune any of them |
| **Next action** | Write `hypotheses/C02.md` from Codex's four drafts in `codex/C02/models.md`. Claude attacks them first (roles swap: Codex wrote them). The EIA model needs a real release calendar before it can be frozen |

Steps for every cohort: spec, other agent's review, both codes written separately, `freeze`, `match`, `run discovery`,
other agent recomputes profit and writes a post-mortem, update this file, owner commits.

## 2. Mission

Find a **math-model** intraday CL strategy (a formula on price, volume and time; not chart patterns) that passes the
Topstep 50K Combine consistently and keeps passing on data it was not built on.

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
| `feasibility.py` | how much edge the Combine needs | Claude |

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

1. Cohort frozen, discovery, Codex match, confirm. Judged on **edge** at 1 CL.
2. Portfolio of confirmed models, sizing frozen. Judged on the **Combine**: pass rate at least 50% and clearly above a
   zero-edge account with the same daily volatility; cost per pass at most $500.
3. Owner opens validation, then holdout, then paper trading.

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

- **An account with no edge passes about 25% of the time**, at $220-$540 per pass from $300/day up. So a low cost
  per pass proves nothing, and the old gate "at most $500 per pass" can be met by luck.
- Trading smaller raises the pass rate but takes longer (median about 130 trading days at $150/day, 38 at $300).
- To pass half the time you need a net Sharpe near 1.3 at $300/day or near 0.7 at $150/day.
- Several small independent edges beat one big one: Sharpe grows with the square root of their number.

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

## 8. Idea queue (not yet tested)

Pick the next cohort from here. Add ideas any time; adding costs nothing, testing costs a trial.

| Idea | Mechanism | Needs |
|---|---|---|
| **C02 drafts (4 models)** | see `codex/C02/models.md` | review, release calendar for the EIA one |
| H02 low-volume reversal, H05 VWAP dislocation | withdrawn from C01: too few trades | a version that trades at least 120 times in discovery, justified without looking at profit |
| EIA diffusion: follow the first 5 minutes after the report when they are extreme | large news is absorbed slowly | release calendar with real timestamps (Thursday in holiday weeks) |
| Aggressive-flow proxy: volume-weighted sum of signed 1-minute returns, noon | concentrated flow persists | nothing |
| Settlement pressure fade: 13:15-13:30 move, faded for 30 minutes | temporary execution pressure | placebo windows next to it |
| Volatility forecast (HAR) as a sizing rule for any confirmed model | constant risk per day raises Sharpe | a confirmed model |
| Gamma proxy: momentum into settlement only after high-volatility days | dealers hedge short gamma | nothing; options data would be better (paid) |
| Lead-lag with products (RB, HO) or Brent | common shocks reach CL late | paid data, and owner approval: this repo is CL only |
| Calendar-spread and roll-window pressure | index funds roll on known days | second contract month (paid) |
| Hidden Markov or change-point regime as a filter | edges exist only in some regimes | a confirmed model; high overfitting risk |

Refused (agreed by both): free-form deep nets, reinforcement learning, genetic search, indicator grids, and old
pattern ideas renamed as math.

## 9. Sources

| Source | Claim used | Read |
|---|---|---|
| [Baltussen, Da, Lammers, Martens 2021, JFE](https://www3.nd.edu/~zda/intramom.pdf) | return until the last half hour predicts the last half hour, 60+ futures 1974-2020; linked to gamma hedging | abstract and search summary |
| [Wen, Gong, Ma, Xu 2021, Economic Modelling](https://econpapers.repec.org/RePEc:eee:ecmode:v:95:y:2021:i:c:p:374-384) | first half hour predicts the last one in USO 2006-2018; inventory news adds nothing | search summary |
| [Wen, Indriawan, Lien, Xu 2023, Energy Journal](https://digital.library.adelaide.edu.au/dspace/bitstream/2440/141224/2/hdl_141224.pdf) | on EIA days the release half hour predicts the last one (contradicts the paper above) | search summary |
| [Wen, Wang, Zhang 2021, Economic Modelling](https://ideas.repec.org/a/eee/ecmode/v96y2021icp209-219.html) | Chinese crude futures reverse intraday, mostly when volume and volatility are high | search summary |
| Zarattini, Aziz, Barbon 2024, "Beat the Market" (SPY) | noise-area breakout, 14 days, multiplier 1 | second-hand (indicator descriptions) |
| Holmberg et al., opening-range breakout on US crude 1983-2011 | profitable, mostly in the last decade of the sample | second-hand |
| [Bailey, Lopez de Prado 2014, Deflated Sharpe Ratio](https://papers.ssrn.com/abstract=2460551) | the best of many trials looks good by luck | search summary; the lab uses Holm and alpha spending instead |

Depth still missing: full text of the oil papers (costs, sample, exact windows), and anything on TAS and settlement flow.

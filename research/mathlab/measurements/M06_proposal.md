# M06 (proposal, not frozen, not run): do CL's half-hour effects come in regimes?

Owner's question, 2026-12-30: were we looking for one model that fits every market, and is that why it failed? Could a model recognise the regime and
change itself? Codex answered blind (`../codex/M06/regime_answer.md`); both agree on the points below.

## What we had and had not done

| Adapted to the market | Never done |
|---|---|
| move sizes, thresholds and stops scaled to recent volatility | switching direction or rule by a regime that lasts days or weeks |
| H10 traded only after volatile days; H17 was refitted every year | a hidden regime estimated from the data |
| M01, M02: six states known at the moment, half-hour moves | combinations of states, or a separate rule per regime |

So the direction of each rule was one-size-fits-all. Whether that hid something is **not known**: M02 speaks against quick states visible at the moment,
nothing speaks about slow regimes.

## What it would take

Following the last move has skill s in one regime and -s in the other, each half of the time. A trader who recognises the regime with accuracy q earns
s x (2q - 1). The account needs about 0.16.

| Skill inside each regime | Accuracy needed |
|---|---|
| 0.16 | 100% |
| 0.20 | 90% |
| 0.25 | 82% |
| 0.30 | 77% |

Volatility can be forecast (r about 0.5), but that helps only if direction behaves differently in high and low volatility. M01 found no such difference at half an hour.

## One test for every slow regime, without naming any

If regimes last days or weeks, what paid in the last 20 days tends to pay tomorrow. If recent payoff says nothing about the next, no model that adapts at
that pace can work for this effect, whatever its regimes are called.
On artificial markets (`../diagnosis/regime_sim.py`; strength is a correlation, skill of a yes/no bet is about 0.8 of it), regimes of 20 days or more:

| Strength inside regimes | Skill if the regime were always known | Skill of a rule that adapts, best window | Link between recent and next payoff |
|---|---|---|---|
| none | 0.00 | 0.00 | 0.00, error about 0.023 |
| 0.20 | 0.16 | 0.09-0.14 | 0.28-0.37 |
| 0.30 | 0.24 | 0.17-0.22 | 0.43-0.56 |

So an adapting rule reaches the account's 0.16 only when the effect inside regimes is very strong, about 0.30, and then the test can hardly miss it.
In all these markets a fixed rule shows an average near zero, as ours did. **Our averages could not have told the two cases apart.**

It misses: regimes shorter than about a week, regimes in effects other than the one tested, and information outside the price.

## Open: which years?

- Codex: only years never used here; 2010-2017 is closed.
- Claude: 2010-2017 first. If nothing is there, the idea ends and no fresh year is spent. If something is, 2018-2021 must confirm it.
- The owner decides, because this reopens a subject that was closed by rule. One look, one base effect, windows and limit fixed before it.

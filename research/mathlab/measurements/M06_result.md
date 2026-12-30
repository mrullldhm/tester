# M06: result (2026-12-30). No sign of slow regimes in the half-hour effect

**CLOSED.** One look on 2010-2017, approved by the owner. Codex and Claude coded it separately: same counts and values, intervals within 0.001. In-sample.
Table: `../results/M06.csv`. Codex's reading: `../codex/M06/interpretation.md`. 2018-2021 was not opened.

| Look-back | Link: recent payoff -> next day | Skill, every day | Skill, strongest 20% of days |
|---|---|---|---|
| 5 days | -0.005 (-0.078 to 0.068) | -0.004 (up to 0.015) | 0.025 (up to 0.066) |
| 20 days | -0.040 (-0.085 to 0.005) | -0.013 (up to 0.003) | -0.005 (up to 0.030) |
| 60 days | -0.025 (-0.079 to 0.029) | -0.004 (up to 0.013) | -0.011 (up to 0.027) |

- Regimes strong enough to matter (0.20 or more inside, 20 days or longer) would give a link of 0.28 or more in artificial markets. The highest value still possible here is 0.07.
- Always following the last move has a skill of 0.009. Adapting adds nothing to it.
- The ruler was tested first: closed on all 100 shuffled histories; the link was seen in all 120 histories with planted regimes.

## The owner's question

Was the foundation one-size-fits-all, and is that why it failed?

- One-size-fits-all: yes, the direction of every rule was fixed.
- The reason for the failure: **no support for it** in this effect. Conditions visible at the moment (M01, M02) and slow regimes (M06) were both measured, and
  neither gives an adapting model something to switch on. That weakens the explanation; it does not prove why each of the 16 models failed.

## The three questions

1. **Why nothing?** What followed the last half hour in recent weeks tells nothing about the next day.
2. **Which belief is damaged?** "The edge is there, it only moves from regime to regime", for half-hour moves in US hours.
3. **What is structurally different next?** A dynamic model needs two things: an effect that switches, and a signal that says when. Neither was found in CL's own price. So
   the next step is a different observable, not a cleverer switch.

## Still open, and why it is not next

Combinations of states, other horizons, nights, and regimes marked by outside information were not covered. Trying them one by one on these years would be a search.
A hidden Markov or similar model on the same payoffs adds settings, not information; reconsider it only with a confirmed base effect and a state signal known in real time.
Volatility can be forecast and may help with risk; how much was not measured, and it gives no direction.

## Next step

Codex: buy the buyer/seller side of trades (about $63) for one frozen measurement: does it add direction beyond price? Claude agrees that it is the only new
observable left that is CL only and time-stamped by the exchange, and expects low odds, since such effects often fade within minutes. Money: owner decides.

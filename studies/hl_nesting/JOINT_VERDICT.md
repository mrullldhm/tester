# Joint verdict, Claude + Codex (2026-12-29, dev 2010-06..2021 only, in-sample)

**A consistent high/low pattern exists on all four pairs, but it has no direction and no tested rule pays.**
Validation and holdout were not loaded. No ledger row (study, no strategy run).

## The pattern: candles extend less than a coin flip
"Coin" = the same 1m bars with random up/down mirroring (volatility and clock kept). Share of parents, %:

| | 4h/1h | 1h/15m | 15m/5m | 5m/1m |
|---|---:|---:|---:|---:|
| Before the last child: high AND low already made, real / coin | 40 / 34 | 53 / 44 | 44 / 37 | 64 / 60 |
| After child 1: high OR low (or both) already made, real / coin | 67 / 65 | 76 / 72 | 85 / 83 | 75 / 72 |
| Child inside the previous child, real / coin | 21 / 15 | 22 / 17 | 26 / 21 | 35 / 30 |

Codex found the same with its own four rules: 16 of 16 firing-rate cells passed discovery and confirmation.
Most of the "wow" (67-85% after child 1) is geometry: the coin gives almost the same. It also does not say *which* side.

## What failed
| Test | Result |
|---|---|
| One pair, 2,158 cells (Claude) | no rule passes on more than 2 of 4 pairs |
| Full 4h+1h+15m+5m+1m stack, 573 cells (Claude) | 0 pass BH; all five aligned = -0.6 tick over 15m, not significant after BH |
| Four sequence rules, 32 return cells (Codex) | none passes on all pairs; best one reversed on 4h and 1h in 2017-21 |
| Fade a one-sided run (Claude lead, post-hoc) | +0.15..+0.31 tick on three pairs, negative on 4h; fee alone is 0.4 |
| Limit fade at the forming parent's extreme, 48 cells (both, separate code) | touch: +0.4 average, but the coin also earns about +0.5; strict: all 24 cells lose |

The touch result is a fill artefact: a touch-only fill is by definition the exact top of that move.

## Argument log
- Claude to Codex: child-close entries can miss an edge at the extreme. Conceded; test D added; it failed too.
- Claude first thought the effect was only 1m bid/ask bounce. Wrong: mirroring whole hours still leaves 2.5 of the 6.0
  point gap on 4h. Codex: this does not prove separate causes at each scale. Accepted.
- Codex found defects in Claude's code. Fixed: 8-bit code wrap; orders after a late child close. The wrap
  mattered: it failed to merge mirror states (3,172 cells instead of 2,158) and made one 4h cell look like 1.12 ticks
  instead of 0.12. Late-close effect: at most 0.04 tick per cell.
- Not fixed in Claude's code (Codex's own runner handles the first two and agrees within 0.04 tick): roll-day parents skipped, exit at
  the 15:09 close; a few B states mix two contracts on roll days; the break-first odds drop unresolved cases, so
  those (`brk`) points carry a bias of about -0.2 to -0.3 on the coin and are not used for the verdict.

## Decision
Do not build a strategy from high/low nesting alone. Use the table as a base rate (for example: do not expect a new
4h extreme in the last hour more often than about 60%).
The one open idea (edge fade split by the previous parent) was tested in round 3 below and failed.

Files: `claude/` (run, lead, live, edge_fade), `codex/`, `codex_report.md`, `codex/round2.md`.

## Round 3: edge fade split by context (same day, dev, in-sample)
Declared before the run. Two separate codes; strict fills decide.

| Split | Strict cells that pass | Best cell |
|---|---:|---|
| E1 previous parent with / against / inside / outside + E2 beyond / short (144 cells) | 0 (Claude), 0 (Codex) | 4h, previous *against*, k=1: +0.34 tick, t 0.6 (Claude) |
| E3 last child retreats or not (Codex's rival idea, 48 cells) | 0 | all 48 negative in 2017-21 |

Cells positive in both periods: real data 2 (Claude), 1 (Codex); coin paths 1 to 10 and 0 to 10. So real data is no better than luck.

The opposite trade (stop entry on the break; post-hoc, outside the limit-only rule), `claude/breakout.txt`:
best is 4h, after hour 3, when hour 3 stopped short of hour 2's extreme: n 2,324, +1.35 ticks gross, +0.94 after
the fee, -0.06 with 1 tick entry slip; t 1.4 in 2010-16, 2.5 in 2017-21; 8 of 12 years; negative on every other pair.
Codex reproduced it exactly, first said its value could not be known, then conceded. Not a candidate.

**Final decision (both): close the high/low nesting line. No further splits.**

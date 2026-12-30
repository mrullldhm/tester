"""Phase 2 checks on synthetic bars and Claude's saved score tables."""
import csv
from math import erfc, sqrt
from pathlib import Path

import numpy as np

from studies.four_cases.claude.run import Tape, bh, f3, fit, predict

CLAUDE = Path(__file__).resolve().parents[1] / "claude"


def tape(slot, high, low, close):
    day, session = np.divmod(slot, 1440)
    return Tape(high, low, close, dict(slot=slot, sess=session, sym=np.zeros_like(slot),
                                     seg=day, last_ok=np.full(len(slot), len(slot) - 1)))


def check():
    # A prefix already outside can only finish outside.
    state = [np.array([0, 3])]
    probs = predict(fit(state, np.eye(4)[[0, 3]], 50), [np.array([3])])[0]
    assert np.isclose(probs[0, 3], 26 / 51)

    slot = np.arange(20)
    high, low, close = np.full(20, 10), np.zeros(20, dtype=int), np.full(20, 9)
    high[10:15] = [9, 12, 12, 12, 12]
    low[10:15] = 2
    close[11], close[14] = 11, 10
    example = tape(slot, high, low, close)
    event = f3(example, np.full(20, 2018), np.zeros(20, dtype=int))
    row = event[(event.tf == "5m") & (event.child == 2)].iloc[0]
    assert row.kid == 1 and example.case_of("1m", 11) + 1 == 2
    ids, decision, _, _, moves = example.states(("5m", "1m"), 2)
    assert decision[ids == 2].item() == 11 and moves[ids == 2].item() == -1
    next_open = 12
    assert close[14] - next_open == -2

    keep = slot != 14
    partial = tape(slot[keep], high[keep], low[keep], close[keep])
    assert 2 in partial.parents("5m")
    assert partial.x["slot"][partial.cd["5m"][4][2]] == 13

    slot = np.r_[np.arange(1380), 1440 + np.arange(1380)]
    high = np.full(len(slot), 10)
    high[(slot >= 1200) & (slot < 1380)] = 12
    high[(slot >= 1440) & (slot < 1680)] = 11
    example = tape(slot, high, np.zeros_like(slot), np.full_like(slot, 8))
    assert example.case_of("4h", 6) + 1 == 1 and high[1380] > high[1199]

    print("Synthetic checks passed: impossible mass, event-minute case, entry mark, partial end, 4h reference.")


def table(number):
    with (CLAUDE / f"f{number}.csv").open() as source:
        return list(csv.DictReader(source))


def selected(rows, statistic):
    keep = bh([erfc(abs(float(row[statistic])) / sqrt(2)) for row in rows])
    return [row for row, flag in zip(rows, keep, strict=True) if flag]


def summarize():
    classification, returns, event = map(table, (1, 2, 3))
    for tf in ("4h", "1h", "15m", "5m"):
        better = [row for row in selected(classification, "t") if row["tf"] == tf]
        gross = [row for row in returns if row["tf"] == tf]
        qualified = [row for row in selected(returns, "t") if row["tf"] == tf]
        fades = [row for row in selected(event, "t_l") if row["tf"] == tf and row["bh"] == "True"]
        print(tf, "F1 BH real/coin wins", sum(float(row["t"]) > 0 for row in better),
              sum(float(row["t"]) < 0 for row in better),
              "F2 cells/max/BH", len(gross), max(float(row["ticks"]) for row in gross), len(qualified),
              "F3 both splits BH", len(fades),
              "F3 strongest such fade", max((-float(row["late"]) for row in fades), default=0))
    assert sum(float(row["ticks"]) >= 1.4 for row in returns) == 6
    assert all(float(row["ticks"]) < 1.4 for row in selected(returns, "t"))


if __name__ == "__main__":
    check()
    summarize()

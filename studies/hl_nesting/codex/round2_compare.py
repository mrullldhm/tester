"""Summarize D with day clusters and audit the published cells."""
from pathlib import Path

import numpy as np
import pandas as pd

from studies.hl_nesting.codex.run import student_p

ROOT = Path(__file__).parent
CLAUDE = ROOT.parent / "claude"


def bh(p):
    p = np.asarray(p)
    order = p.argsort()
    q = np.empty(len(p))
    q[order] = np.minimum.accumulate((p[order] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    return np.minimum(q, 1)


def summarize(days):
    days = days.assign(entry_ticks=days.ticks + days.gap_ticks)
    keys = ["parent", "child", "stage", "through", "exit"]
    rows = []
    for key, cell in days.groupby(keys):
        stats = dict(zip(keys, key, strict=True))
        for label, sample in (("all", cell), ("early", cell[cell.year < 2017]), ("late", cell[cell.year >= 2017])):
            n, ticks = (sample.pivot(index="day", columns="path", values=col).fillna(0).to_numpy()
                        for col in ("n", "entry_ticks"))
            total = n.sum(axis=0)
            means = ticks.sum(axis=0) / total
            residual = (ticks - n * means) / total
            observed = sample[sample.path == 0]
            annual = observed.groupby("year").entry_ticks.sum()
            for name, mean, influence, present in (
                ("gross", means[0], residual[:, 0], n[:, 0] > 0),
                ("excess", means[0] - means[1:].mean(), residual[:, 0] - residual[:, 1:].mean(axis=1),
                 n.sum(axis=1) > 0),
            ):
                g = present.sum()
                se = np.linalg.norm(influence) * np.sqrt(g / (g - 1))
                stats[f"{label}_{name}"] = mean
                stats[f"{label}_{name}_p"] = student_p(abs(mean / se), g - 1)
            stats[f"{label}_n"] = int(total[0])
            stats[f"{label}_coin"] = means[1:].mean()
            stats[f"{label}_limit_gross"] = observed.ticks.sum() / total[0]
            stats[f"{label}_positive_years"] = int((annual > 0).sum())
            stats[f"{label}_negative_years"] = int((annual < 0).sum())
        rows.append(stats)
    out = pd.DataFrame(rows)
    for split in ("early", "late"):
        for measure in ("gross", "excess"):
            out[f"{split}_{measure}_q"] = bh(out[f"{split}_{measure}_p"])
    claude = pd.read_csv(CLAUDE / "edge_fade.csv")
    claude["parent"] = claude.parent.map({"4h": 240, "1h": 60, "15m": 15, "5m": 5})
    claude["exit"] = claude.exit.map({"parent end": "end", "+1 parent": "hold"})
    claude["through"] = claude.fill.eq("strict").astype(int)
    out = out.merge(claude.rename(columns={"k": "stage", "n": "claude_n", "ticks": "claude_gross",
                                           "coin": "claude_coin"})[
        ["parent", "stage", "through", "exit", "claude_n", "claude_gross", "claude_coin"]],
        on=["parent", "stage", "through", "exit"], validate="one_to_one")
    out["delta_n"] = out.all_n - out.claude_n
    out["delta_gross"] = out.all_gross - out.claude_gross
    assert len(out) == 48 and out.delta_n.notna().all()
    out.to_csv(ROOT / "round2_cells.csv", index=False)
    return out

"""Audit the saved H18 discovery fills without loading market data."""

import csv
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
START = date(2010, 6, 1)
END = date(2018, 1, 1)
OWNER_FEE = 404  # cents per round trip
STRESS = 2_000  # two $10 CL ticks per round trip


def metrics(daily):
    net = sum(daily.values())
    gains = sum(value for value in daily.values() if value > 0)
    losses = gains - net
    yearly = Counter()
    for day, value in daily.items():
        yearly[day.year] += value
    return {
        "trades": str(len(daily)),
        "net": f"{net / 100:.0f}",
        "per_trade": f"{net / (100 * len(daily)):.2f}",
        "pf": f"{gains / losses:.3f}",
        "years": f"{sum(yearly[year] > 0 for year in range(2011, 2018))}/7",
        "net_less_best5": f"{(net - sum(sorted(daily.values())[-5:])) / 100:.0f}",
    }


def block_test(daily):
    # shortcut: weekdays proxy for exchange sessions, use a saved session index for exact runner parity
    weekdays = [day for offset in range((END - START).days)
                if (day := START + timedelta(days=offset)).weekday() < 5]
    blocks = np.add.reduceat(
        [daily.get(day, 0) for day in weekdays], np.arange(0, len(weekdays), 10)
    )
    signs = np.random.default_rng(42).choice([-1, 1], (10_000, len(blocks)))
    totals = signs @ blocks
    observed = int(blocks.sum())
    p = (1 + np.count_nonzero(totals >= observed)) / (len(signs) + 1)
    block_signs = {day: signs[:, index // 10] for index, day in enumerate(weekdays) if day in daily}
    return p, block_signs, totals


def main():
    with (HERE / "discovery_H18.csv").open(newline="") as source:
        owner = {}
        for row in csv.DictReader(source):
            day = date.fromisoformat(row["entry_ts"][:10])
            if not START <= day < END or day.weekday() >= 5 or day in owner:
                raise ValueError(f"Unexpected H18 trade date {day}")
            move = Decimal(row["exit"]) - Decimal(row["entry"])
            owner[day] = int(move * int(row["side"]) * 100_000) - OWNER_FEE
    with (HERE.parents[1] / "results/C05/discovery.csv").open(newline="") as source:
        published = next(row for row in csv.DictReader(source) if row["id"] == "H18")

    stressed = {day: value - STRESS for day, value in owner.items()}
    owner_net = sum(owner.values()) / 100
    stressed_net = sum(stressed.values()) / 100
    less_best5 = stressed_net - sum(sorted(stressed.values())[-5:]) / 100
    p, block_signs, totals = block_test(stressed)
    raw = metrics(stressed)
    print(f"Owner fills: {len(owner)} trades, ${owner_net:,.2f}, "
          f"${owner_net / len(owner):,.2f}/trade")
    print(f"Stressed fills: {len(stressed)} trades, {stressed_net:,.2f} USD, "
          f"{stressed_net / len(stressed):,.2f} USD/trade, PF {raw['pf']} (rounded)")
    print(f"Positive years (2011–2017): {raw['years']}. "
          f"Net less best five days: {less_best5:,.2f} USD")
    print(f"Independent p: {p:.6f} (one-sided 10-weekday block sign flips, 10,000 draws, seed 42; "
          "zero P&L on weekdays without trades)")

    print("\nMetric                 Recomputed      Published")
    owner_fields = {"owner_fill_net": f"{owner_net:.0f}",
                    "owner_fill_per_trade": f"{owner_net / len(owner):.2f}"}
    for key, value in (owner_fields | raw | {"p": f"{p:.6f}"}).items():
        print(f"{key:23} {value:>10} {published[key]:>14}")

    if len(stressed) - int(published["trades"]) != 1:
        raise ValueError("Expected one fewer stressed trade in discovery.csv")
    published_stress = {key: published[key] for key in raw}
    candidates = [day for day in stressed
                  if metrics({d: v for d, v in stressed.items() if d != day}) == published_stress]
    print("\nDates consistent with one cap drop and all rounded stressed metrics except p:")
    print(", ".join(map(str, sorted(candidates))) or "None")
    if candidates:
        print("The published summary does not identify the dropped date.")
        print(f"Stressed P&L on compatible drop dates (USD): "
              f"{', '.join(f'{value / 100:.2f}' for value in sorted({stressed[day] for day in candidates}))}")
        observed = sum(stressed.values())
        adjusted_p = []
        for day in candidates:
            value = stressed[day]
            adjusted_totals = totals - block_signs[day] * value
            adjusted_p.append((1 + np.count_nonzero(adjusted_totals >= observed - value)) / (len(totals) + 1))
        low, high = min(adjusted_p), max(adjusted_p)
        reference_p = float(published["p"])
        print(f"Cap-compatible weekday-block p: {low:.6f}–{high:.6f}; "
              f"difference from published p: {low - reference_p:+.6f} to {high - reference_p:+.6f}.")
        print("Exact p parity is unverified without the runner's session index and block draws.")
    if not candidates or any(value != published[key] for key, value in owner_fields.items()):
        raise SystemExit("Unexplained discrepancy in the rounded cash metrics.")


if __name__ == "__main__":
    main()

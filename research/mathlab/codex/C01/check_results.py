"""Audit frozen C01 P&L from Codex fills. Run with .venv/bin/python -B."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from cltester.data import add_session, to_ticks, year_path

HERE = Path(__file__).resolve().parent
START = pd.Timestamp("2010-06-01")
END = pd.Timestamp("2018-01-01")
MINUTE = pd.Timedelta(minutes=1)


def block_p(daily):
    """Centred circular 10-day blocks, 10,000 draws and the frozen seed."""
    x = np.asarray(daily, dtype=float)
    block = 10
    centered = x - x.mean()
    sums = sum(np.roll(centered, -offset) for offset in range(block))
    starts = np.random.default_rng(20261230).integers(
        0, len(x), size=(10_000, -(-len(x) // block))
    )
    boot = sums[starts].mean(axis=1) / block
    return (1 + np.count_nonzero(boot >= x.mean())) / (len(boot) + 1)


def metrics(stressed, dates, days):
    daily = pd.Series(stressed, index=dates).groupby(level=0).sum().reindex(days, fill_value=0)
    years = daily.groupby(days.year).sum().reindex(range(2011, 2018))
    wins = stressed[stressed > 0].sum()
    losses = -stressed[stressed < 0].sum()
    return {
        "trades": len(stressed),
        "net": daily.sum() / 100,
        "per_trade": round(stressed.mean() / 100, 2),
        "pf": round(wins / losses, 3) if losses else float("inf"),
        "years": f"{(years > 0).sum()}/7",
        "net_less_best5": (daily.sum() - daily.nlargest(5).sum()) / 100,
        "p": block_p(daily / 100),
    }


def audit():
    # Bars supply the observed trading calendar and the close that set each saved fill's cap.
    bars = add_session(pd.concat([
        pd.read_parquet(year_path(year), columns=["ts", "close"])
        for year in range(2010, 2018)
    ], ignore_index=True)).set_index("ts")
    bars = bars.loc[bars.trading_day.between(START, END, inclusive="left")]
    days = pd.DatetimeIndex(bars.trading_day.unique()).sort_values()
    reference = pd.read_csv(HERE.parents[1] / "results/C01/discovery.csv").set_index("id")
    rows = {}
    exceptions = []
    for model, published in reference.iterrows():
        trades = pd.read_csv(HERE / f"discovery_{model}.csv")
        entry = pd.to_datetime(trades.entry_ts, utc=True)
        day = pd.DatetimeIndex(bars.loc[entry - MINUTE, "trading_day"])
        assert day.equals(pd.DatetimeIndex(bars.loc[entry, "trading_day"]))
        entry_ticks = to_ticks(trades.entry)
        side = trades.side.to_numpy()
        gross = side * (to_ticks(trades.exit) - entry_ticks) * 1000
        owner = gross - 404
        stressed = gross - 2404
        cap_room = 10 - side * (entry_ticks - to_ticks(bars.loc[entry - MINUTE, "close"]))
        assert (cap_room >= 0).all()
        keep = cap_room >= 1
        primary = metrics(stressed, day, days)
        rows[model] = {
            "owner_net": owner.sum() / 100, "gross_ticks/trade": gross.mean() / 1000,
            **primary, "cap_drops": (~keep).sum(),
        }
        comparable = {
            "owner_fill_net": round(owner.sum() / 100),
            "owner_fill_per_trade": round(owner.mean() / 100, 2),
            **(primary if keep.all() else metrics(stressed[keep], day[keep], days)),
        }
        for key in ("net", "net_less_best5"):
            comparable[key] = round(comparable[key])
        for key, value in comparable.items():
            expected = published[key]
            equal = value == expected if key != "p" else abs(value - expected) < 1e-12
            if not equal:
                exceptions.append(f"{model} {key}: Codex {value}, published {expected}")
    print(f"{len(days)} observed discovery trading days, including days without trades")
    print(pd.DataFrame.from_dict(rows, orient="index").to_string(float_format="{:.6f}".format))
    print("Differences beyond cap drops at published precision:")
    print("\n".join(exceptions) if exceptions else "None.")
    print("H02 and H05 were withdrawn before freeze and have no published results.")
    return exceptions


if __name__ == "__main__":
    assert block_p(np.zeros(12)) == 1 and block_p(np.ones(12)) == 1 / 10_001
    sys.exit(bool(audit()))

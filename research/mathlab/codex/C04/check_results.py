"""Audit saved H17 fills. Run with .venv/bin/python -B."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from cltester.data import add_session, to_ticks, year_path
from research.mathlab.codex.C01.check_results import block_p


def audit():
    # Read only timestamps for the scored calendar and closes for the entry cap.
    years = range(2013, 2018)
    bars = add_session(pd.concat([
        pd.read_parquet(year_path(year), columns=["ts", "close"])
        for year in range(2012, 2018)
    ], ignore_index=True)).set_index("ts")
    bars = bars.loc[bars.trading_day.dt.year.isin(years)]
    days = pd.DatetimeIndex(bars.trading_day.unique()).sort_values()
    assert (days.to_series().groupby(days.year).size().reindex(years) > 200).all()

    fills = pd.read_csv(HERE / "discovery_H17.csv")
    entry = pd.DatetimeIndex(pd.to_datetime(fills.entry_ts, utc=True))
    signal = bars.loc[entry - pd.Timedelta(minutes=1)]
    dates = pd.DatetimeIndex(signal.trading_day)
    assert dates.equals(pd.DatetimeIndex(bars.loc[entry, "trading_day"]))
    side = fills.side.to_numpy()
    assert np.isin(side, [-1, 1]).all()
    entry_ticks = to_ticks(fills.entry)
    gross = side * (to_ticks(fills.exit) - entry_ticks) * 1000
    owner = gross - 404
    cap_room = 10 - side * (entry_ticks - to_ticks(signal.close))
    assert (cap_room >= 0).all()
    keep = cap_room >= 1
    stressed = owner[keep] - 2000

    daily = pd.DataFrame({"owner": owner, "stressed": np.where(keep, owner - 2000, 0)}, index=dates)
    daily = daily.groupby(level=0).sum().reindex(days, fill_value=0)
    annual = daily.groupby(days.year).sum()
    assert daily.stressed.sum() == stressed.sum()
    wins = stressed[stressed > 0].sum()
    losses = -stressed[stressed < 0].sum()
    result = {
        "owner_fill_net": owner.sum() / 100,
        "owner_fill_per_trade": owner.mean() / 100,
        "trades": len(stressed),
        "net": stressed.sum() / 100,
        "per_trade": stressed.mean() / 100,
        "pf": wins / losses if losses else float("inf"),
        "years": f"{(annual.stressed > 0).sum()}/{len(years)}",
        "net_less_best5": (daily.stressed.sum() - daily.stressed.nlargest(5).sum()) / 100,
        "p": block_p(daily.stressed / 100),
    }
    print(f"{len(days)} scored sessions, {(daily.stressed == 0).sum()} with zero stressed P&L, "
          f"{(~keep).sum()} stress cap drops")
    print(f"Gross ticks per owner fill: {gross.mean() / 1000:.6f}")
    print("Annual net P&L in dollars")
    print((annual / 100).to_string(float_format="{:,.2f}".format))
    print("H17 audited metrics")
    for field, value in result.items():
        print(f"{field}: {value:.12g}" if isinstance(value, float) else f"{field}: {value}")

    published = pd.read_csv(HERE.parents[1] / "results/C04/discovery.csv").set_index("id").loc["H17"]
    precision = {"owner_fill_net": 0, "net": 0, "net_less_best5": 0,
                 "owner_fill_per_trade": 2, "per_trade": 2, "pf": 3, "p": 12}
    differences = []
    for field, value in result.items():
        expected = published[field]
        if field in precision:
            value, expected = (round(number, precision[field]) for number in (value, expected))
        if value != expected:
            differences.append(f"{field}: Codex {value}, published {expected}")
    print("Differences from discovery.csv at published precision")
    print("\n".join(differences) if differences else "None.")
    return bool(differences)


if __name__ == "__main__":
    assert block_p(np.zeros(12)) == 1 and block_p(np.ones(12)) == 1 / 10_001
    sys.exit(audit())

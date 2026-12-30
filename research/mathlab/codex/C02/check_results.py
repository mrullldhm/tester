"""Audit the saved C02 discovery fills with .venv/bin/python -B."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from cltester.data import add_session, to_ticks, year_path
from research.mathlab.codex.C01.check_results import END, MINUTE, START, block_p, metrics


def audit():
    # Only the session calendar and the signal close are needed from the bars.
    bars = add_session(pd.concat([
        pd.read_parquet(year_path(year), columns=["ts", "close"])
        for year in range(2010, 2018)
    ], ignore_index=True)).set_index("ts")
    bars = bars.loc[bars.trading_day.between(START, END, inclusive="left")]
    days = pd.DatetimeIndex(bars.trading_day.unique()).sort_values()
    reference = pd.read_csv(HERE.parents[1] / "results/C02/discovery.csv").set_index("id")
    exceptions = []
    print(f"{len(days)} observed discovery sessions, including flat days")
    for model in ("H09", "H10", "H11"):
        trades = pd.read_csv(HERE / f"discovery_{model}.csv")
        entry = pd.to_datetime(trades.entry_ts, utc=True)
        signal_bars = bars.loc[entry - MINUTE]
        dates = pd.DatetimeIndex(signal_bars.trading_day)
        assert dates.equals(pd.DatetimeIndex(bars.loc[entry, "trading_day"]))
        side = trades.side.to_numpy()
        entry_ticks = to_ticks(trades.entry)
        gross = side * (to_ticks(trades.exit) - entry_ticks) * 1000
        owner = gross - 404
        stressed = gross - 2404
        cap_room = 10 - side * (entry_ticks - to_ticks(signal_bars.close))
        assert (cap_room >= 0).all()
        keep = cap_room >= 1
        print(f"{model}: {len(owner)} owner fills, owner net ${owner.sum() / 100:,.2f}, "
              f"gross per owner fill ${gross.mean() / 100:,.2f}")
        for timestamp, trade_gross in zip(entry[~keep], gross[~keep], strict=True):
            print(f"  Stress cap drop at {timestamp}, gross ${trade_gross / 100:,.2f}")

        result = metrics(stressed[keep], dates[keep], days)
        print(f"  {result['trades']} stressed fills, net ${stressed[keep].sum() / 100:,.2f}, "
              f"PF {result['pf']:.3f}, positive years {result['years']}, "
              f"net less best 5 ${result['net_less_best5']:,.2f}, p {result['p']:.12f}")
        comparable = {
            "owner_fill_net": round(owner.sum() / 100),
            "owner_fill_per_trade": round(owner.mean() / 100, 2),
            **result,
        }
        for field in ("net", "net_less_best5"):
            comparable[field] = round(comparable[field])
        for field, value in comparable.items():
            expected = reference.at[model, field]
            equal = abs(value - expected) < 1e-12 if field == "p" else value == expected
            if not equal:
                exceptions.append(f"{model} {field}: Codex {value}, published {expected}")
    print("Differences beyond cap drops at published precision:")
    print("\n".join(exceptions) if exceptions else "None.")
    return bool(exceptions)


if __name__ == "__main__":
    assert block_p(np.zeros(12)) == 1 and block_p(np.ones(12)) == 1 / 10_001
    sys.exit(audit())

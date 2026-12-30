"""Audit the saved C03 fills with .venv/bin/python -B."""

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
    # Bars supply the session calendar and cap reference, while saved fills supply P&L.
    bars = add_session(pd.concat([
        pd.read_parquet(year_path(year), columns=["ts", "close"])
        for year in range(2010, 2018)
    ], ignore_index=True)).set_index("ts")
    bars = bars.loc[bars.trading_day.between(START, END, inclusive="left")]
    days = pd.DatetimeIndex(bars.trading_day.unique()).sort_values()
    reference = pd.read_csv(HERE.parents[1] / "results/C03/discovery.csv").set_index("id")
    results = {}
    differences = []
    for model in ("H12", "H13", "H14", "H15", "H16"):
        fills = pd.read_csv(HERE / f"discovery_{model}.csv")
        entry = pd.to_datetime(fills.entry_ts, utc=True)
        signal = bars.loc[entry - MINUTE]
        dates = pd.DatetimeIndex(signal.trading_day)
        assert dates.equals(pd.DatetimeIndex(bars.loc[entry, "trading_day"]))
        side = fills.side.to_numpy()
        assert np.isin(side, [-1, 1]).all()
        entry_ticks = to_ticks(fills.entry)
        gross = side * (to_ticks(fills.exit) - entry_ticks) * 1000
        owner = gross - 404
        stressed = gross - 2404
        cap_room = 10 - side * (entry_ticks - to_ticks(signal.close))
        assert (cap_room >= 0).all()
        keep = cap_room >= 1

        result = metrics(stressed[keep], dates[keep], days)
        results[model] = {
            "owner_fills": len(fills),
            "owner_net": owner.sum() / 100,
            "cap_drops": int((~keep).sum()),
            "cap_net_effect": -stressed[~keep].sum() / 100,
            **result,
        }
        comparable = {
            **result,
            "owner_fill_net": round(owner.sum() / 100),
            "owner_fill_per_trade": round(owner.mean() / 100, 2),
            "net": round(result["net"]),
            "net_less_best5": round(result["net_less_best5"]),
        }
        for field, value in comparable.items():
            expected = reference.at[model, field]
            equal = abs(value - expected) < 1e-12 if field == "p" else value == expected
            if not equal:
                differences.append(f"{model} {field}: Codex {value}, published {expected}")

    print(f"{len(days)} observed discovery sessions, including flat days")
    print(pd.DataFrame.from_dict(results, orient="index").to_string(float_format="{:.6f}".format))
    print("Cap net effect is stressed net with cap drops minus stressed net without cap drops.")
    print("Differences beyond cap drops at published precision:")
    print("\n".join(differences) if differences else "None.")
    return bool(differences)


if __name__ == "__main__":
    assert block_p(np.zeros(12)) == 1 and block_p(np.ones(12)) == 1 / 10_001
    sys.exit(audit())

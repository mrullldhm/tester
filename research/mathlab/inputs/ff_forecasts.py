"""Forecasts for the weekly oil report from a free copy of the Forex Factory calendar -> data/mathlab/eia_forecasts.csv.

    .venv/bin/python -m research.mathlab.inputs.ff_forecasts <forex_factory_cache.csv>
File: https://huggingface.co/datasets/Ehsanrs2/Forex_Factory_Calendar (68,231,084 bytes, card says MIT; the terms of
Forex Factory itself could not be read, so the data stays local and is not committed). Only rows up to 2021 are kept,
and only those on a release day and time of eia_wpsr.csv. No price is touched. Audit FAILED: measurements/M04_audit.md
"""

import hashlib
import sys
from pathlib import Path

import pandas as pd

from cltester.config import ROOT

from .. import HERE

SHA = "f4e92bca4168cfe6e4598d3d2a69ac933dfd6c7c94550e056498a418e3efaf5e"


def main() -> None:
    raw = Path(sys.argv[1])
    if hashlib.sha256(raw.read_bytes()).hexdigest() != SHA:
        raise SystemExit("not the audited file")
    d = pd.read_csv(raw, dtype=str)
    d = d[d["Event"] == "Crude Oil Inventories"]
    ct = pd.to_datetime(d["DateTime"], utc=True).dt.tz_convert("America/Chicago")
    out = pd.DataFrame({"date": ct.dt.strftime("%Y-%m-%d"), "time_ct": ct.dt.strftime("%H:%M")})
    for name in ("Actual", "Forecast", "Previous"):
        out[name.lower()] = pd.to_numeric(d[name].str.replace("M", ""), errors="coerce")  # million barrels
    cal = pd.read_csv(HERE / "inputs" / "eia_wpsr.csv", dtype=str)[["date", "time_ct"]]
    out = cal.merge(out, on=["date", "time_ct"]).dropna()
    path = ROOT / "data" / "mathlab" / "eia_forecasts.csv"
    out.to_csv(path, index=False)
    year = out["date"].str[:4]
    print(path, len(out), "releases;", int(out["date"].between("2010-06-01", "2017-12-31").sum()), "in 2010-06..2017;",
          year.value_counts().sort_index().to_dict())


if __name__ == "__main__":
    main()

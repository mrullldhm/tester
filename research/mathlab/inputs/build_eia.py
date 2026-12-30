"""EIA Weekly Petroleum Status Report release calendar, 2010-2021 -> eia_wpsr.csv.

    .venv/bin/python -m research.mathlab.inputs.build_eia <saved archive page>
Page: https://www.eia.gov/petroleum/supply/weekly/archive/ (release dates since 2011-08-03).
Before that: Wednesday, or Thursday when Monday-Wednesday holds a federal holiday. That rule gives 329 of the 335
archived dates up to 2017. Time: 09:30 CT on Wednesdays, 10:00 CT otherwise (volume spikes agree, 2010-2017).
"""

import re
import sys

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

from .. import HERE

UNCLEAR = [pd.Timestamp("2013-10-21")]  # Monday after the government shutdown: no documented time, no volume spike


def rule(start: str, end: pd.Timestamp) -> list[pd.Timestamp]:
    holidays = USFederalHolidayCalendar().holidays(start, end)
    return [w + pd.Timedelta(days=int(holidays.isin(pd.date_range(w - pd.Timedelta(days=2), w)).any()))
            for w in pd.date_range(start, end, freq="W-WED")]


def main() -> None:
    page = open(sys.argv[1]).read()
    found = {pd.Timestamp(m.replace("_", "-")) for m in re.findall(r"/archive/\d{4}/(\d{4}_\d\d_\d\d)/", page)}
    first = min(found)
    dates = [d for d in rule("2010-01-01", first) if d < first] + sorted(found)
    out = pd.DataFrame({"date": [d for d in dates if d < pd.Timestamp("2022-01-01") and d not in UNCLEAR]})
    out["time_ct"] = ["09:30" if d.day_of_week == 2 else "10:00" for d in out["date"]]
    out["source"] = ["archive" if d >= first else "rule" for d in out["date"]]
    out.to_csv(HERE / "inputs" / "eia_wpsr.csv", index=False)
    print(len(out), out["source"].value_counts().to_dict(), out["time_ct"].value_counts().to_dict())


if __name__ == "__main__":
    main()

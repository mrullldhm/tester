"""Outside information per CL trading day, only what was known before that day began -> data/mathlab/outside.csv.

    .venv/bin/python -m research.mathlab.inputs.outside
Raw files in data/mathlab/raw/ (free, 2026-12-30): OVXCLS, VIXCLS, DTWEXBGS from fred.stlouisfed.org; release dates of
CPI and payrolls from alfred.stlouisfed.org; Fed meeting pages from federalreserve.gov; weekly crude stocks WCESTUS1
from eia.gov. Stocks are today's revised series, not first prints: good enough for a slow state, not for a surprise.
"""

import re

import numpy as np
import pandas as pd

from cltester.config import ROOT

from .. import HERE, extra, lab
from ..grid import Grid, sess

RAW, OUT = ROOT / "data" / "mathlab" / "raw", ROOT / "data" / "mathlab" / "outside.csv"
MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
NOT_NFP = {"2012-12-12", "2013-05-06"}  # not releases of the payroll report


def series(name: str) -> pd.Series:
    d = pd.read_csv(RAW / f"{name}.csv", parse_dates=["observation_date"], index_col=0)[name]
    return pd.to_numeric(d, errors="coerce").dropna()


def known(s: pd.Series, days: pd.DatetimeIndex, lag: int) -> np.ndarray:
    """Last value dated at least `lag` calendar days before each trading day."""
    i = s.index.searchsorted(days - pd.Timedelta(days=lag), side="right") - 1
    return np.where(i >= 0, s.to_numpy()[np.maximum(i, 0)], np.nan)


def fed_days() -> set:
    """Last day of every scheduled meeting."""
    out = set()
    for year in range(2010, 2018):
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", (RAW / f"fomc{year}.html").read_text()))
        for month, day in re.findall(rf"([A-Z][a-z]+(?:/[A-Z][a-z]+)?) ([\d-]+) Meeting - {year}", text):
            out.add(pd.Timestamp(year, MONTHS[month.split("/")[-1][:3]], int(day.split("-")[-1])))
    return out


def dates(name: str) -> list[pd.Timestamp]:
    d = re.findall(r"^(\d{4}-\d\d-\d\d)\s*$", (RAW / f"{name}.txt").read_text(), re.M)
    d = [x for x in d if x not in NOT_NFP]
    last = {x[:7]: pd.Timestamp(x) for x in sorted(d)}  # two dates in a month: the first is a seasonal revision
    return list(last.values())


def main() -> None:
    df = lab.load("C04", "discovery")
    g = Grid(df[df["trading_day"] >= "2010-06-01"].reset_index(drop=True))
    days = pd.DatetimeIndex(g.days)
    out = pd.DataFrame(index=pd.Index(days, name="day"))
    for name, code in (("ovx", "OVXCLS"), ("vix", "VIXCLS")):
        s = series(code)
        out[name] = known(np.log(s / s.rolling(250).mean()).dropna(), days, 1)
    usd = series("DTWEXBGS")
    out["dollar"] = known(np.log(usd / usd.shift(20)).dropna(), days, 7)  # published weekly
    at = sess("13:29")
    gap = (g.close[:, at] - extra.next_month(g)[:, at]) / g.close[:, at]
    out["month_gap"] = pd.Series(gap).ffill(limit=5).shift(1).to_numpy()
    stock = pd.read_csv(RAW / "eia_stocks.csv", parse_dates=["week"], index_col="week")["stock"]
    usual = sum(stock.shift(52 * k) for k in range(1, 6)) / 5
    cal = pd.read_csv(HERE / "inputs" / "eia_wpsr.csv", parse_dates=["date"])["date"]
    level = np.log(stock / usual).dropna()
    level.index = [min((r for r in cal[cal > w]), default=w + pd.Timedelta(days=6)) for w in level.index]
    out["stocks"] = known(level[~level.index.duplicated(keep="last")].sort_index(), days, 1)
    news = {*fed_days(), *dates("cpi"), *dates("nfp"), *cal}
    out["news"] = days.isin(sorted(news)).astype(float)
    out.to_csv(OUT)
    print(out.describe().round(3).to_string(), "\nmissing", out.isna().sum().to_dict(), "fed days", len(fed_days()))
    print(out["news"].groupby(days.year).sum().to_dict())


if __name__ == "__main__":
    main()

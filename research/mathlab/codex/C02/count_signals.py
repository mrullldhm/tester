"""Count the four proposed C02 rules once, without entries, exits or P&L."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from cltester.data import add_session, load_bars
from research.mathlab.grid import Grid, past, sess

START = pd.Timestamp("2010-06-01")
END = pd.Timestamp("2018-01-01")


def signals(g, regular_eia):
    def move(later, earlier, base):
        return np.where(
            g.same_sym((later, 0), (earlier, 0)),
            g.at(g.close, later) - g.at(base, earlier),
            np.nan,
        )

    def bounds(window):
        seen = (g.pos[:, window] >= 0).any(axis=1)
        hi = np.full(len(g.days), np.nan)
        lo = hi.copy()
        hi[seen] = np.nanmax(g.high[seen, window], axis=1)
        lo[seen] = np.nanmin(g.low[seen, window], axis=1)
        return hi, lo

    rth_hi, rth_lo = bounds(slice(sess("08:30"), sess("13:30")))
    span = rth_hi - rth_lo
    valid_stop = np.isfinite(past(span, "mean", days=20))
    lag = np.r_[np.nan, span[:-1]]
    diff = abs(move("09:34", "09:29", g.close))
    news = regular_eia & (diff > past(diff, "quantile", q=0.90))

    r = move("11:59", "08:30", g.open)
    gamma = (lag > past(lag, "quantile", q=0.80)) & np.isfinite(r) & (r != 0)

    har = (lag + past(span, "mean", days=5) + past(span, "mean", days=22)) / 3
    overnight = slice(sess("17:00"), sess("08:30"))
    hi, lo = bounds(overnight)
    symbols = g.sym[:, overnight]
    anchor = g.sym[:, sess("17:00"), None]
    single = ((symbols == -1) | (symbols == anchor)).all(axis=1)
    inventory = move("08:29", "17:00", g.open)
    breakout = np.zeros(len(g.days), dtype=bool)
    for t in ("08:44", "08:59", "09:14", "09:29", "09:44", "09:59", "10:14", "10:29"):
        close = g.at(g.close, t)
        up = (inventory > 0) & (close > hi + har / 4)
        down = (inventory < 0) & (close < lo - har / 4)
        breakout |= single & g.same_sym(("17:00", 0), (t, 0)) & (up | down)

    pressure = abs(move("13:29", "13:14", g.close))
    fade = pressure > past(pressure, "quantile", q=0.80)
    return np.asarray([news, gamma, breakout, fade]) & valid_stop


def main():
    warm = START - pd.Timedelta(days=150)
    frame = add_session(load_bars(str((warm - pd.Timedelta(days=1)).date()), str(END.date())))
    grid = Grid(frame.loc[frame.trading_day.between(warm, END, inclusive="left")])
    days = pd.DatetimeIndex(grid.days)
    # shortcut: Wednesday outside federal-holiday weeks approximates the count,
    # replace with archived release timestamps before freeze.
    holidays = USFederalHolidayCalendar().holidays(warm, END)
    holiday_weeks = holidays.to_period("W-SUN")
    regular_eia = (days.day_of_week == 2) & ~days.to_period("W-SUN").isin(holiday_weeks)
    discovery = days >= START
    counts = signals(grid, regular_eia)[:, discovery].sum(axis=1)
    for number, count in enumerate(counts, 1):
        print(f"C02-{number:02d}: {count}")
    assert (counts >= 120).all(), counts


if __name__ == "__main__":
    main()

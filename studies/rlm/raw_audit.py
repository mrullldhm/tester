"""Check saved 2022-2024 RLM trades against raw 1m bars without the engine. Every trade; prints 10 evenly spaced."""

import numpy as np
import pandas as pd

from cltester.data import load_period

df = load_period("validation")
T = lambda x: np.round(np.asarray(x, float) * 100).astype(int)  # noqa: E731  ticks
o, h, l, c = (T(df[k]) for k in ("open", "high", "low", "close"))  # noqa: E741
ts, hour, ct = df["ts"], df["ts"].dt.floor("h"), df["ct_minute"].to_numpy()
sym, day = df["raw_symbol"].to_numpy(), df["trading_day"].to_numpy()
for run, thr in (("cf2072f0d8a5", 0), ("93984786b9a6", 1)):
    t = pd.read_csv(f"results/rlm/validation_{run}.csv", parse_dates=["entry_ts", "exit_ts"])
    bad, rows = [], []
    for r in t.itertuples():
        i, j, m, s = r.signal_bar, r.entry_bar, r.exit_bar, r.side
        # signal: last bar of its 1h candle, or the next bar when minute 59 is missing; limit = that candle's close
        k = i if ts[i].minute == 59 else i - 1
        lim = c[k]
        err = []
        if hour[k] == hour[k + 1]:
            err.append("signal not at hour end")
        fav, adv = (h, l) if s == 1 else (-l, -h)
        op, L, E, X = s * o, s * lim, s * T(r.entry), s * T(r.exit)
        reach = np.flatnonzero(adv[i + 1 : j + 1] <= L - thr)
        if not len(reach) or i + 1 + reach[0] != j:
            err.append("fill bar")
        if E != min(op[j], L):
            err.append("entry price")
        if ts[j] != r.entry_ts or ts[m] != r.exit_ts or sym[i] != sym[m] or day[i] != day[m]:
            err.append("times/roll/day")
        if r.reason == "stop":
            ok = X == op[m] or adv[m] <= X
            if X != op[m] or m == j:  # stop price known: nothing earlier may have hit the stop or the 1R target
                ok &= not (adv[j:m] <= X).any() and not (fav[j + 1 : m] >= 2 * L - X).any()
        elif r.reason == "target":
            ok = m > j and (X == op[m] or fav[m] >= X)
            if X != op[m]:
                ok &= not (fav[j + 1 : m] >= X).any() and not (adv[j : m + 1] <= 2 * L - X).any()
        elif r.reason == "flatten":
            ok = X == op[m] and ct[m] >= 910 and ct[m - 1] < 910
        else:
            ok = X == s * c[m]
        if not ok:
            err.append("exit")
        if abs((X - E) * 10 - 4.04 - r.net) > 0.001:
            err.append("net")
        bad += [(r.Index, err)] * bool(err)
        rows.append(
            (ts[i], s, lim / 100, r.entry, r.entry_ts, r.exit, r.exit_ts, r.reason, r.net, "; ".join(err) or "ok")
        )
    print(run, "trades", len(t), "mismatches", len(bad), bad[:8])
    w = pd.DataFrame(
        rows, columns=["signal", "side", "limit", "entry", "entry_ts", "exit", "exit_ts", "why", "net", "chk"]
    )
    print(w.iloc[np.linspace(0, len(w) - 1, 10).round().astype(int)].to_string())
    n = t["net"]
    pnl = t.groupby("trading_day")["net"].sum().sort_values()
    print(
        "raw PF",
        n[n > 0].sum() / -n[n <= 0].sum(),
        "| years",
        t.groupby(t.trading_day.str[:4])["net"].agg(["size", "sum"]).round(0).values.tolist(),
        "| sides",
        t.groupby("side")["net"].sum().round(0).to_dict(),
        "| net without 10 worst days",
        round(pnl.iloc[10:].sum()),
        "| net without 10 best days",
        round(pnl.iloc[:-10].sum()),
    )

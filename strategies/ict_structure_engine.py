"""ICT Structure Engine v6.3.0 (WillyAlgoTrader) on CL 5m candles: sweep, CHoCH, displacement, first return.

Rules: docs/strategies/ict_structure_engine/README.md. Source: studies/ict_structure_engine/source.pine (line numbers
as L123). The Pine script is a state machine whose result depends on the order of work inside a bar, so `replay` walks
the 5m candles one by one in that order. Prices are integer ticks; ATR is in ticks.

`without` switches one condition off for step 4 (studies/ict_structure_engine/step4_spec.md, section 4).
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from cltester.config import TICK
from cltester.data import to_ticks
from cltester.indicators import atr_rma, in_session, tf_candles
from cltester.strategy import Base
from cltester.swings import swing_state

EXT, INT, LIQ, HTF = 10, 3, 5, 5  # pivot lengths (L108, L109, L143, L118)
WINDOW, WAIT, WARMUP = 20, 30, 50  # L189, L190, L627
GAP_ATR, EQ_ATR, THIN_ATR, MAX_ATR = 0.2, 0.1, 0.1, 1.5
MAX_OB, MAX_FVG, MAX_POOL = 4, 5, 6
OB_SCAN, OB_SRC = 300, 2
SESSIONS = {"asia": (20 * 60, 24 * 60), "london": (2 * 60, 5 * 60), "nyam": (7 * 60, 10 * 60),
            "nypm": (13 * 60 + 30, 16 * 60)}  # New York minutes, end excluded
NONE = np.iinfo(np.int64).min  # no price


@dataclass(eq=False)
class Zone:
    top: float
    btm: float
    dir: int
    born: int
    fvg: bool
    breaker: bool = False
    touched: bool = False
    setup: bool = False
    entered: bool = False
    alive: bool = True


@dataclass
class Structure:
    """Newest pivot per side (price, bar, broken) and the trend."""

    hi: list | None = None
    lo: list | None = None
    trend: int = 0

    def step(self, close: int) -> int:
        """+-1 BOS, +-2 CHoCH, 0 nothing (L524-545)."""
        up = self.hi is not None and not self.hi[2] and close > self.hi[0]
        dn = self.lo is not None and not self.lo[2] and close < self.lo[0]
        if up:
            self.hi[2] = True
        if dn:
            self.lo[2] = True
        if up:
            ev, self.trend = (2 if self.trend < 0 else 1), 1
        elif dn:
            ev, self.trend = (-2 if self.trend > 0 else -1), -1
        else:
            ev = 0
        return ev


@dataclass
class Feed:
    """Per 5m candle: everything known at its close."""

    ext: tuple  # (new high price, new high bar, new low price, new low bar), NONE when no new pivot
    int_: tuple | None  # None: the same structure as ext (owner swings)
    liq: tuple
    cur: tuple | None  # owner swings: bar index of the current high and low (-1 none), to restore older points
    h4: tuple = field(default=())  # 4h swing high, low (ticks, NONE when missing)


def pivots(h: np.ndarray, l: np.ndarray, n: int) -> tuple:  # noqa: E741
    """ta.pivothigh / ta.pivotlow(n, n), placed on the bar that confirms them. Older bars may be equal, newer must be
    strictly beyond (tie rule open until checked against TradingView)."""
    size = len(h)
    out = []
    for x in (h, -l):
        price, bar = np.full(size, NONE), np.full(size, -1)
        if size > 2 * n:
            w = np.lib.stride_tricks.sliding_window_view(x, 2 * n + 1)
            mid = w[:, n]
            ok = (w[:, :n].max(axis=1) <= mid) & (w[:, n + 1:].max(axis=1) < mid)
            at = np.flatnonzero(ok) + 2 * n
            price[at], bar[at] = mid[ok], at - n
        out += [price, bar]
    out[2] = np.where(out[2] == NONE, NONE, -out[2])
    return tuple(out)


def _blocks_4h(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """4h block number of every 1m bar, and the first bar of every block."""
    key = pd.factorize(df["trading_day"])[0].astype(np.int64) * 10 + df["sess_minute"].to_numpy() // 240
    start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    return np.repeat(np.arange(len(start)), np.diff(np.r_[start, len(key)])), start


def script_feed(df: pd.DataFrame, cd: pd.DataFrame, h: np.ndarray, l: np.ndarray) -> Feed:  # noqa: E741
    block, start = _blocks_4h(df)
    ph, _, pl, _ = pivots(np.maximum.reduceat(to_ticks(df["high"]), start),
                          np.minimum.reduceat(to_ticks(df["low"]), start), HTF)
    last = []
    for p in (ph, pl):
        at = np.maximum.accumulate(np.where(p != NONE, np.arange(len(p)), -1))
        last.append(np.where(at >= 0, p[np.maximum(at, 0)], NONE))
    prev = block[cd["first"].to_numpy()] - 1  # the last block closed before this candle opened (L614, L638)
    h4 = tuple(np.where(prev >= 0, v[np.maximum(prev, 0)], NONE) for v in last)
    return Feed(pivots(h, l, EXT), pivots(h, l, INT), pivots(h, l, LIQ), None, h4)


def _ticks_or_none(v: np.ndarray) -> np.ndarray:
    return np.where(np.isnan(v), NONE, np.round(np.nan_to_num(v) / TICK)).astype(np.int64)


def owner_feed(df: pd.DataFrame, cd: pd.DataFrame) -> Feed:
    st, at = swing_state(df, "5m"), cd["avail"].to_numpy()
    opens = pd.DatetimeIndex(cd["ts"])
    ev, cur = [], []
    for k in ("sh", "sl"):
        price = _ticks_or_none(st[f"5m_{k}"].to_numpy()[at])
        bar = opens.get_indexer(pd.DatetimeIndex(st[f"5m_{k}_ts"].iloc[at]))
        seen = np.maximum.accumulate(np.r_[-1, bar[:-1]])
        new = bar > seen
        ev += [np.where(new, price, NONE), np.where(new, bar, -1)]
        cur.append(bar)
    s4, before = swing_state(df, "4h"), cd["first"].to_numpy() - 1
    h4 = tuple(np.where(before >= 0, _ticks_or_none(s4[f"4h_{k}"].to_numpy()[np.maximum(before, 0)]), NONE)
               for k in ("sh", "sl"))
    return Feed(tuple(ev), None, tuple(ev), tuple(cur), h4)


def _previous(df: pd.DataFrame, key: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per 1m bar: group number, and the high and low of the group before."""
    start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    gid = np.repeat(np.arange(len(start)), np.diff(np.r_[start, len(key)]))
    hi = np.r_[NONE, np.maximum.reduceat(to_ticks(df["high"]), start)[:-1]]
    lo = np.r_[NONE, np.minimum.reduceat(to_ticks(df["low"]), start)[:-1]]
    return gid, hi[gid], lo[gid]


def _trim(zones: list[Zone], d: int, most: int) -> None:
    """Keep the newest `most` zones of one side, by list position (L866-875)."""
    for z in [z for z in zones if z.dir == d][:-most]:
        z.alive = False
        zones.remove(z)


CONDITIONS = ("sweep", "killzone", "displacement", "location")


def replay(df: pd.DataFrame, swings: str = "script", without: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Walk every 5m candle. Returns (candles, armed setups). Setup columns: side, sweep, arm, end (candle positions),
    kind, top, btm (zone at arming, ticks), outcome, close, stop (ticks, signals only)."""
    if without is not None and without not in CONDITIONS:
        raise ValueError(f"without must be one of {CONDITIONS}, got {without!r}")
    cd = tf_candles(df, "5m")
    cd = cd[cd["avail"] < len(df)].reset_index(drop=True)
    n = len(cd)
    o, h, l, c = (to_ticks(cd[k]) for k in ("open", "high", "low", "close"))
    tr0 = np.r_[h[0] - l[0], np.maximum(h[1:], c[:-1]) - np.minimum(l[1:], c[:-1])].astype(float)
    atr50 = atr_rma(h, l, c, 50).to_numpy()
    atr50 = np.where(np.isnan(atr50), tr0, atr50)
    atr14 = np.nan_to_num(atr_rma(h, l, c, 14).to_numpy())
    if swings == "script":
        feed = script_feed(df, cd, h, l)
    elif swings == "owner":
        feed = owner_feed(df, cd)
    else:
        raise ValueError(f"swings must be script or owner, got {swings!r}")

    first = cd["first"].to_numpy()
    tday = pd.DatetimeIndex(df["trading_day"])
    days = tday.as_unit("ns").asi8 // 86_400_000_000_000
    day, pdh, pdl = (v[first] for v in _previous(df, days))
    week, pwh, pwl = (v[first] for v in _previous(df, (days + 3) // 7))
    ny = pd.DatetimeIndex(cd["ts"]).tz_convert("America/New_York")
    ny_min = np.asarray(ny.hour * 60 + ny.minute)
    inside = {k: (ny_min >= a) & (ny_min < b) for k, (a, b) in SESSIONS.items()}
    killzone = np.logical_or.reduce(list(inside.values())) | (without == "killzone")

    # gap[d][i]: candle i completes a gap of direction d that is big enough (L755-757)
    gap = {1: np.zeros(n, dtype=bool), -1: np.zeros(n, dtype=bool)}
    gap[1][2:] = (l[2:] > h[:-2]) & (c[1:-1] > h[:-2]) & (l[2:] - h[:-2] >= GAP_ATR * atr50[2:])
    gap[-1][2:] = (h[2:] < l[:-2]) & (c[1:-1] < l[:-2]) & (l[:-2] - h[2:] >= GAP_ATR * atr50[2:])

    keys: dict[str, list] = {}  # name -> [price, side, taken]
    ranges: dict[str, list] = {}  # running high and low of a session
    active = dict.fromkeys(SESSIONS, False)
    pools: list[list] = []  # [price, side]
    sweep, used = {1: -1, -1: -1}, {1: -1, -1: -1}  # keyed by setup side: 1 = a low was swept
    ext, inner = Structure(), Structure()
    broken: dict[int, set] = {1: set(), -1: set()}  # owner swings: candles whose swing was already broken
    obs: list[Zone] = []
    fvgs: list[Zone] = []
    cur: dict | None = None  # the waiting setup
    rows: list[dict] = []

    def finish(i: int, outcome: str) -> None:
        cur.update(end=i, outcome=outcome)
        cur.pop("zone").setup = False
        rows.append(cur)

    def install(s: Structure, ev: tuple, i: int) -> None:
        if ev[0][i] != NONE:
            s.hi = [ev[0][i], ev[1][i], False]
        if ev[2][i] != NONE:
            s.lo = [ev[2][i], ev[3][i], False]

    def restore(s: Structure, i: int) -> None:
        """Owner swings: follow a removal back to the older point, which keeps its broken mark."""
        for name, side, x, now in (("hi", 1, h, feed.cur[0][i]), ("lo", -1, l, feed.cur[1][i])):
            old = getattr(s, name)
            if now < 0:
                setattr(s, name, None)
            elif old is None or old[1] != now:
                setattr(s, name, [x[now], now, now in broken[side]])

    for i in range(n):
        # 1. key levels (L1283-1319)
        if i and day[i] != day[i - 1] and pdh[i] != NONE:
            keys["pdh"], keys["pdl"] = [pdh[i], 1, False], [pdl[i], -1, False]
        if i and week[i] != week[i - 1] and pwh[i] != NONE:
            keys["pwh"], keys["pwl"] = [pwh[i], 1, False], [pwl[i], -1, False]
        for k in SESSIONS:
            now = inside[k][i]
            if now:
                ranges[k] = [max(ranges[k][0], h[i]), min(ranges[k][1], l[i])] if active[k] else [h[i], l[i]]
            elif active[k]:
                keys[k + "_h"], keys[k + "_l"] = [ranges[k][0], 1, False], [ranges[k][1], -1, False]
            active[k] = now

        # 2. sweeps, then new pools (L1091-1174, L1322-1334)
        left = []
        for p in pools:
            if h[i] > p[0] if p[1] > 0 else l[i] < p[0]:
                if c[i] < p[0] if p[1] > 0 else c[i] > p[0]:
                    sweep[-p[1]] = i
            else:
                left.append(p)
        pools = left
        for k in keys.values():
            if not k[2] and (h[i] > k[0] if k[1] > 0 else l[i] < k[0]):
                k[2] = True
                if c[i] < k[0] if k[1] > 0 else c[i] > k[0]:
                    sweep[-k[1]] = i
        for side, price in ((1, feed.liq[0][i]), (-1, feed.liq[2][i])):
            if price == NONE:
                continue
            same = [p for p in pools if p[1] == side]
            near = next((p for p in same if abs(p[0] - price) <= EQ_ATR * atr50[i]), None)
            if near is not None:
                near[0] = max(near[0], price) if side > 0 else min(near[0], price)
            else:
                pools.append([price, side])
                if len(same) + 1 > MAX_POOL:
                    pools.remove(same[0])

        # 3. structure (L1392-1393)
        install(ext, feed.ext, i)
        if feed.cur is not None:
            restore(ext, i)
        ev_ext = ext.step(c[i])
        if feed.cur is not None:
            for s, side in ((ext.hi, 1), (ext.lo, -1)):
                if s is not None and s[2]:
                    broken[side].add(s[1])
            ev_int = 0
        else:
            install(inner, feed.int_, i)
            ev_int = inner.step(c[i])

        # 4. may a setup arm (L1422-1425)
        ch = {1: ev_ext == 2 or ev_int == 2, -1: ev_ext == -2 or ev_int == -2}
        arm = 0
        for d in (1, -1):
            swept = without == "sweep" or (sweep[d] >= 0 and sweep[d] != used[d] and i - sweep[d] <= WINDOW)
            if i >= WARMUP and killzone[i] and ch[d] and not ch[-d] and swept:
                arm = d

        # 5. order blocks (L890-940, L1428-1445)
        for z in obs[::-1]:
            beyond = c[i] < z.btm if z.dir > 0 else c[i] > z.top
            if beyond:
                if z.breaker:
                    z.alive = False
                    obs.remove(z)
                else:
                    z.breaker, z.setup, z.touched, z.dir, z.born = True, False, False, -z.dir, i
            elif not z.touched and l[i] <= z.top and h[i] >= z.btm:
                z.touched = True
                if z.setup:
                    z.setup, z.entered = False, True
        _trim(obs, 1, MAX_OB)
        _trim(obs, -1, MAX_OB)
        if ev_ext:
            d = 1 if ev_ext > 0 else -1
            z = _order_block(d, i, (ext.hi if d > 0 else ext.lo)[1], o, h, l, c, atr50[i])
            if z is not None and not _overlaps(obs, z):
                obs.append(z)
                _trim(obs, d, MAX_OB)

        # 6. gaps (L1019-1046, L1483-1492)
        for z in fvgs[::-1]:
            if not z.touched and l[i] <= z.top and h[i] >= z.btm:
                z.touched = True
                if z.setup:
                    z.entered = bool(c[i] >= z.btm if z.dir > 0 else c[i] <= z.top)
                    z.setup = False
            if l[i] <= z.btm if z.dir > 0 else h[i] >= z.top:
                z.alive = False
                fvgs.remove(z)
            elif z.dir > 0:
                z.top = min(z.top, l[i])
            else:
                z.btm = max(z.btm, h[i])
        for d in (1, -1):
            if gap[d][i]:
                top, btm = (l[i], h[i - 2]) if d > 0 else (l[i - 2], h[i])
                fvgs.append(Zone(top, btm, d, i, True))
                _trim(fvgs, d, MAX_FVG)

        # 7. the waiting setup (L1498-1523)
        if cur is not None:
            z, d = cur["zone"], cur["side"]
            if i > cur["arm"] + WAIT:
                finish(i, "expired")
                cur = None
            elif ch[-z.dir]:  # the zone's side now: a block broken on this bar has already flipped (L1500)
                finish(i, "opposite")
                cur = None
            elif z.entered:
                top, btm = feed.h4[0][i], feed.h4[1][i]
                known = top != NONE and btm != NONE and top > btm
                if without == "location" or (known and d * (2 * c[i] - top - btm) < 0):
                    a = atr14[i]
                    if d > 0:
                        stop = int(np.floor(min(l[i] - 0.25 * a, c[i] - 0.5 * a) + 1e-9))
                    else:
                        stop = int(np.ceil(max(h[i] + 0.25 * a, c[i] + 0.5 * a) - 1e-9))
                    cur.update(close=int(c[i]), stop=stop)
                    finish(i, "signal" if d * (c[i] - stop) > 0 else "invalid")
                else:
                    finish(i, "location")
                cur = None
            elif not z.alive or not z.setup:
                finish(i, "broken")
                cur = None

        # 8. arming (L1525-1554)
        if arm:
            s = i - WINDOW if without == "sweep" else sweep[arm]
            zone = None
            if without == "displacement" or gap[arm][min(s + 1, i):i + 1].any():
                zone = next((z for z in fvgs[::-1] if z.dir == arm and not z.touched and z.born >= s), None)
                if zone is None:
                    zone = next((z for z in obs[::-1] if z.dir == arm and not z.breaker and not z.touched
                                 and z.born == i), None)
            if zone is not None:
                if cur is not None:
                    finish(i, "replaced")
                zone.setup = True
                used[arm] = s
                cur = {"side": arm, "sweep": s, "arm": i, "end": -1, "kind": "FVG" if zone.fvg else "OB",
                       "top": float(zone.top), "btm": float(zone.btm), "outcome": "open", "close": np.nan,
                       "stop": np.nan, "zone": zone}
    if cur is not None:
        finish(n - 1, "open")
    cols = ["side", "sweep", "arm", "end", "kind", "top", "btm", "outcome", "close", "stop"]
    out = pd.DataFrame(rows, columns=cols)
    sym = df["raw_symbol"].to_numpy()[first]
    is_signal = (out["outcome"] == "signal").to_numpy()
    out["roll"] = is_signal & (sym[out["sweep"].to_numpy(int)] != sym[out["end"].to_numpy(int)])
    return cd, out


def _order_block(d: int, i: int, swing: int, o, h, l, c, atr: float) -> Zone | None:  # noqa: E741
    """L762-795 and L1436-1444."""
    n = max(1, min(i - swing, OB_SCAN))
    if i - n < 0:
        return None
    x = l if d > 0 else -h  # lows for a long, mirrored highs for a short
    back = x[i - n:i][::-1]  # back[k - 1] = candle i - k; argmin takes the newest of equals
    ext = 1 + int(np.argmin(back))
    src = next((k for k in range(ext, min(ext + OB_SRC, n) + 1) if d * (c[i - k] - o[i - k]) < 0), None)
    if src is None:
        return None
    far = float(d * x[i - ext])
    j = i - src
    near = float(max(o[j], c[j]) if d > 0 else min(o[j], c[j]))
    if abs(near - far) < THIN_ATR * atr:
        near = float(h[j] if d > 0 else l[j])
    if abs(near - far) > MAX_ATR * atr:
        near = far + d * MAX_ATR * atr
    if abs(near - far) < 1:
        return None
    path = d * (l if d > 0 else h)[i - ext + 1:i + 1]  # after the extreme, this bar included
    away = np.flatnonzero(path > d * near)
    touched = bool(len(away) and (path[away[0] + 1:] <= d * near).any())
    return Zone(max(near, far), min(near, far), d, i, False, touched=touched)


def _overlaps(obs: list[Zone], new: Zone) -> bool:
    return any(z.dir == new.dir and not z.breaker and not z.touched
               and min(new.top, z.top) - max(new.btm, z.btm) > 0.5 * min(new.top - new.btm, z.top - z.btm)
               for z in obs)


class Strategy(Base):
    NAME = "ict_structure_engine"
    ABOUT = "ICT Structure Engine: sweep, CHoCH in a killzone, displacement gap, first return in 4h discount/premium."
    PARAMS = {"swings": "script"}

    def manage(self, ctx) -> tuple[int, bool]:
        """Stop to the signal close once a finished 5m slot has reached 1R; a slot that closes beyond the signal close
        on the losing side ends the trade instead (L1624-1641)."""
        m = ctx.m
        if ctx.state.get("done") or self._slot[m] == self._slot[m - 1]:
            return ctx.S, False
        entry = self._entry[ctx.i]
        seen = ctx.state.get("seen", ctx.j + 1)
        ctx.state["seen"] = m
        best = self._high[seen:m] if ctx.side > 0 else -self._low[seen:m]
        if not len(best) or best.max() < ctx.to_side(entry) + self._risk[ctx.i]:
            return ctx.S, False
        ctx.state["done"] = True
        if ctx.to_side(self._close[m - 1]) < ctx.to_side(entry):
            return ctx.S, True
        return max(ctx.S, int(ctx.to_side(entry))), False

    def signals(self, df: pd.DataFrame, p: dict) -> pd.DataFrame:
        cd, s = replay(df, p["swings"])
        s = s[(s["outcome"] == "signal") & ~s["roll"] & in_session(df, cd)[s["end"].to_numpy(int)]]
        entry, stop = s["close"].to_numpy(float), s["stop"].to_numpy(float)
        at = cd["avail"].to_numpy()[s["end"].to_numpy(int)]
        self._entry = dict(zip(at, entry.astype(int), strict=True))
        self._risk = dict(zip(at, np.abs(entry - stop).astype(int), strict=True))
        self._high, self._low, self._close = (to_ticks(df[k]) for k in ("high", "low", "close"))
        self._slot = pd.DatetimeIndex(df["ts"]).as_unit("ns").asi8 // 300_000_000_000
        return pd.DataFrame({"side": s["side"].to_numpy(int), "limit": entry * TICK, "stop": stop * TICK,
                             "target": (entry + 3 * (entry - stop)) * TICK, "expire_min": 5},
                            index=at)

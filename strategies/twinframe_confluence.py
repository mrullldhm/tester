"""TwinFrame Confluence HTF v1.2.0 (WillyAlgoTrader) on CL 5m candles: overlap of 1h and 4h zones.

Rules and port notes: docs/strategies/twinframe_confluence/README.md. Source: studies/twinframe_confluence/source.pine
(line numbers as L123). The script is a state machine whose result depends on the order of work inside a bar, so
`replay` walks the 5m candles one by one in that order. Prices are integer ticks; ATR is in ticks.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from cltester.data import add_session, to_ticks
from cltester.indicators import atr_rma, tf_candles
from cltester.swings import swing_state
from strategies.ict_structure_engine import NONE, _previous, _ticks_or_none, pivots

ATR_LEN, BUFFER, ZONE_CAP, EARLY_BARS, ORIGIN_BACK = 14, 120, 80, 3, 5  # L51-55
MERGE_SHARE, MIN_OVERLAP, CONF_TOL, POOL_CAP = 0.7, 0.2, 0.25, 120  # L56-60
VIEW_BARS, SWING_LEN, LOOKBACK, EARLY_IMPULSE, OB_BODY, OB_HEIGHT = 29, 3, 10, 0.5, 0.7, 1.5  # L91, L107-117
MIN_GAP, MAX_AGE, MIN_SCORE, MAX_CONF = 0.1, 150, 4.0, 3  # L121-139
POOL_LEN, EQUAL_TOL, POOL_AGE, WARMUP = 8, 0.15, 1000, 50  # L147-155, L64
ASIA, LONDON = (0, 480), (480, 780)  # minutes, Europe/London
FLAT = 1330  # 15:10 CT in minutes since 17:00 CT
EPS = 1e-9
SWINGS, LIQ, ORDERS = ("script", "owner"), ("liq", "noliq"), ("all", "best")


@dataclass(eq=False)
class Zone:
    top: int
    bot: int
    side: int
    ob: bool
    num: int  # source candle number, the age counts from it
    impulse: float
    start: int  # number of the first searched candle (contract rule)
    confirmed: bool = True
    touches: int = 0
    last_hit: int = -10
    inverse: bool = False
    origin: int = 0  # inverted gaps: source candle of the gap


@dataclass(eq=False)
class Area:
    """Overlap of zones, before the tests that need the current price."""

    top: int
    bot: int
    side: int
    best: float
    mixed: bool
    members: list


class Engine:
    """One timeframe: closed candles, structure and zones (L372-387, L488-764). Candle k has number k; 0 is unused."""

    def __init__(self, o, h, l, c, swings):  # noqa: E741
        self.o, self.h, self.l, self.c = o, h, l, c
        self.swings = swings  # None: script pivots. Else per candle (high price, high num, low price, low num)
        self.zones: list[Zone] = []
        self.count, self.atr, self.trend = 0, None, 0
        self.level = {1: None, -1: None}  # 1: swing high, -1: swing low; [price, num]
        self.broken: dict[int, set] = {1: set(), -1: set()}
        self.seen: dict[int, set] = {1: set(), -1: set()}  # owner swings: candles shown so far
        self.view = (None, None)

    def score(self, z: Zone) -> float:
        s = min(max((z.impulse - 0.5) / 1.5, 0.0), 1.0) * 4.0 + max(0, 3 - z.touches) + 1 + z.side * self.trend
        s += min(max(1.0 - (self.count - z.num) / MAX_AGE, 0.0), 1.0)
        return max(0.0, s - (0 if z.confirmed else 1))

    def add(self, z: Zone) -> None:
        zs = self.zones
        for i in range(len(zs) - 1, -1, -1):
            q = zs[i]
            if (q.side, q.ob, q.inverse) != (z.side, z.ob, z.inverse):
                continue
            if (q.origin == z.origin) if z.inverse else (q.num == z.num):
                q.confirmed |= z.confirmed
                return
            overlap = min(q.top, z.top) - max(q.bot, z.bot)
            heights = (q.top - q.bot, z.top - z.bot)
            if overlap > 0 and overlap >= (min(heights) if z.ob else max(heights)) * MERGE_SHARE - EPS:
                if z.confirmed and not q.confirmed:
                    z.touches, z.last_hit = max(z.touches, q.touches), q.last_hit
                del zs[i]
        zs.append(z)
        if len(zs) > ZONE_CAP:
            del zs[0]

    def close_candle(self) -> None:
        k = self.count + 1  # the candle that closes
        pc = self.c[k - 1] if k > 1 else None
        tr = self.h[k] - self.l[k]
        if pc is not None:
            tr = max(tr, abs(self.h[k] - pc), abs(self.l[k] - pc))
        prev = tr if self.atr is None else self.atr
        n = min(k, ATR_LEN)
        self.atr = float(tr) if self.atr is None else (self.atr * (n - 1) + tr) / n
        self.count = k
        self.first = max(1, k - BUFFER + 1)  # oldest candle kept
        self._remove_used(k, prev)
        self._gaps(k, prev)
        if self.swings is None:
            self._pivots(k)
        else:
            self._owner_swings(k)
        self._early(k, prev)
        for side in (1, -1):
            lv = self.level[side]
            if lv and lv[1] not in self.broken[side] and (self.c[k] - lv[0]) * side > 0:
                self.broken[side].add(lv[1])
                self.trend = side
                for z in self.zones:
                    if z.ob and z.side == side and z.num >= lv[1]:
                        z.confirmed = True
                self._bos(k, side, lv[1], prev)
        a = max(1, k - VIEW_BARS + 1)
        self.view = (max(self.h[a:k + 1]), min(self.l[a:k + 1]))

    def _remove_used(self, k: int, prev: float) -> None:
        c, flipped, keep = self.c[k], [], []
        for z in self.zones:
            used = c < z.bot if z.side > 0 else c > z.top
            if used and not z.ob and not z.inverse:
                flipped.append(Zone(z.top, z.bot, -z.side, False, k, abs(c - self.o[k]) / prev if prev > 0 else 0.0,
                                    z.start, inverse=True, origin=z.num))
            if not used and k - z.num <= MAX_AGE:
                keep.append(z)
        self.zones = keep
        for z in flipped:
            self.add(z)

    def _gaps(self, k: int, prev: float) -> None:
        if k < 3 or prev <= 0:
            return
        imp = abs(self.c[k - 1] - self.o[k - 1]) / prev
        up, dn = self.l[k] - self.h[k - 2], self.l[k - 2] - self.h[k]
        if up > 0 and up >= MIN_GAP * prev - EPS:
            self.add(Zone(self.l[k], self.h[k - 2], 1, False, k - 1, imp, k - 2))
        if dn > 0 and dn >= MIN_GAP * prev - EPS:
            self.add(Zone(self.l[k - 2], self.h[k], -1, False, k - 1, imp, k - 2))

    def _pivots(self, k: int) -> None:
        p = k - SWING_LEN
        if p - SWING_LEN < 1:
            return
        for side, x in ((1, self.h), (-1, self.l)):
            v = x[p] * side
            if all(x[p - i] * side <= v and x[p + i] * side < v for i in range(1, SWING_LEN + 1)):
                self.level[side] = (x[p], p)

    def _owner_swings(self, k: int) -> None:
        for side, (price, num) in ((1, self.swings[k][:2]), (-1, self.swings[k][2:])):
            self.level[side] = None if price == NONE else (price, num)
            if num not in self.seen[side]:
                if num < max(self.seen[side], default=-1):  # older, but shown for the first time: never new
                    self.broken[side].add(num)
                self.seen[side].add(num)

    def _swept(self, side: int, src: int, extreme: int) -> bool:
        """The extreme lies strictly beyond the up to 10 kept candles before the source (L522-530)."""
        a = max(self.first, src - LOOKBACK)
        if src <= self.first:
            return False
        return min(self.l[a:src]) > extreme if side > 0 else max(self.h[a:src]) < extreme

    def _early(self, k: int, prev: float) -> None:
        side = int(np.sign(self.c[k] - self.o[k]))
        if side == 0 or k - self.first < EARLY_BARS or prev <= 0:
            return
        src = next((i for i in range(k - 1, k - EARLY_BARS - 1, -1) if (self.c[i] - self.o[i]) * side < 0), 0)
        if src <= self.first:
            return
        near = self.h[src] if side > 0 else self.l[src]
        ext = min(self.l[src:k + 1]) if side > 0 else max(self.h[src:k + 1])
        if (self.c[k] - near) * side <= 0 or any((self.c[i] - near) * side > 0 for i in range(src + 1, k)):
            return
        height, move = (near - ext) * side, abs(self.c[k] - ext)
        if (height > 0 and height <= OB_HEIGHT * prev + EPS and move >= EARLY_IMPULSE * prev - EPS
                and self._swept(side, src, ext)):
            self.add(Zone(max(near, ext), min(near, ext), side, True, src, move / prev,
                          max(self.first, src - LOOKBACK), confirmed=False))

    def _bos(self, k: int, side: int, pivot: int, prev: float) -> None:
        first = max(self.first, pivot)
        x = self.l if side > 0 else self.h
        ext = min(x[first:k + 1]) if side > 0 else max(x[first:k + 1])
        origin = next(i for i in range(k, first - 1, -1) if x[i] == ext)
        src = next((i for i in range(origin, max(self.first, origin - ORIGIN_BACK) - 1, -1)
                    if (self.c[i] - self.o[i]) * side < 0), origin)
        body = max(0, max((self.c[i] - self.o[i]) * side for i in range(origin, k + 1)))
        near = self.h[src] if side > 0 else self.l[src]
        far = min(x[src], x[origin]) if side > 0 else max(x[src], x[origin])
        height = (near - far) * side
        if (src < k and (self.c[k] - near) * side > 0 and height > 0 and height <= OB_HEIGHT * prev + EPS
                and prev > 0 and body >= OB_BODY * prev - EPS):
            self.add(Zone(max(near, far), min(near, far), side, True, src, body / prev, min(first, src)))

    def touch(self, high: int, low: int) -> bool:
        """Count touches of one 5m candle (L731-741). True when a score may have changed."""
        changed = False
        for z in self.zones:
            if low <= z.top if z.side > 0 else high >= z.bot:
                if self.count - z.last_hit > 1:
                    z.touches += 1
                    changed = True
                z.last_hit = self.count
        return changed


class Pool:
    __slots__ = ("price", "side", "bar", "pierced")

    def __init__(self, price: int, side: int, bar: int):
        self.price, self.side, self.bar = price, side, bar
        self.pierced: int | None = None

    def update(self, i: int, high: int, low: int, close: int) -> int:
        """0 untouched (or not decided yet), 1 swept, 2 broken (L845-860)."""
        if self.pierced is None and (high > self.price if self.side > 0 else low < self.price):
            self.pierced = i
        if self.pierced is None:
            return 0
        if (close - self.price) * self.side <= 0:
            return 1
        return 2 if i - self.pierced >= 1 else 0


class Liquidity:
    """5m pools and key levels (L828-880, L1464-1493, L1548-1571). side 1: highs, -1: lows."""

    def __init__(self):
        self.pools: list[list] = []  # [pool, state]; swept pools keep their place
        self.keys: dict[str, list[Pool]] = {}
        self.ranges: dict[str, list | None] = {}

    def add(self, price: int, side: int, bar: int, tol: float) -> None:
        for p, state in reversed(self.pools):
            if p.side == side and state == 0 and p.pierced is None and abs(p.price - price) <= tol + EPS:
                p.price = max(p.price, price) if side > 0 else min(p.price, price)
                return
        self.pools.append([Pool(price, side, bar), 0])
        if len(self.pools) > POOL_CAP:
            del self.pools[0]

    def set_key(self, name: str, hi: int, lo: int, i: int) -> None:
        self.keys[name] = [Pool(hi, 1, i), Pool(lo, -1, i)]

    def session(self, name: str, on: bool, i: int, high: int, low: int) -> None:
        r = self.ranges.get(name)
        if on:
            self.ranges[name] = [max(r[0], high), min(r[1], low)] if r else [high, low]
        elif r:
            self.set_key(name, r[0], r[1], i)
            self.ranges[name] = None

    def update(self, i: int, high: int, low: int, close: int) -> None:
        drop = False
        for e in self.pools:
            if e[1] == 0:
                e[1] = e[0].update(i, high, low, close)
            if e[1] == 2 or i - e[0].bar > POOL_AGE:
                e[1], drop = 2, True
        if drop:
            self.pools = [e for e in self.pools if e[1] != 2]
        for name, ps in self.keys.items():
            self.keys[name] = [p for p in ps if p.update(i, high, low, close) == 0]

    def near(self, side: int, top: int, bot: int, tol: float) -> bool:
        """Untouched lows for a long area, highs for a short one (L1024-1038)."""
        lo, hi = bot - tol - EPS, top + tol + EPS
        return (any(s == 0 and p.side == -side and lo <= p.price <= hi for p, s in self.pools)
                or any(p.side == -side and lo <= p.price <= hi for ps in self.keys.values() for p in ps))


def overlaps(e1: Engine, e2: Engine) -> list[Area]:
    """Every start zone cut down by one walk through the list (L1078-1109), without the price tests."""
    zs = [(z, e.score(z), k) for k, e in ((1, e1), (2, e2)) for z in e.zones if not z.inverse]
    out = []
    for side in (1, -1):
        mine = [t for t in zs if t[0].side == side and t[1] >= MIN_SCORE - EPS]
        if len({t[2] for t in mine}) < 2:
            continue
        for t in mine:
            z, best, k = t
            top, bot, members = z.top, z.bot, [(z, k)]
            for u in mine:
                if u is t:
                    continue
                q = u[0]
                hi, lo = min(top, q.top), max(bot, q.bot)
                if hi > lo and hi - lo >= min(top - bot, q.top - q.bot) * MIN_OVERLAP - EPS:
                    top, bot, best = hi, lo, max(best, u[1])
                    members.append((q, u[2]))
            if len({m[1] for m in members}) == 2:
                out.append((z, Area(top, bot, side, best, len({m[0].ob for m in members}) == 2, members)))
    order = {id(t[0]): i for i, t in enumerate(zs)}
    return [a for _, a in sorted(out, key=lambda p: order[id(p[0])])]  # both sides back in list order: ties


def pick(cands: list[tuple[float, Area]], tol: float) -> list[tuple[float, Area]]:
    """Highest score first, nothing overlapping or closer than tol to one already taken (L1048-1063)."""
    res: list[tuple[float, Area]] = []
    left = list(cands)
    while left and len(res) < MAX_CONF:
        b = 0
        for i, (s, _) in enumerate(left):
            if s > left[b][0] + EPS:
                b = i
        s, a = left.pop(b)
        if all(min(o.top, a.top) + tol <= max(o.bot, a.bot) + EPS for _, o in res):
            res.append((s, a))
    return res


def _blocks(df: pd.DataFrame, tf: str) -> tuple[np.ndarray, list]:
    """Block number of every 1m bar (the first, partial block is 0) and lists o, h, l, c per block, in ticks."""
    if tf == "1h":
        key = pd.DatetimeIndex(df["ts"]).as_unit("ns").asi8 // 3_600_000_000_000
    else:
        key = pd.factorize(df["trading_day"])[0].astype(np.int64) * 10 + df["sess_minute"].to_numpy() // 240
    start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    end = np.r_[start[1:], len(key)] - 1
    gid = np.repeat(np.arange(len(start)), end - start + 1)
    o, h, l, c = (to_ticks(df[k]) for k in ("open", "high", "low", "close"))
    return gid, [o[start].tolist(), np.maximum.reduceat(h, start).tolist(), np.minimum.reduceat(l, start).tolist(),
                 c[end].tolist()]


def _owner_htf(df: pd.DataFrame, tf: str, gid: np.ndarray, closes_at: np.ndarray) -> list:
    """Owner swing high and low (price, block number) as known at the 1m bars closes_at, one row per closed block."""
    st = swing_state(df, tf)
    first_ts = pd.DatetimeIndex(df["ts"])[np.flatnonzero(np.r_[True, gid[1:] != gid[:-1]])]
    cols = []
    for k in ("sh", "sl"):
        cols.append(_ticks_or_none(st[f"{tf}_{k}"].to_numpy()[closes_at]))
        cols.append(first_ts.get_indexer(pd.DatetimeIndex(st[f"{tf}_{k}_ts"].iloc[closes_at])))
    return list(zip(*(c.tolist() for c in cols), strict=True))


def _owner_pools(df: pd.DataFrame, cd: pd.DataFrame) -> tuple:
    st, at = swing_state(df, "5m"), cd["avail"].to_numpy()
    out = []
    for k in ("sh", "sl"):
        bar = pd.DatetimeIndex(cd["ts"]).get_indexer(pd.DatetimeIndex(st[f"5m_{k}_ts"].iloc[at]))
        new = bar > np.maximum.accumulate(np.r_[-1, bar[:-1]])
        out += [np.where(new, _ticks_or_none(st[f"5m_{k}"].to_numpy()[at]), NONE), np.where(new, bar, -1)]
    return tuple(out)


def replay(df: pd.DataFrame, swings: str = "script") -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Walk every 5m candle. Returns (candles, events, lists).
    events: the script's own event (rule 7), columns liq, bar, side, top, bot, score.
    lists: the areas an order could use after candle `bar`: liq, bar, rank (place in the list), side, top, bot, score,
    fresh (near-edge zones never touched), start (first 1m bar used by any contributing zone), n1, n2 (1h and 4h
    zones taking part)."""
    if swings not in SWINGS:
        raise ValueError(f"swings must be one of {SWINGS}, got {swings!r}")
    if "trading_day" not in df:
        df = add_session(df)
    cd = tf_candles(df, "5m")
    cd = cd[cd["avail"] < len(df)].reset_index(drop=True)
    first, last = cd["first"].to_numpy(), cd["last"].to_numpy()
    high, low, close = (to_ticks(cd[k]).tolist() for k in ("high", "low", "close"))
    atr5 = np.nan_to_num(atr_rma(cd["high"], cd["low"], cd["close"], ATR_LEN).to_numpy() * 100.0).tolist()

    engines, blocks, starts = [], [], []
    for tf in ("1h", "4h"):
        gid, ohlc = _blocks(df, tf)
        b = gid[first]
        sw = None
        if swings == "owner":
            closer = np.flatnonzero(np.r_[False, b[1:] != b[:-1]])  # the candles that close blocks 0, 1, 2 ...
            sw = _owner_htf(df, tf, gid, last[closer])
        engines.append(Engine(ohlc[0], ohlc[1], ohlc[2], ohlc[3], sw))
        blocks.append(b.tolist())
        starts.append(np.flatnonzero(np.r_[True, gid[1:] != gid[:-1]]).tolist())
    e1, e2 = engines

    pool_new = pivots(to_ticks(cd["high"]), to_ticks(cd["low"]), POOL_LEN) if swings == "script" \
        else _owner_pools(df, cd)
    hp, hb, lp, lb = (x.tolist() for x in pool_new)
    monday = pd.DatetimeIndex(df["trading_day"])
    week = (monday - pd.to_timedelta(monday.day_of_week, unit="D")).as_unit("ns").asi8
    keys = []
    for name, g in (("day", pd.factorize(df["trading_day"])[0]), ("week", week)):
        gid, hi, lo = (x[first] for x in _previous(df, g))
        keys.append((name, np.r_[True, gid[1:] != gid[:-1]].tolist(), hi.tolist(), lo.tolist()))
    lon = pd.DatetimeIndex(cd["ts"]).floor("5min").tz_convert("Europe/London")
    minute = (lon.hour * 60 + lon.minute).tolist()

    liquid = Liquidity()
    lists: dict[str, list] = {k: [] for k in LIQ}
    events: list[tuple] = []
    rows: list[tuple] = []
    areas: list[Area] = []
    live: list[list | None] = [None, None]
    for i in range(len(cd)):
        h, l, c = high[i], low[i], close[i]  # noqa: E741
        dirty = False
        for j, e in enumerate(engines):
            b = blocks[j][i]
            if b and b != blocks[j][i - 1]:
                if b > 1:
                    e.close_candle()
                    dirty = True
                live[j] = [h, l]
            elif now := live[j]:
                live[j] = [max(now[0], h), min(now[1], l)]
            dirty |= e.touch(h, l)

        for price, bar, side in ((hp[i], hb[i], 1), (lp[i], lb[i], -1)):
            if price != NONE:
                liquid.add(price, side, bar, atr5[i] * EQUAL_TOL)
        for name, new, hi, lo in keys:
            if new[i] and hi[i] != NONE:
                liquid.set_key(name, hi[i], lo[i], i)
        for name, (a, z) in (("asia", ASIA), ("london", LONDON)):
            liquid.session(name, a <= minute[i] < z, i, h, l)
        liquid.update(i, h, l, c)

        if i >= WARMUP:
            for k in LIQ:
                for s, a in lists[k]:
                    if (l <= a.top < low[i - 1]) if a.side > 0 else (h >= a.bot > high[i - 1]):
                        events.append((k, i, a.side, a.top, a.bot, s))
                        break

        if dirty:
            areas = overlaps(e1, e2)
        seen = [v for v in (e1.view, e2.view, *live) if v and v[0] is not None]
        hi, lo = max([h] + [v[0] for v in seen]), min([l] + [v[1] for v in seen])
        ok = [a for a in areas if (c >= a.bot if a.side > 0 else c <= a.top) and a.bot < hi and a.top > lo]
        tol = (e1.atr or 0.0) * CONF_TOL
        base = [a.best * 0.6 + 2.0 + a.mixed for a in ok]
        liq = [liquid.near(a.side, a.top, a.bot, tol) for a in ok]
        lists = {"liq": pick([(s + q, a) for s, q, a in zip(base, liq, ok, strict=True)], tol),
                 "noliq": pick(list(zip(base, ok, strict=True)), tol)}
        for k in LIQ:
            for r, (s, a) in enumerate(lists[k]):
                if (l > a.top) if a.side > 0 else (h < a.bot):
                    edge = [z for z, _ in a.members if (z.top == a.top if a.side > 0 else z.bot == a.bot)]
                    rows.append((k, i, r, a.side, a.top, a.bot, s, all(z.touches == 0 for z in edge),
                                 min(starts[j - 1][z.start] for z, j in a.members),
                                 sum(j == 1 for _, j in a.members), sum(j == 2 for _, j in a.members)))
    return (cd, pd.DataFrame(events, columns=["liq", "bar", "side", "top", "bot", "score"]),
            pd.DataFrame(rows, columns=["liq", "bar", "rank", "side", "top", "bot", "score", "fresh", "start", "n1",
                                        "n2"]))


def allowed(df: pd.DataFrame, cd: pd.DataFrame, lists: pd.DataFrame) -> pd.DataFrame:
    """Add `same_contract`; an area may get an order when fresh and same_contract."""
    sym = df["raw_symbol"].to_numpy()
    run = np.cumsum(np.r_[0, sym[1:] != sym[:-1]])
    out = lists.copy()
    out["same_contract"] = run[out["start"].to_numpy()] == run[cd["last"].to_numpy()[out["bar"].to_numpy()]]
    return out


def entries(df: pd.DataFrame, cd: pd.DataFrame, lists: pd.DataFrame, orders: str) -> pd.DataFrame:
    """First 1m bar that reaches a resting order, per 5m candle. lists: one liquidity setting, allowed areas only.
    Adds minute (1m bar index) and both (1 when orders of both sides are reached in that minute)."""
    if orders not in ORDERS:
        raise ValueError(f"orders must be one of {ORDERS}, got {orders!r}")
    lists = lists.sort_values(["bar", "rank"])
    if orders == "best":
        lists = lists.drop_duplicates("bar")
    lists = lists[lists["bar"] + 1 < len(cd)]
    high, low = to_ticks(df["high"]), to_ticks(df["low"])
    sym = df["raw_symbol"].to_numpy()
    run = np.cumsum(np.r_[0, sym[1:] != sym[:-1]])
    day, sess = pd.factorize(df["trading_day"])[0], df["sess_minute"].to_numpy()
    avail, last = cd["avail"].to_numpy(), cd["last"].to_numpy()
    bar, side, top, bot = (lists[k].to_numpy() for k in ("bar", "side", "top", "bot"))
    home, begin, stop = last[bar], avail[bar] + 1, avail[bar + 1]
    never = len(df)
    hit = np.full(len(lists), never)
    for k in range(int((stop - begin).max(initial=-1)) + 1):
        m = np.minimum(begin + k, stop)
        ok = (begin + k <= stop) & (day[m] == day[home]) & (run[m] == run[home]) & (sess[m] < FLAT)
        reached = np.where(side > 0, low[m] <= top, high[m] >= bot)
        hit = np.where((hit == never) & ok & reached, m, hit)
    out = lists.assign(minute=hit, edge=np.where(side > 0, -top, bot))[hit < never]
    out = out[out["minute"] == out.groupby("bar")["minute"].transform("min")]
    out = out.sort_values(["bar", "side", "edge"], ascending=[True, False, True]).drop_duplicates(["bar", "side"])
    out["both"] = (out.groupby("bar")["side"].transform("size") > 1).astype(int)
    return out.drop(columns="edge").reset_index(drop=True)

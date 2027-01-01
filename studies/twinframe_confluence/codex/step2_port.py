"""Independent TwinFrame event and limit-entry replay. Run from the repository root."""

import argparse
import csv
import resource
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from cltester.data import add_session, load_bars, to_ticks
from cltester.indicators import atr_rma, tf_candles
from cltester.swings import swing_state

OUT = Path(__file__).resolve().parent
START, END = "2010-06-01", "2018-01-01"
EPS = 1e-9
SIDES = (1, -1)
LIQ = ("liq", "noliq")
ORDERS = ("all", "best")


@dataclass(slots=True)
class Candle:
    o: int
    h: int
    l: int
    c: int
    contract: int

    def extreme(self, side):
        return self.l if side == 1 else -self.h

    def level(self, side):
        return self.h if side == 1 else -self.l


@dataclass(slots=True)
class Zone:
    top: int
    bot: int
    side: int
    kind: str
    source: int
    contract: int
    impulse: float
    confirmed: bool = True
    touches: int = 0
    last_hit: int = -10
    inverted_source: int = -1

    def score(self, count, trend):
        impulse = min(1., max(0., (self.impulse - 0.5) / 1.5)) * 4
        age = max(0., 1 - (count - self.source) / 150)
        return max(0., impulse + max(0, 3 - self.touches)
                   + 1 + self.side * trend + age - (not self.confirmed))


class Panel:
    def __init__(self):
        self.live = None
        self.count = 0
        self.atr = 0.
        self.trend = 0
        self.bars = []
        self.zones = []
        self.swings = [(-1, 0), (-1, 0)]
        self.newest = [-1, -1]
        self.unbroken = [set(), set()]
        self.closed_hi = None
        self.closed_lo = None

    def add(self, zone):
        for i in range(len(self.zones) - 1, -1, -1):
            old = self.zones[i]
            if (old.side, old.kind) != (zone.side, zone.kind):
                continue
            same_source = (old.inverted_source == zone.inverted_source if zone.kind == "inverse"
                           else old.source == zone.source)
            if same_source:
                old.confirmed |= zone.confirmed
                return
            overlap = min(old.top, zone.top) - max(old.bot, zone.bot)
            heights = (old.top - old.bot, zone.top - zone.bot)
            reference = min(heights) if zone.kind == "block" else max(heights)
            if overlap > 0 and overlap + EPS >= 0.7 * reference:
                if zone.confirmed and not old.confirmed:
                    zone.touches = max(zone.touches, old.touches)
                    zone.last_hit = old.last_hit
                self.zones.pop(i)
        self.zones.append(zone)
        if len(self.zones) > 80:
            self.zones.pop(0)

    def block(self, side, source, first, low, high, impulse, confirmed):
        top, bot = (high, low) if side == 1 else (-low, -high)
        self.add(Zone(top, bot, side, "block", self.count - len(self.bars) + 1 + source,
                      self.bars[first].contract, impulse, confirmed))

    def early(self, c, atr):
        bars = self.bars
        last = len(bars) - 1
        if last < 3 or c.c == c.o or atr <= EPS:
            return
        side = 1 if c.c > c.o else -1
        source = next((i for i in range(last - 1, last - 4, -1)
                       if side * (bars[i].c - bars[i].o) < 0), 0)
        if source == 0:
            return
        edge = bars[source].level(side)
        if side * c.c <= edge or any(side * b.c > edge for b in bars[source + 1:last]):
            return
        low = min(b.extreme(side) for b in bars[source:])
        first = max(0, source - 10)
        distance = side * c.c - low
        if (0 < edge - low <= 1.5 * atr + EPS and distance + EPS >= 0.5 * atr
                and low < min(b.extreme(side) for b in bars[first:source])):
            self.block(side, source, first, low, edge, distance / atr, False)

    def bos(self, side, pivot, c, atr):
        self.trend = side
        for zone in self.zones:
            if zone.side == side and zone.kind == "block" and zone.source >= pivot:
                zone.confirmed = True
        if atr <= EPS:
            return
        bars = self.bars
        last = len(bars) - 1
        first = max(0, last - (self.count - pivot))
        origin = min(range(last, first - 1, -1), key=lambda i: bars[i].extreme(side))
        source = next((i for i in range(origin, max(-1, origin - 6), -1)
                       if side * (bars[i].c - bars[i].o) < 0), origin)
        low = min(bars[source].extreme(side), bars[origin].extreme(side))
        high = bars[source].level(side)
        body = max(side * (b.c - b.o) for b in bars[origin:])
        if (source < last and side * c.c > high and 0 < high - low <= 1.5 * atr + EPS
                and body + EPS >= 0.7 * atr):
            self.block(side, source, min(first, source), low, high, body / atr, True)

    def close(self, owner):
        c = self.live
        bars = self.bars
        tr = max(c.h - c.l, abs(c.h - bars[-1].c), abs(c.l - bars[-1].c)) if bars else c.h - c.l
        atr = self.atr if bars else tr
        self.count += 1
        self.atr += (tr - self.atr) / min(14, self.count)
        bars.append(c)
        if len(bars) > 120:
            bars.pop(0)
        self.closed_hi = max(b.h for b in bars[-29:])
        self.closed_lo = min(b.l for b in bars[-29:])

        inversions = []
        survivors = []
        for z in self.zones:
            used = c.c < z.bot if z.side == 1 else c.c > z.top
            if used and z.kind == "gap":
                impulse = abs(c.c - c.o) / atr if atr > EPS else 0.
                inversions.append(Zone(z.top, z.bot, -z.side, "inverse", self.count,
                                       c.contract, impulse, inverted_source=z.source))
            if not used and self.count - z.source <= 150:
                survivors.append(z)
        self.zones = survivors
        for zone in inversions:
            self.add(zone)
        if len(bars) >= 3 and atr > EPS:
            a, middle, _ = bars[-3:]
            impulse = abs(middle.c - middle.o) / atr
            for side in SIDES:
                low, high = a.level(side), c.extreme(side)
                if high > low and high - low + EPS >= 0.1 * atr:
                    top, bot = (high, low) if side == 1 else (-low, -high)
                    self.add(Zone(top, bot, side, "gap", self.count - 1, a.contract, impulse))

        if owner is None:
            if len(bars) >= 7:
                tail = bars[-7:]
                for j, side in enumerate(SIDES):
                    levels = [b.level(side) for b in tail]
                    if pivot(levels, 3):
                        self.swings[j] = (self.count - 3, side * levels[3])
                        self.unbroken[j] = {self.count - 3}
        else:
            for j, (number, price) in enumerate(owner):
                self.swings[j] = (number, price)
                if number > self.newest[j]:
                    self.newest[j] = number
                    self.unbroken[j].add(number)

        self.early(c, atr)
        for j, side in enumerate(SIDES):
            number, price = self.swings[j]
            if number in self.unbroken[j] and side * (c.c - price) > 0:
                self.unbroken[j].remove(number)
                self.bos(side, number, c, atr)

    def update(self, c, changed, owner):
        if changed:
            if self.live is not None:
                self.close(owner)
            self.live = replace(c)
        elif self.live is not None:
            self.live.h = max(self.live.h, c.h)
            self.live.l = min(self.live.l, c.l)
            self.live.c = c.c
        dirty = changed
        for z in self.zones:
            hit = c.l <= z.top if z.side == 1 else c.h >= z.bot
            if hit:
                if self.count - z.last_hit > 1:
                    z.touches += 1
                    dirty = True
                z.last_hit = self.count
        return dirty

    def view(self, c):
        live = self.live or c
        if self.closed_hi is None:
            return live.h, live.l
        return max(live.h, self.closed_hi), min(live.l, self.closed_lo)


def pivot(levels, n):
    price = levels[n]
    return price >= max(levels[:n]) and price > max(levels[n + 1:])


@dataclass(slots=True)
class Pool:
    side: int
    price: int
    born: int
    pierced: int = -1
    state: int = 0

    def update(self, i, c):
        if self.state:
            return
        if self.pierced == -1 and c.level(self.side) > self.side * self.price:
            self.pierced = i
        if self.pierced != -1:
            if self.side * (c.c - self.price) <= 0:
                self.state = 1
            elif i > self.pierced:
                self.state = 2


class Liquidity:
    def __init__(self):
        self.pools = []
        self.keys = {}
        self.ranges = {}
        self.newest = [-1, -1]

    def add(self, i, side, price, tol):
        for p in reversed(self.pools):
            if p.side == side and p.pierced == -1 and abs(p.price - price) <= tol + EPS:
                p.price = side * max(side * p.price, side * price)
                return
        self.pools.append(Pool(side, price, i))
        if len(self.pools) > 120:
            self.pools.pop(0)

    def range(self, i, c, slot, group):
        previous, high, low = self.ranges.get(slot, (None, 0, 0))
        if previous != group and previous is not None:
            self.keys[slot] = (Pool(1, high, i), Pool(-1, low, i))
        if group is not None:
            if previous == group:
                high, low = max(high, c.h), min(low, c.l)
            else:
                high, low = c.h, c.l
        self.ranges[slot] = group, high, low

    def update(self, i, c, candles, atr, day, week, london, owner):
        for j, side in enumerate(SIDES):
            if owner is not None:
                number, price = owner[j]
                if number > self.newest[j]:
                    self.newest[j] = number
                    self.add(number, side, price, atr * 0.15)
            elif i >= 16:
                levels = [b.level(side) for b in candles[i - 16:i + 1]]
                if pivot(levels, 8):
                    self.add(i - 8, side, side * levels[8], atr * 0.15)
        self.range(i, c, "day", day)
        self.range(i, c, "week", week)
        self.range(i, c, "asia", True if london < 480 else None)
        self.range(i, c, "london", True if 480 <= london < 780 else None)
        alive = []
        for p in self.pools:
            p.update(i, c)
            if p.state != 2 and i - p.born <= 1000:
                alive.append(p)
        self.pools = alive
        for pair in self.keys.values():
            for p in pair:
                p.update(i, c)

    def prices(self):
        prices = {1: [], -1: []}
        for p in self.pools:
            if p.state == 0:
                prices[p.side].append(p.price)
        for pair in self.keys.values():
            for p in pair:
                if p.state == 0:
                    prices[p.side].append(p.price)
        for levels in prices.values():
            levels.sort()
        return prices


@dataclass(slots=True)
class Area:
    top: int
    bot: int
    side: int
    score: float
    start: Zone
    parts: tuple

    def reached(self, high, low):
        return low <= self.top if self.side == 1 else high >= self.bot

    def row(self, index):
        return index, self.side, self.top, self.bot, f"{self.score:.4f}"


def overlaps(panels):
    # Scores and intersections change at block boundaries or when a touch counts.
    zones = []
    for tf, panel in enumerate(panels):
        for z in panel.zones:
            if z.kind != "inverse":
                score = z.score(panel.count, panel.trend)
                if score + EPS >= 4:
                    zones.append((z, tf, score))
    areas = []
    for z, tf, score in zones:
        top, bot = z.top, z.bot
        parts = [z]
        both = mixed = False
        for q, other_tf, other_score in zones:
            if q is z or q.side != z.side:
                continue
            hi, lo = min(top, q.top), max(bot, q.bot)
            if hi > lo and hi - lo + EPS >= 0.2 * min(top - bot, q.top - q.bot):
                top, bot = hi, lo
                score = max(score, other_score)
                both |= other_tf != tf
                mixed |= q.kind != z.kind
                parts.append(q)
        if both:
            areas.append(Area(top, bot, z.side, 0.6 * score + 2 + mixed, z, tuple(parts)))
    return areas


def lists(areas, panels, c, liquidity):
    if not areas:
        return [], []
    views = [p.view(c) for p in panels]
    hi, lo = max(v[0] for v in views), min(v[1] for v in views)
    tol = panels[0].atr * 0.25
    plain = []
    boosted = []
    for a in areas:
        z = a.start
        if not (z.bot < hi and z.top > lo and a.bot < hi and a.top > lo):
            continue
        if (a.side == 1 and c.c < max(z.bot, a.bot)) or (a.side == -1 and c.c > min(z.top, a.top)):
            continue
        plain.append(a)
        levels = liquidity[-a.side]
        i = bisect_left(levels, a.bot - tol - EPS)
        boosted.append(replace(a, score=a.score + 1) if i < len(levels) and levels[i] <= a.top + tol + EPS else a)

    def choose(candidates):
        selected = []
        while candidates and len(selected) < 3:
            best = 0
            for j in range(1, len(candidates)):
                if candidates[j].score > candidates[best].score + EPS:
                    best = j
            a = candidates.pop(best)
            if all(min(a.top, b.top) + tol <= max(a.bot, b.bot) + EPS for b in selected):
                selected.append(a)
        return selected

    return choose(boosted), choose(plain)


def allowed(areas, c, contract, counts):
    eligible = []
    near = contract_ok = 0
    for a in areas:
        if a.reached(c.h, c.l):
            continue
        near += 1
        if any(z.contract != contract for z in a.parts):
            counts["contract_all"] += 1
            continue
        contract_ok += 1
        if any(z.touches for z in a.parts if (z.top == a.top if a.side == 1 else z.bot == a.bot)):
            counts["touch_all"] += 1
            continue
        eligible.append(a)
    counts["near"] += near
    counts["allowed"] += len(eligible)
    counts["near_best"] += bool(near)
    counts["contract_best"] += bool(near and not contract_ok)
    counts["touch_best"] += bool(contract_ok and not eligible)
    counts["allowed_best"] += bool(eligible)
    return eligible


def fill(orders, start, end, day, symbol, days, symbols, clock, high, low):
    for i in range(start + 1, end + 1):
        if days[i] != day or symbols[i] != symbol or clock[i] >= 1330:
            break
        hits = [a for a in orders if a.reached(high[i], low[i])]
        if hits:
            long = max((a for a in hits if a.side == 1), key=lambda a: a.top, default=None)
            short = min((a for a in hits if a.side == -1), key=lambda a: a.bot, default=None)
            both = int(long is not None and short is not None)
            return [a.row(i) + (both,) for a in (long, short) if a is not None]
    return []


def prepare(df):
    chart = tf_candles(df, "5m")
    avails = chart.avail.to_list()
    lasts = chart["last"].to_numpy()
    firsts = chart["first"].to_numpy()
    stamps = pd.DatetimeIndex(df.ts)
    minute = stamps.as_unit("ns").asi8 // 60_000_000_000
    date = pd.DatetimeIndex(df.trading_day).as_unit("ns").asi8 // 86_400_000_000_000
    contract = np.r_[0, np.cumsum(df.raw_symbol.to_numpy()[1:] != df.raw_symbol.to_numpy()[:-1])]
    groups = (minute // 60, date * 10 + df.sess_minute.to_numpy() // 240, minute // 5)
    starts = [np.r_[False, g[firsts[1:]] != g[firsts[:-1]]] for g in groups[:2]]
    owner = []
    for tf, group, samples in zip(("1h", "4h", "5m"), groups, (lasts, lasts, avails), strict=True):
        state = swing_state(df, tf).iloc[samples]
        sides = []
        for key in ("sh", "sl"):
            ts = pd.DatetimeIndex(state[f"{tf}_{key}_ts"])
            found = ts.notna()
            loc = np.searchsorted(minute, ts.as_unit("ns").asi8 // 60_000_000_000)
            numbers = np.searchsorted(np.unique(group[firsts]), group[np.where(found, loc, 0)], side="left")
            prices = to_ticks(state[f"{tf}_{key}"].fillna(0))
            sides.append(zip(np.where(found, numbers, -1).tolist(), prices.tolist(), strict=True))
        owner.append(list(zip(*sides, strict=True)))
    candles = [Candle(*row) for row in zip(
        *(to_ticks(chart[k]).tolist() for k in ("open", "high", "low", "close")),
        contract[firsts].tolist(), strict=True)]
    columns = [[getattr(c, k) for c in candles] for k in ("h", "l", "c")]
    atr = atr_rma(*columns, 14).fillna(0.).to_list()
    london = pd.DatetimeIndex(chart.ts).tz_convert("Europe/London")
    return (chart, avails, lasts.tolist(), candles, atr, starts, owner,
            date[firsts].tolist(), ((date[firsts] + 3) // 7).tolist(),
            (london.hour * 60 + london.minute).tolist(), date.tolist(), contract.tolist(),
            df.sess_minute.to_list(), to_ticks(df.high).tolist(), to_ticks(df.low).tolist())


def replay(df):
    (chart, avails, lasts, candles, atr, starts, owner, chart_day, week, london,
     days, contracts, clock, highs, lows) = prepare(df)
    events, entries = [], []
    removed = {}
    for swings in ("script", "owner"):
        panels = (Panel(), Panel())
        liquidity = Liquidity()
        areas = []
        previous = ([], [])
        counts = [Counter(), Counter()]
        for i, c in enumerate(candles):
            if i >= 50:
                for liq, chosen in zip(LIQ, previous, strict=True):
                    for a in chosen:
                        prev = candles[i - 1]
                        if a.reached(c.h, c.l) and not a.reached(prev.h, prev.l):
                            events.append((swings, liq, *a.row(i), avails[i]))
                            break

            dirty = False
            for j, panel in enumerate(panels):
                points = owner[j][i] if swings == "owner" else None
                dirty |= panel.update(c, starts[j][i], points)
            if dirty:
                areas = overlaps(panels)
            points = owner[2][i] if swings == "owner" else None
            liquidity.update(i, c, candles, atr[i], chart_day[i], week[i], london[i], points)
            previous = lists(areas, panels, c, liquidity.prices() if areas else None)
            avail = avails[i]
            end = avails[i + 1] if i + 1 < len(avails) else len(df) - 1
            for liq, chosen, audit in zip(LIQ, previous, counts, strict=True):
                if not chosen:
                    continue
                active = allowed(chosen, c, contracts[lasts[i]], audit)
                if active and avail < end:
                    for order, working in zip(ORDERS, (active, active[:1]), strict=True):
                        for row in fill(working, avail, end, chart_day[i], contracts[lasts[i]],
                                        days, contracts, clock, highs, lows):
                            entries.append((swings, liq, order, *row))
        removed.update(zip(((swings, liq) for liq in LIQ), counts, strict=True))

    events = [(sw, liq, chart.ts.iloc[i].strftime("%Y-%m-%d %H:%M"), side, top, bot, score, avail)
              for sw, liq, i, side, top, bot, score, avail in events]
    entries = [(sw, liq, order, df.ts.iloc[i].strftime("%Y-%m-%d %H:%M"), side, top, bot, score, both, i)
               for sw, liq, order, i, side, top, bot, score, both in entries]
    return sorted(events), sorted(entries), removed


def prefix_checks(df, result):
    events, entries, _ = result
    days = df.trading_day.to_numpy()
    contracts = df.raw_symbol.to_numpy()
    roll = np.flatnonzero(contracts[1:] != contracts[:-1]) + 1
    reopen = np.flatnonzero(days[1:] != days[:-1]) + 1
    first_fill = min(row[-1] for row in entries)
    second_month = np.searchsorted(pd.DatetimeIndex(df.ts), pd.Timestamp("2010-07-01", tz="UTC"))
    cuts = sorted({first_fill, first_fill + 1, int(roll[0]), int(roll[0]) + 1,
                   int(reopen[10]), int(reopen[10]) + 1, int(second_month) + 2, len(df) - 2})
    checks = []
    for n in cuts:
        prefix = replay(df.iloc[:n])
        expected = [[row for row in rows if row[-1] < n] for rows in (events, entries)]
        assert prefix[0] == expected[0], ("event prefix", n)
        assert prefix[1] == expected[1], ("entry prefix", n)
        stamp = df.ts.iloc[n - 1].strftime("%Y-%m-%d %H:%M")
        checks.append((stamp, len(prefix[0]), len(prefix[1])))
    return checks


def report(events, entries, removed, checks, df):
    def table(columns, rows):
        return ("| " + " | ".join(columns) + " |\n"
                + "| " + " | ".join("---" for _ in columns) + " |\n"
                + "".join("| " + " | ".join(map(str, row)) + " |\n" for row in rows))

    def yearly(rows, versions):
        width = len(versions[0])
        counts = Counter((*r[:width], r[width][:4]) for r in rows)
        years = [str(year) for year in range(2010, 2018)]
        totals = [[counts[(*version, year)] for year in years] for version in versions]
        return table(["Version", *years, "Total"],
                     [("/".join(v), *row, sum(row)) for v, row in zip(versions, totals, strict=True)])

    text = """# TwinFrame Step 2

## Pine and README

- Rule 1 and Port notes specify the live replay and CL block alignment. Pine uses TradingView timeframe changes. Rule 8 calls for rebuilding after each closed 5m candle, while the chart source rebuilds only under `barstate.islast` (L1581–1582).
- Rule 2 describes early blocks at the start of history. Pine requires at least three prior candles and also requires a prior candle before the selected source (L580–602). The first ATR fallback for zone work is the first true range (L686–698). Under the defaults no zone can form on that first close.
- Rule 3 groups by side and kind. Pine additionally separates inversions and compares their original source identity for duplicates. Inversions can replace one another at the gap overlap threshold. The inherit-on-replacement condition in Pine is any confirmed zone replacing an unconfirmed one, which only affects blocks under these defaults (L495–520).
- Rule 6 describes age from a pool's pivot. The native Pine code stores confirmation index minus eight. This equals the pivot index for script swings. Owner pools use the actual owner pivot index, which can have a different confirmation lag. Day and week ranges follow the specified local trading-day aggregation in place of TradingView's requested series.
- Rules 4, 5 and 7 agree with the Pine event logic under the defaults. Body-close gap mitigation leaves the intrabar FVG removal branches inactive. The score uses the closing HTF count and trend. The view tests in Rule 8 require strict interior intersection, as in Pine.

## Replay choices

- Event timestamps are the 5m opens returned by `tf_candles` (the first observed minute in sparse buckets). Counts use UTC timestamp years. Asia and London range transitions follow Pine's observed 5m session-membership changes using London local time.
- Owner swings use the per-side highest previously observed candle number to admit a new swing. An older observed level keeps its break status if it returns. An older level first seen below that watermark receives no new break or pool.
- In `all`, each renewal records the first eligible 1m hit. When several orders of one side are hit, the highest buy limit or lowest sell limit wins. A simultaneous opposite hit records both sides. `best` selects from the eligible list before looking for a hit.
- Order removals count 5m placement opportunities after the near-edge test, before minute lifetimes or fills. Contract is applied first. The first-touch column counts additional removals. For `best`, a filter removes the order opportunity only when every remaining candidate fails it. The next eligible zone can otherwise take its place.

## Events

"""
    versions = sorted(removed)
    text += yearly(events, versions)
    text += "\n## Entries\n\n"
    text += yearly(entries, [(*v, order) for v in versions for order in ORDERS])
    text += "\n## Order removals\n\n"
    text += table(["Version", "Near-edge pass", "Contract removed", "First touch removed", "Allowed"],
                  [("/".join((*v, order)), c["near" if order == "all" else "near_best"],
                    c[f"contract_{order}"], c[f"touch_{order}"], c["allowed" if order == "all" else "allowed_best"])
                   for v in versions for c in (removed[v],) for order in ORDERS])
    text += "\n## Look-ahead tests\n\n"
    text += (f"Replayed each prefix from the start and compared every output field through the cut. "
             f"Events were included only when their 5m candle was available by that minute. "
             f"The full replay used {len(df):,} minute bars through {df.ts.iloc[-1]:%Y-%m-%d %H:%M} UTC.\n\n")
    text += table(["Last minute (UTC)", "Matching events", "Matching entries"], checks)
    (OUT / "step2_notes.md").write_text(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="test the first three months without writing output")
    args = parser.parse_args()
    df = add_session(load_bars(START, "2010-09-01" if args.smoke else END))
    df = df.loc[df.trading_day < pd.Timestamp(END)].reset_index(drop=True)
    assert df.ts.is_monotonic_increasing and df.ts.is_unique
    result = replay(df)
    print(f"Replay complete: {len(df):,} bars, {len(result[0]):,} events, {len(result[1]):,} entries", flush=True)
    checks = prefix_checks(df, result)
    print(f"Prefix checks: {checks}", flush=True)
    print(f"Peak RSS: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MiB", flush=True)
    if args.smoke:
        return
    for filename, rows, header in (
        ("events_codex.csv", result[0], "swings liq ts side top bot score"),
        ("entries_codex.csv", result[1], "swings liq orders ts side top bot score both"),
    ):
        with (OUT / filename).open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header.split())
            writer.writerows(row[:-1] for row in rows)
    report(*result, checks, df)


if __name__ == "__main__":
    main()

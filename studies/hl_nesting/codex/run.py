"""Frozen high/low nesting study. See plan.md."""
import argparse
import math
import csv
from pathlib import Path

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks
from cltester.swings import build_candles

PAIRS = (("4h", "1h", 240, 60), ("1h", "15m", 60, 15),
         ("15m", "5m", 15, 5), ("5m", "1m", 5, 1))
RULES = ("New record", "Low before high", "Failed extension", "Inside compression")
ROOT = Path(__file__).resolve().parent
NODES, WEIGHTS = np.polynomial.legendre.leggauss(64)


def directions(high, low, child, stage, slots):
    offsets = np.arange(slots)
    indices = child[:, None] - offsets
    included = offsets < stage[:, None]
    highs = np.where(included, high[indices], np.iinfo(np.int32).min)
    lows = np.where(included, low[indices], np.iinfo(np.int32).max)
    prior_high = highs[:, 1:].max(axis=1)
    prior_low = lows[:, 1:].min(axis=1)
    up = highs[:, 0] > prior_high
    down = lows[:, 0] < prior_low
    record = up.astype(np.int8) - down
    # Windows run backwards. The rightmost tied maximum/minimum is the first in time.
    order = np.sign(highs[:, ::-1].argmax(axis=1) - lows[:, ::-1].argmin(axis=1))
    prior_up = highs[:, 1] > highs[:, 2:].max(axis=1)
    prior_down = lows[:, 1] < lows[:, 2:].min(axis=1)
    up_now = highs[:, 0] > highs[:, 1]
    down_now = lows[:, 0] < lows[:, 1]
    failed = (prior_down & ~prior_up & up_now & ~down_now).astype(np.int8)
    failed -= prior_up & ~prior_down & down_now & ~up_now
    prior_range = highs[:, 1] - lows[:, 1]
    inside = (prior_range > 0) & (2 * (highs[:, 0] - lows[:, 0]) <= prior_range) & ~up_now & ~down_now
    compression = (prior_up.astype(np.int8) - prior_down) * inside
    return record, order, failed * (stage >= 3), compression * (stage >= 3)


def windows(child, parent, minute, session, run, width, size):
    first = child.first
    avail = child.avail
    start = parent.first[np.searchsorted(parent.first, first, side="right") - 1]
    stage = (minute[first] - minute[start]) // width + 1
    base = np.searchsorted(first, start)
    regular = ((session[first] % width == 0)
               & (minute[avail] - minute[first] == width - 1)
               & (avail == child.last))
    irregular = np.r_[0, np.cumsum(~regular, dtype=np.int32)]
    eligible = ((stage >= 2) & (stage <= size // width)
                & (minute[first] - minute[start] == (stage - 1) * width)
                & (session[start] % size == 0)
                & (first[base] == start) & (run[start] == run[avail])
                & (np.arange(len(first)) - base == stage - 1)
                & (irregular[1:] == irregular[base]) & (session[avail] < 1329))
    if size == 240:
        eligible &= session[start] < 1200
    idx = np.flatnonzero(eligible).astype(np.int32)
    return idx, stage[idx].astype(np.int8)


def measures(frame, rng):
    minute = (pd.DatetimeIndex(frame["ts"]).as_unit("ns").asi8 // 60_000_000_000).astype(np.int32)
    session = frame["sess_minute"].to_numpy()
    day = pd.factorize(frame["trading_day"])[0].astype(np.int32)
    symbols = pd.factorize(frame["raw_symbol"])[0].astype(np.int32)
    changes = np.r_[True, (day[1:] != day[:-1]) | (symbols[1:] != symbols[:-1])]
    starts = np.flatnonzero(changes).astype(np.int32)
    run = np.cumsum(changes, dtype=np.int32) - 1
    end = np.r_[starts[1:] - 1, len(frame) - 1]
    days = int(day[-1]) + 1
    high, low, close = (to_ticks(frame[col]).astype(np.int32) for col in ("high", "low", "close"))
    candles = {tf: build_candles(frame, tf, include_incomplete=True)
               for tf in ("1m", "5m", "15m", "1h", "4h")}
    output = {}
    jobs = []
    for parent_name, child_name, size, width in PAIRS:
        parent = candles[parent_name]
        child = candles[child_name]
        # The last candle starts a reduceat group even when it cannot supply an entry.
        available = child.avail < len(frame)
        child.avail = np.minimum(child.avail, len(frame) - 1)
        idx, stage = windows(child, parent, minute, session, run, width, size)
        idx, stage = idx[available[idx]], stage[available[idx]]
        entry = child.avail[idx]
        groups = day[entry]
        pair = f"{parent_name}/{child_name}"
        slots = size // width
        child_high, child_low = child.h.astype(np.int32), child.l.astype(np.int32)
        signs = directions(child_high, child_low, idx, stage, slots)
        for horizon, duration in (("child", width), ("parent", size)):
            target = minute[entry] + np.minimum(duration, 1329 - session[entry])
            exit_at = np.minimum(np.searchsorted(minute, target, side="right") - 1, end[run[entry]])
            assert np.all((exit_at >= entry) & (run[exit_at] == run[entry]) & (session[exit_at] <= 1329))
            move = close[exit_at] - close[entry]
            for rule, sign in zip(RULES, signs, strict=True):
                active = sign != 0
                output[pair, rule, horizon] = (
                    np.bincount(groups[active], weights=(sign * move)[active], minlength=days),
                    np.bincount(groups[active], minlength=days),
                )
        geometry = []
        for k, (rule, sign) in enumerate(zip(RULES, signs, strict=True)):
            counts = np.bincount(groups, weights=stage >= (2 if k < 2 else 3), minlength=days)
            fired = np.bincount(groups, weights=sign != 0, minlength=days)
            output[pair, rule, "geometry"] = (fired, counts)
            geometry.append(fired)
        jobs.append((child.first, idx, stage, slots, groups, geometry))
        for probe in np.linspace(0, len(idx) - 1, min(len(idx), 8), dtype=int):
            j = idx[probe]
            first = child.first[j - int(stage[probe]) + 1]
            last = child.last[j]
            assert high[first:last + 1].max() == child_high[j - int(stage[probe]) + 1:j + 1].max()
            assert low[first:last + 1].min() == child_low[j - int(stage[probe]) + 1:j + 1].min()

    del candles
    prev = np.r_[close[0], close[:-1]]
    prev[starts] = close[starts]
    delta = close - prev
    high_offset, low_offset = high - prev, low - prev
    for _ in range(64):
        positive = rng.integers(0, 2, len(frame), dtype=np.int8).astype(bool)
        path = np.cumsum(np.where(positive, delta, -delta), dtype=np.int32)
        prior_path = path - np.where(positive, delta, -delta) - path[starts][run]
        sim_high = prior_path + np.where(positive, high_offset, -low_offset)
        sim_low = prior_path + np.where(positive, low_offset, -high_offset)
        for first, idx, stage, slots, groups, geometry in jobs:
            highs = np.maximum.reduceat(sim_high, first)
            lows = np.minimum.reduceat(sim_low, first)
            for sign, difference in zip(directions(highs, lows, idx, stage, slots), geometry, strict=True):
                difference -= np.bincount(groups, weights=sign != 0, minlength=days) / 64
    return output


def student_p(statistic, df):
    # With t = sqrt(df) * tan(theta), integrate the Student tail in angle coordinates.
    theta = math.atan(statistic / math.sqrt(df))
    half_width = (math.pi / 2 - theta) / 2
    angles = theta + half_width * (NODES + 1)
    normalizer = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(math.pi)
    return min(1.0, 2 * normalizer * half_width * np.dot(WEIGHTS, np.cos(angles) ** (df - 1)))


def summarize(chunks, scale):
    sums = np.concatenate([value for value, _ in chunks]) * scale
    counts = np.concatenate([value for _, value in chunks])
    n = counts.sum()
    g = np.count_nonzero(counts)
    mean = sums.sum() / n if n else 0.0
    se = np.linalg.norm(sums - mean * counts) / n * np.sqrt(g / (g - 1)) if g > 1 else 0.0
    p = student_p(abs(mean / se), g - 1) if se else 1.0
    years = [int(np.sign(value.sum())) for value, _ in chunks]
    return dict(n=int(n), days=g, mean=mean, se=se, p=p, years=" ".join(map(str, years)))


def self_check():
    high = np.array([10, 9, 11, 10, 12, 10, 11, 10, 10], dtype=np.int32)
    low = np.array([5, 4, 4, 5, 6, 7, 5, 4, 4], dtype=np.int32)
    idx = np.array([2, 5, 8])
    stage = np.array([3, 3, 3])
    observed = directions(high, low, idx, stage, 3)
    np.testing.assert_array_equal(observed, [[1, 0, 0], [1, 1, -1], [1, 0, 0], [0, 1, 0]])
    np.testing.assert_array_equal(directions(-low, -high, idx, stage, 3), -np.array(observed))
    assert math.isclose(student_p(1, 1), 0.5)
    assert math.isclose(student_p(math.sqrt(2), 2), 1 - 1 / math.sqrt(2))
    neutral = summarize([(np.array([1, -1]), np.array([1, 1]))], 1)
    assert math.isclose(neutral["p"], 1) and neutral["mean"] == 0 and math.isclose(neutral["se"], 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["self-check", "discovery", "confirmation"])
    split = parser.parse_args().split
    self_check()
    if split == "self-check":
        return
    path = ROOT / f"{split}.csv"
    if path.exists():
        raise FileExistsError(path)
    if split == "confirmation" and not (ROOT / "discovery.csv").exists():
        raise FileNotFoundError("Run discovery first")
    frame = load_period("dev")
    first, last = (2010, 2017) if split == "discovery" else (2017, 2022)
    rng = np.random.default_rng(29122026 + (split == "confirmation"))
    annual = []
    for year in range(first, last):
        dates = frame["trading_day"]
        begin, end = dates.searchsorted([pd.Timestamp(year, 1, 1), pd.Timestamp(year + 1, 1, 1)])
        annual.append(measures(frame.iloc[begin:end], rng))
        print(split, year, end - begin, flush=True)
    keys = list(annual[0])
    rows = [dict(pair=pair, rule=rule, horizon=horizon,
                 **summarize([year[pair, rule, horizon] for year in annual], 100 if horizon == "geometry" else 1))
            for pair, rule, horizon in keys]
    assert len(rows) == 48
    p = np.array([row["p"] for row in rows])
    rank = p.argsort()
    q = np.minimum.accumulate((p[rank] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    for i, value in zip(rank, q, strict=True):
        rows[i]["q"] = min(1, value)
    with path.open("x", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()

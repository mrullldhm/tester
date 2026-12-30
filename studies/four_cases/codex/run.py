"""Blind ordered-path study. One pass through the dev tape."""
import argparse
import csv
from dataclasses import dataclass
from math import erfc, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks

OUT = Path(__file__).resolve().parent
CHAINS = ((240, 60, 15, 5), (60, 15, 5, 1), (15, 5, 1), (5, 1))
MIRROR = np.array([0, 2, 1, 3])
CASES = np.arange(4)


def case(high, low, previous_high, previous_low):
    return (high > previous_high).astype(np.int64) + 2 * (low < previous_low)


def mirror(prices, reset):
    signs = np.random.default_rng(29122026).choice([-1, 1], len(reset))
    anchor = np.r_[prices[0, 0], prices[3, :-1]]
    anchor[reset] = prices[0, reset]
    move = (prices - anchor) * signs
    move[[1, 2]] = np.where(signs > 0, move[[1, 2]], move[[2, 1]])
    opening_gap = move[0].copy()
    close = np.cumsum(move[3])
    return move + (close - move[3]), opening_gap


@dataclass
class Frame:
    high: np.ndarray
    low: np.ndarray
    start: np.ndarray
    end: np.ndarray
    complete: np.ndarray
    code: np.ndarray


def slots(minutes):
    return 1380 // minutes


def frame(ft, day, minute, segment, prices):
    length = slots(ft)
    eligible = minute < length * ft
    bar = np.flatnonzero(eligible)
    key = day[bar] * length + minute[bar] // ft
    i = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    j = np.r_[i[1:] - 1, len(key) - 1]
    a, z, ids = bar[i], bar[j], key[i]
    size = (day[-1] + 1) * length
    high, low = np.zeros((2, size), dtype=np.int32)
    start, end = np.full((2, size), -1, dtype=np.int32)
    high[ids] = np.maximum.reduceat(prices[1, bar], i)
    low[ids] = np.minimum.reduceat(prices[2, bar], i)
    start[ids], end[ids] = a, z
    complete = np.zeros(size, dtype=bool)
    complete[ids] = ((minute[a] % ft == 0) & (minute[z] % ft == ft - 1)
                     & (segment[a] == segment[z]))
    code = np.full(size, -1, dtype=np.int8)
    valid = complete[1:] & complete[:-1] & (segment[start[1:]] == segment[end[:-1]])
    valid = np.flatnonzero(valid) + 1
    code[valid] = case(high[valid], low[valid], high[valid - 1], low[valid - 1])
    return Frame(high, low, start, end, complete, code)


def child_start(parent_ids, parent_tf, child_tf):
    day, slot = np.divmod(parent_ids, slots(parent_tf))
    return day * slots(child_tf) + slot * (parent_tf // child_tf)


def pack(main, flipped, codes):
    for code in codes:
        main = main * 4 + code
        flipped = flipped * 4 + MIRROR[code]
    return main, flipped


def samples(chain, frames, age, minute, segment):
    ft, ct = chain[:2]
    parent, child = frames[ft], frames[ct]
    parents = np.flatnonzero((parent.code[2:] >= 0) & (parent.code[1:-1] >= 0)
                             & (parent.code[:-2] >= 0)) + 2
    source = parents if age else parents - 1
    first = child_start(source, ft, ct)
    count = age or ft // ct
    child_ids = first + np.arange(count)[:, None]
    codes = [child.code[child_ids]]
    last = child_ids[-1]
    for previous_tf, tf in zip(chain[1:], chain[2:]):
        last = child_start(last, previous_tf, tf) + previous_tf // tf - 1
        codes.append(frames[tf].code[last + np.array([[-1], [0]])])
    keep = np.logical_and.reduce([(block >= 0).all(axis=0) for block in codes])
    ids = parents[keep]
    start, end = parent.start[ids], parent.end[ids]
    if age:
        bars = child_ids[:, keep]
        progress = case(child.high[bars].max(axis=0), child.low[bars].min(axis=0),
                        parent.high[ids - 1], parent.low[ids - 1])
        decision = child.end[bars[-1]]
        entry = decision + 1
        entry_ok = (minute[entry] == minute[decision] + 1) & (segment[entry] == segment[decision])
    else:
        progress = np.zeros_like(ids)
        entry = start
        entry_ok = np.ones(len(ids), dtype=bool)
    key = pack(progress, MIRROR[progress], [parent.code[ids - 2], parent.code[ids - 1]])
    keys = [key]
    for block in codes:
        key = pack(*key, block[:, keep])
        keys.append(key)
    tradable = entry_ok & (minute[end] < 1330)
    return ids, progress, parent.code[ids], keys, start, end, entry, tradable


def orient(values, flip):
    return np.where(flip[:, None], values[:, MIRROR], values)


def estimate(keys, predict, target, returns, proper, train_progress, progress):
    """Refit per stage. Store probabilities and means in the original orientation."""
    previous = []
    for state in (train_progress, progress):
        reachable = (state[:, None] & CASES) == state[:, None]
        previous.append((reachable / reachable.sum(axis=1, keepdims=True), np.zeros(len(state))))
    for depth, ((train_main, train_flip), (main, flipped)) in enumerate(zip(keys, predict)):
        unique, inverse = np.unique(np.minimum(train_main, train_flip), return_inverse=True)
        location = np.searchsorted(unique, np.minimum(main, flipped))
        location = np.minimum(location, len(unique) - 1)
        seen = unique[location] == np.minimum(main, flipped)
        assert len(unique)
        train_reflected = train_main > train_flip
        symmetric = train_main == train_flip
        y = np.where(train_reflected, MIRROR[target], target)
        counts = np.bincount(inverse, minlength=len(unique))
        cross = np.bincount(inverse * 4 + y, minlength=len(unique) * 4).reshape(-1, 4)
        tied = np.bincount((inverse * 4 + y)[symmetric], minlength=len(unique) * 4).reshape(-1, 4)
        freq = cross + 0.5 * (tied[:, MIRROR] - tied)
        use = proper & ~symmetric
        tick_sum = np.bincount(inverse[use], weights=np.where(train_reflected, -returns, returns)[use],
                               minlength=len(unique))
        tick_count = np.bincount(inverse[use], minlength=len(unique))
        output = []
        for index, rows, reflection, found in (
            (0, inverse, train_reflected, slice(None)),
            (1, location, main > flipped, seen),
        ):
            prior, mean = previous[index]
            probability = prior.copy()
            ticks = mean.copy()
            rows = rows[found]
            probability[found] = ((50 * prior[found] + orient(freq[rows], reflection[found]))
                                  / (50 + counts[rows, None]))
            ticks[found] = ((200 * mean[found] + np.where(reflection[found], -tick_sum[rows], tick_sum[rows]))
                            / (200 + tick_count[rows]))
            output.append((probability, ticks))
        previous = output
        yield depth, output


def add(acc, key, day, values, days):
    totals = acc.setdefault(key, np.zeros((2, days)))
    totals[0] += np.bincount(day, weights=values, minlength=days)
    totals[1] += np.bincount(day, minlength=days)


def stats(total):
    sums, counts = total
    n = counts.sum()
    if not n:
        return 0, np.nan, np.nan, np.nan
    mean = sums.sum() / n
    active = np.count_nonzero(counts)
    error = sqrt(np.square(sums - mean * counts).sum() * active / (active - 1)) / n
    p = erfc(abs(mean / error) / sqrt(2)) if error else float(mean == 0)
    return int(n), mean, error, p


def compare_rates(real, coin):
    a, b = stats(real), stats(coin)
    r = real[0] - a[1] * real[1]
    c = coin[0] - b[1] * coin[1]
    active = np.count_nonzero(real[1] + coin[1])
    error = sqrt(np.square(r / a[0] - c / b[0]).sum() * active / (active - 1))
    gap = a[1] - b[1]
    return a[0], gap, error, erfc(abs(gap / error) / sqrt(2))


def subsets(keys, rows):
    return [(a[rows], b[rows]) for a, b in keys]


def score(chain, real_frames, coin_frames, prices, day, minute, segment, learning, acc, coverage):
    name = "/".join(map(str, chain))
    days = day[-1] + 1
    ft, ct = chain[:2]
    parent = real_frames[ft]
    for age in range(ft // ct):
        ids, progress, target, keys, start, end, entry, trade = samples(
            chain, real_frames, age, minute, segment)
        coin_ids, coin_progress, coin_target, coin_keys, _, _, _, coin_trade = samples(
            chain, coin_frames, age, minute, segment)
        assert np.array_equal(ids, coin_ids) and np.array_equal(trade, coin_trade)
        learn = learning[day[start]]
        judge = ~learn
        population = parent.start[parent.start >= 0]
        for part, take in (("learn", learn), ("judge", judge)):
            coverage.append((name, age, part, int(np.count_nonzero(learning[day[population]] == (part == "learn"))),
                             int(take.sum()), int(np.count_nonzero(take & trade))))
        day_judge = day[start[judge]]
        returns = prices[3, end] - prices[0, entry]
        y = target[judge]
        reachable = ((progress[judge, None] & CASES) == progress[judge, None]).sum(axis=1)
        assert np.all((target & progress) == progress)
        add(acc, (name, "geometry", -1, "judge"), day_judge, np.log(reachable), days)
        if age == 1:
            for label, state, final in (("outside_real", progress, target),
                                        ("outside_coin", coin_progress, coin_target)):
                select = judge & ((state == 1) | (state == 2))
                add(acc, (name, label, -1, "judge"), day[start[select]], final[select] == 3, days)
        held = subsets(keys, judge)
        real_fit = estimate(subsets(keys, learn), held, target[learn], returns[learn],
                            trade[learn], progress[learn], progress[judge])
        coin_fit = estimate(subsets(coin_keys, learn), held, coin_target[learn],
                            np.zeros(learn.sum()), np.zeros(learn.sum(), dtype=bool),
                            coin_progress[learn], progress[judge])
        for (depth, ((_, mean_train), (real_p, mean_test))), (_, (_, (coin_p, _))) in zip(real_fit, coin_fit):
            real_loss = -np.log(real_p[np.arange(len(y)), y])
            coin_loss = -np.log(coin_p[np.arange(len(y)), y])
            for label, value in (("real_loss", real_loss), ("coin_loss", coin_loss),
                                 ("real_minus_coin", real_loss - coin_loss)):
                add(acc, (name, label, depth, "judge"), day_judge, value, days)
            if depth:
                add(acc, (name, "deeper_minus_shallower", depth, "judge"), day_judge,
                    real_loss - prior_loss, days)
            prior_loss = real_loss
            cut = np.quantile(np.abs(mean_train[trade[learn]]), 0.9)
            for label, threshold in (("gross_all", 0), ("gross_top", cut)):
                for part, take, signal in (("learn", learn, mean_train), ("judge", judge, mean_test)):
                    use = trade[take] & (signal != 0) & (np.abs(signal) >= threshold)
                    add(acc, (name, label, depth, part), day[start[take][use]],
                        np.sign(signal[use]) * returns[take][use], days)


def write_results(acc, coverage):
    rows = {key: stats(total) for key, total in acc.items()}
    for chain in CHAINS:
        name = "/".join(map(str, chain))
        rows[name, "outside_gap", -1, "judge"] = compare_rates(
            acc[name, "outside_real", -1, "judge"], acc[name, "outside_coin", -1, "judge"])
    q = {}
    families = ({"real_minus_coin"}, {"deeper_minus_shallower"}, {"outside_gap"}, {"gross_all", "gross_top"})
    for family, expected in zip(families, (13, 9, 4, 26)):
        ranked = sorted((key for key in rows if key[1] in family and key[3] == "judge"),
                        key=lambda key: np.nan_to_num(rows[key][-1], nan=1))
        assert len(ranked) == expected
        ceiling = 1.0
        for rank, key in reversed(list(enumerate(ranked, 1))):
            ceiling = min(ceiling, np.nan_to_num(rows[key][-1], nan=1) * len(ranked) / rank)
            q[key] = ceiling
    with (OUT / "results.csv").open("w") as file:
        writer = csv.writer(file)
        writer.writerow(("chain_minutes", "metric", "depth", "split", "n", "mean", "day_se", "p", "q", "net_ticks"))
        for key, value in rows.items():
            net = value[1] - 1.4 if key[1].startswith("gross") else ""
            writer.writerow((*key, *value, q.get(key, ""), net))
    with (OUT / "coverage.csv").open("w") as file:
        writer = csv.writer(file)
        writer.writerow(("chain_minutes", "age", "split", "parent_slots_with_prints", "case_rows", "return_eligible"))
        writer.writerows(coverage)


def self_check():
    high = np.array([10, 11, 10, 11])
    low = np.array([5, 5, 4, 4])
    assert np.array_equal(case(high, low, 10, 5), CASES)
    price = np.vstack([np.full(4, 7), high, low, np.full(4, 8)])
    reflected, gap = mirror(price, np.array([True, False, False, False]))
    assert np.array_equal(reflected[1] - reflected[2], high - low)
    assert np.array_equal(abs(gap), np.array([0, 1, 1, 1]))

    # Test history, cutoff, and availability without touching the judge tape.
    day = np.repeat(np.arange(2), 1380)
    minute = np.tile(np.arange(1380), 2)
    segment = np.zeros(len(day), dtype=int)
    price = np.tile(price[:, :1], (1, len(day)))
    frame_by_tf = {ft: frame(ft, day, minute, segment, price) for ft in (5, 1)}
    ids, progress, final, keys, _, end, entry, valid = samples((5, 1), frame_by_tf, 1, minute, segment)
    assert ids[0] == 3 and np.all(progress == final)
    assert np.all(minute[entry] % 5 == 1)
    assert np.array_equal(valid, minute[end] < 1330)
    assert np.array_equal(*keys[-1])
    held = subsets(keys, np.arange(len(ids)) < 10)
    fits = list(estimate(keys, held, final, np.ones(len(ids)), valid,
                         progress, progress[:10]))
    assert np.allclose(fits[-1][1][1][0].sum(axis=1), 1)
    assert np.all(fits[-1][1][1][1] == 0)


def run(discovery_only):
    df = load_period("dev")
    if discovery_only:
        df = df[df["trading_day"].dt.year <= 2016]
    day, calendar = pd.factorize(df["trading_day"])
    learning = calendar.year <= 2016
    minute = df["sess_minute"].to_numpy()
    symbols = pd.factorize(df["raw_symbol"])[0]
    roll = np.r_[True, symbols[1:] != symbols[:-1]]
    segment = roll.cumsum()
    reset = roll | np.r_[True, day[1:] != day[:-1]]
    prices = np.stack([to_ticks(df[col]) for col in ("open", "high", "low", "close")])
    del df
    coin, _ = mirror(prices, reset)
    acc, coverage = {}, []
    frames = [{ft: frame(ft, day, minute, segment, tape) for ft in (240, 60, 15, 5, 1)}
              for tape in (prices, coin)]
    if discovery_only:
        # Exercise every path with a held-out discovery year before the single judge run.
        learning = calendar.year <= 2015
    for chain in CHAINS:
        score(chain, *frames, prices, day, minute, segment, learning, acc, coverage)
        print(chain, flush=True)
    if not discovery_only:
        write_results(acc, coverage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--discovery-check", action="store_true")
    args = parser.parse_args()
    self_check()
    if not args.check:
        run(args.discovery_check)

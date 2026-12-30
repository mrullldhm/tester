"""Phase 2 comparison and event-level reconciliation of count differences."""
import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks
from studies.four_cases.claude.run import MIN, Tape
from studies.four_cases.codex.list_paths import candles, canonical, observed
from studies.four_cases.codex.run import CHAINS, OUT
from studies.four_cases.codex.score_paths import KEY, read


def causes():
    df = load_period('dev')
    day, dates = pd.factorize(df.trading_day)
    year = dates.year.to_numpy()[day]
    sess = df.sess_minute.to_numpy()
    clock = day * 1440 + sess
    symbol = pd.factorize(df.raw_symbol)[0]
    segment = np.cumsum(np.r_[True, np.diff(symbol) != 0])
    tape = np.stack([to_ticks(df[col]) for col in ('open', 'high', 'low', 'close')])
    del df
    group_start = np.flatnonzero(np.r_[True, np.diff(day) != 0] | np.r_[True, np.diff(symbol) != 0])
    last_ok = np.repeat(group_start + np.add.reduceat((sess < 1330).astype(int), group_start) - 1,
                        np.diff(np.r_[group_start, len(clock)]))
    ctx = dict(slot=clock, sess=sess, sym=symbol, seg=day * 1000 + symbol, last_ok=last_ok)
    theirs = Tape(*tape[1:], ctx)
    frames = {size: candles(clock, segment, tape, size) for size in MIN.values()}
    flatten = np.searchsorted(clock, np.arange(len(dates)) * 1440 + 1330)
    attribution = []
    shared = []
    for chain in CHAINS:
        pt, ct = chain[:2]
        tf = next(name for name, size in MIN.items() if size == pt)
        name = '>'.join(map(str, chain))
        for k in range(1, pt // ct):
            # Reconstruct Claude's events for this chain and age from its saved source.
            i, at, dg, fin, _ = theirs.states((tf, next(name for name, size in MIN.items() if size == ct)), k)
            start = theirs.cd[tf][0][i] * pt
            end = np.minimum(theirs.cd[tf][4][i], last_ok[at])
            kid_end = np.minimum(np.searchsorted(clock, start + (k + 1) * ct) - 1, end)
            take = (at + 1 <= end) & (kid_end > at)
            start, fin, at, end, kid_end = (v[take] for v in (start, fin, at, end, kid_end))
            c_key, c_dir = canonical(dg[0][take, 0], dg[1][take].T)

            args = tape, frames, chain, k, clock, segment, flatten
            a_start, known, entry, a_last, a_end = observed(*args, audit=True)
            a_day, progress, walk, a_fin, _, child, parent = observed(*args)
            a_key, a_dir = canonical(progress, walk)
            a_ind = np.searchsorted(a_start, start)
            c_ind = np.searchsorted(start, a_start)
            a_ind = np.minimum(a_ind, len(a_start) - 1)
            c_ind = np.minimum(c_ind, len(start) - 1)
            both = a_start[a_ind] == start
            a_both = start[c_ind] == a_start
            assert np.array_equal(a_key[a_ind[both]], c_key[both])
            assert np.array_equal(a_fin[a_ind[both]], fin[both])
            comparable = both & (c_dir != 0)
            for metric, ours, close in [('child', child, kid_end), ('parent', parent, end)]:
                delta = ours[a_ind] - (tape[3, close] - tape[0, at + 1])
                shared.append((name, k, metric, int(np.sum(comparable & np.isfinite(delta) & (delta != 0))),
                               int(np.sum(comparable & ~np.isfinite(delta)))))
            parent_index = np.searchsorted(frames[pt][0], a_start)
            previous = parent_index - 1
            extra = np.select(
                [clock[known] >= a_start + k * ct,
                 frames[pt][-1][previous] < 0,
                 sess[entry] >= 1330,
                 last_ok[known] <= known,
                 clock[entry] >= a_start + (k + 1) * ct],
                ['delayed_child_close', 'extra_previous_case_filter', 'entry_at_or_after_flat',
                 'no_preflat_exit_bar', 'no_remaining_child_print'],
                default='other_codex_only')
            # Claude's own prior-candle comparison checks only the first contract.
            p = np.searchsorted(frames[pt][0], start)
            bad_parent = frames[pt][-1][p] < 0
            incomplete = frames[pt][3][p] >= len(clock)
            other = np.select([bad_parent, incomplete], ['mixed_parent_reference', 'unfinished_parent'],
                              default='mixed_child_reference')
            for key, side, why, years in [
                (a_key[~a_both], 'codex_only', extra[~a_both], dates.year.to_numpy()[a_day[~a_both]]),
                (c_key[~both], 'claude_only', other[~both],
                 year[np.searchsorted(clock, start[~both])]),
            ]:
                for v, cause, y in zip(key, why, years, strict=True):
                    digits = [int(v // 4 ** j % 4 + 1) for j in range(k, -1, -1)]
                    attribution.append((name, k, digits[0], ''.join(map(str, digits[1:])),
                                        'learn' if y < 2017 else 'judge', side + '_' + cause))
    columns = [*KEY, 'period', 'cause']
    counts = pd.DataFrame(attribution, columns=columns).value_counts().unstack(fill_value=0)
    print('Exclusive events by cause', counts.sum().to_dict())
    print('Shared-event exit differences (chain, k, horizon, moved, unavailable)', shared)
    return counts


def main():
    claude = pd.read_csv(OUT.parent / 'claude' / 'paths.csv')
    codes = str.maketrans('IHLB', '1234')
    claude['chain'] = claude.tf.map({name: '>'.join(map(str, chain)) for name, chain in
                                   zip(('4h', '1h', '15m', '5m'), CHAINS, strict=True)})
    claude['case_so_far'] = claude.so_far.str.translate(codes).astype(int)
    claude['path'] = claude.path.str.replace('-', '').str.translate(codes)
    ours = read('paths', 'real')
    metrics = {'n': 'n', 'child_ticks': 't_kid', 'parent_ticks': 't_end',
               **{f'final_{i}_pct': f'fin{i}' for i in range(1, 5)},
               **{f'next_{i}_pct': f'nxt{i}' for i in range(1, 5)}}
    listing = pd.read_csv(OUT / 'paths.csv', dtype={'path': str})
    result = []
    for period, old in [('learn', 'a'), ('judge', 'b')]:
        new_cols = {f'{period}_{m}': m + '_codex' for m in metrics}
        old_cols = {f'{m}_{old}': col + '_claude' for col, m in metrics.items()}
        merged = ours[KEY + list(new_cols)].rename(columns=new_cols).merge(
            claude[KEY + list(old_cols)].rename(columns=old_cols), how='outer', on=KEY, validate='1:1')
        for m in metrics:
            merged[f'{m}_delta'] = (merged[m + '_codex'].fillna(0) - merged[m + '_claude'].fillna(0)
                                    if m == 'n' else merged[m + '_codex'] - merged[m + '_claude'])
        merged = merged.dropna(subset=['n_codex', 'n_claude'], how='all')
        # Claude publishes the mean across available coin seeds without coin counts.
        for m, old_metric in metrics.items():
            if m == 'n':
                continue
            avg = listing[[f'coin{i}_{period}_{m}' for i in range(1, 9)]].mean(axis=1)
            ours_coin = listing[KEY].assign(**{f'{m}_codex_coin': avg})
            theirs_coin = claude[KEY + [f'{old_metric}_{old}_coin']].rename(
                columns={f'{old_metric}_{old}_coin': f'{m}_claude_coin'})
            merged = merged.merge(ours_coin, on=KEY, how='left').merge(theirs_coin, on=KEY, how='left')
            merged[f'{m}_coin_delta'] = merged[f'{m}_codex_coin'] - merged[f'{m}_claude_coin']
        merged['n_gap_pct'] = 100 * merged.n_delta.abs() / merged[['n_codex', 'n_claude']].max(axis=1)
        result.append(merged.assign(period=period))
    result = pd.concat(result).set_index([*KEY, 'period']).join(causes())
    exclusive = result.filter(regex='^(codex|claude)_only_').fillna(0)
    net = exclusive.filter(like='codex_only').sum(axis=1) - exclusive.filter(like='claude_only').sum(axis=1)
    assert (net == result.n_delta).all(), result.loc[net != result.n_delta, ['n_delta']]
    result.to_csv(OUT / 'path_comparison.csv')
    print('Rows with gaps >1%', result[result.n_gap_pct > 1].groupby(level=['chain', 'period']).size().to_dict())
    print('Both >=100 gaps >1%', result[(result.n_gap_pct > 1) & (result.n_codex >= 100)
                                         & (result.n_claude >= 100)].shape[0])
    print('Largest deltas, both >=100', result[(result.n_codex >= 100) & (result.n_claude >= 100)]
          .filter(regex='_delta$').abs().max().to_dict())
    print('Audit periods', len(result), 'n exact', int((result.n_delta == 0).sum()))


if __name__ == '__main__':
    main()

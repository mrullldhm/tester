"""Read the wide listing, then count the frozen cross-chain criteria."""
import numpy as np
import pandas as pd

from studies.four_cases.codex.run import OUT

KEY = ['chain', 'k', 'case_so_far', 'path']


def wide_listing(data):
    wide = data.pivot(index=KEY, columns=['tape', 'period'])
    wide = wide.reorder_levels([1, 2, 0], axis=1).sort_index(axis=1)
    wide.columns = ['_'.join(col) for col in wide]
    return wide


def read(name, tape):
    data = pd.read_csv(OUT / f'{name}.csv', dtype={'path': str})
    return data[KEY].join(data.filter(regex=f'^{tape}_').rename(columns=lambda c: c[len(tape) + 1:]))


def score(data, horizon):
    data = data.copy()
    data['eligible'] = (data.learn_n >= 100) & (data.judge_n >= 100)
    data['learn_sign'] = np.sign(data[f'learn_{horizon}_ticks'])
    data['judge_sign'] = np.sign(data[f'judge_{horizon}_ticks'])
    data['gross'] = data[f'judge_{horizon}_ticks'].abs()
    data['q'] = data[f'learn_{horizon}_q']
    out = []
    for (k, state, path), rows in data.groupby(['k', 'case_so_far', 'path']):
        if k > 3 or len(rows) != (4 if k < 3 else 3) or not rows.eligible.all():
            continue
        sign = rows.learn_sign.iloc[0]
        consistent = bool(sign and (rows.learn_sign == sign).all() and (rows.judge_sign == sign).all())
        pays = consistent and rows.gross.min() >= 1.4 and rows.q.max() <= .05
        out.append((k, state, path, consistent, pays, sign, rows.gross.min(),
                    rows.q.max(), rows.learn_n.min(), rows.judge_n.min()))
    return pd.DataFrame(out, columns=['k', 'state', 'path', 'consistent', 'pays', 'sign',
                                      'min_gross', 'max_q', 'min_learn', 'min_judge'])


if __name__ == '__main__':
    for name in ('paths', 'rival2'):
        for tape in ('real', *(f'coin{i}' for i in range(1, 9))):
            data = read(name, tape)
            for horizon in ('parent', 'child'):
                result = score(data, horizon)
                print(name, tape, horizon, result.groupby('k')[['consistent', 'pays']].agg(
                    ['size', 'sum']).to_numpy().tolist())
                if tape == 'real':
                    print(result[result.consistent].to_string(index=False))

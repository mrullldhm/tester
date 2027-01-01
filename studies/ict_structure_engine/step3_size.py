"""Extra to step 3, added after its verdict: does trading more contracts lower the needed skill? No later price used."""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from .run import HERE, VERSIONS, log
from .step3 import COSTS, STRENGTHS, combine, edge, usable


def job(a: tuple) -> dict:
    version, size, t, stops, dates = a
    mean, skill = edge(t)
    return {"version": version, "contracts": size, "t": t, "E": mean, "skill": skill,
            **combine([x * size for x in stops], dates, t, COSTS["stress"] * size, int(t * 100) + 1)}


if __name__ == "__main__":
    s, days = usable()
    jobs = []
    for v in VERSIONS:
        x = s[s.version == v]
        per_day = x["risk"].groupby(x["day"]).apply(np.array)
        stops = [per_day.get(d, np.zeros(0)) for d in days]
        jobs += [(v, k, t, stops, days.to_numpy()) for k in (1, 2, 3, 5) for t in STRENGTHS[3:24]]
    with ProcessPoolExecutor(3) as pool:
        out = pd.DataFrame(pool.map(job, jobs, chunksize=4))
    out.round(4).to_csv(HERE / "step3_size.csv", index=False)
    ok = out[(out["pass_rate"] >= 0.5) & (out["cost_per_pass"] <= 500)]
    print(ok.groupby(["version", "contracts"]).first().round(3).to_string())
    log("step3_size", "extra after the verdict: 1, 2, 3, 5 contracts, stress cost")

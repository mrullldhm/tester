"""Buy one Databento file for this research line, keep the raw download, write a parquet next to it. CL only.

    .venv/bin/python -m research.mathlab.inputs.buy CL.v.0 bbo-1m 2010-06-07 2018-01-01 --max-usd 3.60
Without --yes it only prints the quote. The owner approves every purchase; --max-usd is the approved amount.
Orders are batch jobs: billed once, downloadable again for 30 days, so a broken connection costs nothing. The job id is
kept in <name>.job; an order or a file that exists is never bought again. Contract names: free symbology service.
2010-06 to 2010-11-14 (bbo-1m) and to 2011-06-16 (CL.v.1) were rescued from two broken streams of 2026-12-30 (.dbn).
"""

import argparse
import re
import shutil
import time

import databento as db
import pandas as pd

from cltester.config import ROOT
from cltester.update import DATASET, assert_cl, key

FOLDER = ROOT / "data" / "mathlab"
ID = "instrument_id"


def fetch(client: db.Historical, job_id: str, raw) -> None:
    """Wait for the order, then download it; tries again after a broken connection."""
    for _ in range(60):
        try:
            state = next(j["state"] for j in client.batch.list_jobs() if j["id"] == job_id)
            print(job_id, state)
            if state == "done":
                files = client.batch.download(job_id=job_id, output_dir=FOLDER / "jobs")
                data = [f for f in files if f.name.endswith(".dbn.zst")]
                if len(data) != 1:
                    raise SystemExit(f"expected one data file, got {data}")
                shutil.copy(data[0], raw)
                return
        except (db.BentoError, OSError) as e:
            print("connection problem, trying again:", str(e)[:100])
        time.sleep(5)
    raise SystemExit(f"{job_id} not ready; run the same command again, it is not billed twice")


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("symbol")
    a.add_argument("schema")
    a.add_argument("start")
    a.add_argument("end")
    a.add_argument("--max-usd", type=float, required=True)
    a.add_argument("--yes", action="store_true")
    x = a.parse_args()
    if not re.fullmatch(r"CL\.[vcn]\.\d", x.symbol):
        raise SystemExit(f"{x.symbol}: only CL continuous symbols are allowed")
    client = db.Historical(key("DATABENTO_API_KEY"))
    req = {"dataset": DATASET, "symbols": [x.symbol], "stype_in": "continuous", "schema": x.schema,
           "start": x.start, "end": x.end}
    name = f"{x.symbol}_{x.schema}_{x.start}_{x.end}"
    raw, job = FOLDER / f"{name}.dbn.zst", FOLDER / f"{name}.job"
    if (FOLDER / f"{name}.dbn").exists():
        raw = FOLDER / f"{name}.dbn"
    if not raw.exists() and not job.exists():
        cost = client.metadata.get_cost(**req)
        print(f"{x.symbol} {x.schema} {x.start} -> {x.end}: quoted ${cost:.4f}")
        if cost > x.max_usd:
            raise SystemExit("quote is above the approved amount: nothing bought")
        if not x.yes:
            return
        FOLDER.mkdir(parents=True, exist_ok=True)
        order = client.batch.submit_job(**req, encoding="dbn", compression="zstd", split_duration="none")
        job.write_text(order["id"])
        print("ordered", order["id"])
    if not raw.exists():
        fetch(client, job.read_text(), raw)
    df = db.DBNStore.from_file(raw).to_df(map_symbols=False).reset_index()
    ids = sorted(int(i) for i in df[ID].unique())
    names = client.symbology.resolve(dataset=DATASET, symbols=ids, stype_in=ID, stype_out="raw_symbol",
                                     start_date=x.start, end_date=x.end)["result"]
    # an id can be reused over the years, so names are matched by date as well
    spans = pd.DataFrame([{ID: int(i), "from": s["d0"], "to": s["d1"], "raw_symbol": s["s"]}
                          for i, rows in names.items() for s in rows])
    day = df["ts_event" if x.schema.startswith("ohlcv") else "ts_recv"].dt.strftime("%Y-%m-%d")
    inside = (day >= x.start) & (day < x.end)
    df, day = df[inside].reset_index(drop=True), day[inside].reset_index(drop=True)
    df["raw_symbol"] = None
    for s in spans.itertuples(index=False):
        hit = (df[ID] == s.instrument_id) & (day >= s[1]) & (day < s[2])
        df.loc[hit, "raw_symbol"] = s.raw_symbol
    if df["raw_symbol"].isna().any():
        raise SystemExit(f"{int(df['raw_symbol'].isna().sum())} rows without a contract name (raw file is kept)")
    for contract in df["raw_symbol"].unique():
        assert_cl(contract)
    out = raw.with_name(f"{name}.parquet")
    df.to_parquet(out, index=False)
    print(out.name, len(df), "rows", list(df.columns))


if __name__ == "__main__":
    main()

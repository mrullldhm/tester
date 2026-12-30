"""Buy one Databento file for this research line, keep the raw download, write a parquet next to it. CL only.

    .venv/bin/python -m research.mathlab.inputs.buy CL.v.0 bbo-1m 2010-06-07 2018-01-01 --max-usd 3.60
Without --yes it only prints the quote. The owner approves every purchase; --max-usd is the approved amount.
Orders are batch jobs: billed once, downloadable again for 30 days, so a broken connection costs nothing. The job id is
kept in <name>.job; an order or a file that exists is never bought again. Contract names: free symbology service.
--stream skips the queue and downloads quarterly pieces, each billed when sent. A broken piece is counted
as billed in full and tried again while the total stays under --max-usd. A finished piece is never bought again.
2010-06 to 2010-11-14 (bbo-1m) and to 2011-06-16 (CL.v.1) were rescued from two broken streams of 2026-12-30 (.dbn).
"""

import argparse
import itertools
import re
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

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


def gaps(have: list[tuple[str, str]], start: str, end: str) -> list[tuple[str, str]]:
    """Dates in start..end that no (from, to) piece covers, cut at quarter starts. ISO dates compare as text."""
    out, at = [], start
    for a, b in [*sorted(have), (end, end)]:
        cuts = [str(d.date()) for d in pd.date_range(at, a, freq="QS")] if at < a else []
        out += [(x, y) for x, y in itertools.pairwise(sorted({at, *cuts, a})) if x < y]
        at = max(at, b)
    return out


def stream(client: db.Historical, req: dict, budget: float) -> list:
    """Download what is missing, three pieces at a time. Stops before a request that could pass the budget."""
    folder = FOLDER / "pieces"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{req['symbols'][0]}_{req['schema']}"
    spent, lock = 0.0, Lock()

    def owned() -> list:
        return sorted(p for p in folder.glob(f"{name}_*") if p.name.endswith((".dbn", ".dbn.zst")))

    def piece(span: tuple[str, str]) -> None:
        nonlocal spent
        part = {**req, "start": span[0], "end": span[1]}
        path = folder / f"{name}_{span[0]}_{span[1]}.dbn.zst"
        while not path.exists():
            cost = client.metadata.get_cost(**part)
            with lock:
                if spent + cost > budget:
                    raise SystemExit(f"budget reached after ${spent:.4f}: {path.name} not bought")
                spent += cost
            tmp = path.with_suffix(".part")
            try:
                client.timeseries.get_range(**part, path=tmp)
                tmp.rename(path)
                print(path.name, f"total this run ${spent:.4f}", flush=True)
            except (db.BentoError, OSError) as e:
                print("broken piece, trying again:", path.name, str(e)[:80], flush=True)

    have = [tuple(p.name[len(name) + 1:].split(".")[0].split("_")) for p in owned()]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(piece, gaps(have, req["start"], req["end"])))
    return owned()


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("symbol")
    a.add_argument("schema")
    a.add_argument("start")
    a.add_argument("end")
    a.add_argument("--max-usd", type=float, required=True)
    a.add_argument("--yes", action="store_true")
    a.add_argument("--stream", action="store_true")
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
    files = [raw]
    if x.stream:
        if not x.yes:
            raise SystemExit("--stream buys at once: it needs --yes")
        files = stream(client, req, x.max_usd)
    elif not raw.exists() and not job.exists():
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
    if not x.stream and not raw.exists():
        fetch(client, job.read_text(), raw)
    parts = []
    for f in files:
        part = db.DBNStore.from_file(f).to_df(map_symbols=False).reset_index()
        first, last = f.name.split(".dbn")[0].split("_")[-2:]  # a rescued piece can hold rows past its end date
        day = part["ts_event" if x.schema.startswith("ohlcv") else "ts_recv"].dt.strftime("%Y-%m-%d")
        parts.append(part[(day >= first) & (day < last)])
    df = pd.concat(parts, ignore_index=True)
    ids = sorted(int(i) for i in df[ID].unique())
    names = client.symbology.resolve(dataset=DATASET, symbols=ids, stype_in=ID, stype_out="raw_symbol",
                                     start_date=x.start, end_date=x.end)["result"]
    # an id can be reused over the years, so names are matched by date as well
    spans = pd.DataFrame([{ID: int(i), "from": s["d0"], "to": s["d1"], "raw_symbol": s["s"]}
                          for i, rows in names.items() for s in rows])
    day = df["ts_event" if x.schema.startswith("ohlcv") else "ts_recv"].dt.strftime("%Y-%m-%d")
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

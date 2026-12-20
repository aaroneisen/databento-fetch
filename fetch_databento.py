"""Pull ~1 week of 1-second futures bars (with volume) from Databento.

Usage:
    python3 fetch_databento.py                          # MNQ, most recent full week
    python3 fetch_databento.py --symbol ES              # any CME root: ES, NQ, MES, GC ...
    python3 fetch_databento.py --symbol NQ 2026-06-22 2026-06-27
    python3 fetch_databento.py --symbol ES --check      # cost/availability only, no download

Dataset GLBX.MDP3 (CME Globex), continuous front month. Prices a request with
metadata.get_cost before spending anything: see --check. Roll convention by
volume = .v.0). Writes data/<symbol>_1s.csv: time(epoch s),open,high,low,close,volume.
"""
from __future__ import annotations

import argparse
import os

import pandas as pd
import databento as db

HERE = os.path.dirname(os.path.abspath(__file__))


def _api_key():
    """DATABENTO_API_KEY from the environment, or from a .env beside this file."""
    key = os.environ.get("DATABENTO_API_KEY")
    if key:
        return key.strip()
    env = os.path.join(HERE, ".env")
    if os.path.exists(env):
        with open(env) as fh:
            for line in fh:
                if line.startswith("DATABENTO_API_KEY="):
                    return line.strip().split("=", 1)[1]
    raise SystemExit(
        "No API key. Set DATABENTO_API_KEY in your environment, or copy "
        ".env.example to .env and put your key in it."
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("start", nargs="?", default=None, help="YYYY-MM-DD (optional)")
    ap.add_argument("end", nargs="?", default=None, help="YYYY-MM-DD (optional)")
    ap.add_argument("--symbol", default="MNQ", help="contract root, e.g. MNQ, ES, NQ, MES")
    ap.add_argument("--roll", default="v", choices=["v", "c", "n"],
                    help="continuous roll: v=volume (default), c=calendar, n=open-interest")
    ap.add_argument("--dataset", default="GLBX.MDP3")
    ap.add_argument("--schema", default="ohlcv-1s")
    ap.add_argument("--stype", default="continuous")
    ap.add_argument("--out", default=None, help="output CSV (default data/<symbol>_1s.csv)")
    ap.add_argument("--check", action="store_true", help="cost/availability only, no download")
    a = ap.parse_args()

    DATASET, SCHEMA, STYPE = a.dataset, a.schema, a.stype
    SYMBOL = f"{a.symbol.upper()}.{a.roll}.0"
    OUT = a.out or os.path.join(HERE, "data", f"{a.symbol.lower()}_1s.csv")
    args = [x for x in (a.start, a.end) if x]
    check_only = a.check
    client = db.Historical(_api_key())

    rng = client.metadata.get_dataset_range(dataset=DATASET)
    avail_end = pd.Timestamp(rng["end"]) if isinstance(rng, dict) else pd.Timestamp(rng.end)
    avail_start = pd.Timestamp(rng["start"]) if isinstance(rng, dict) else pd.Timestamp(rng.start)
    print(f"[databento] {DATASET} available: {avail_start} -> {avail_end}")

    if len(args) >= 2:
        start, end = args[0], args[1]
    else:
        # most recent complete Sunday->Saturday week ending before availability end
        end_ts = avail_end.tz_convert("UTC") if avail_end.tzinfo else avail_end.tz_localize("UTC")
        end_day = (end_ts.normalize() - pd.Timedelta(days=1))
        # back up to the most recent Saturday
        while end_day.weekday() != 5:
            end_day -= pd.Timedelta(days=1)
        start = (end_day - pd.Timedelta(days=6)).strftime("%Y-%m-%d")  # prior Sunday
        end = end_day.strftime("%Y-%m-%d")
    print(f"[databento] requesting {SYMBOL} {SCHEMA}  {start} -> {end}")

    cost = client.metadata.get_cost(dataset=DATASET, symbols=[SYMBOL], schema=SCHEMA,
                                    start=start, end=end, stype_in=STYPE)
    size = client.metadata.get_billable_size(dataset=DATASET, symbols=[SYMBOL], schema=SCHEMA,
                                             start=start, end=end, stype_in=STYPE)
    print(f"[databento] estimated cost: ${cost:.4f}   billable size: {size/1e6:.2f} MB")
    if check_only:
        return

    out_dir = os.path.dirname(OUT)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    data = client.timeseries.get_range(dataset=DATASET, symbols=[SYMBOL], schema=SCHEMA,
                                        start=start, end=end, stype_in=STYPE)
    df = data.to_df().reset_index()
    tcol = "ts_event" if "ts_event" in df.columns else df.columns[0]
    ts = pd.to_datetime(df[tcol], utc=True)
    out = pd.DataFrame({
        "time": (ts.astype("int64") // 1_000_000_000).astype("int64"),
        "open": df["open"].astype(float), "high": df["high"].astype(float),
        "low": df["low"].astype(float), "close": df["close"].astype(float),
        "volume": df["volume"].astype(float),
    }).sort_values("time").drop_duplicates("time").reset_index(drop=True)
    out.to_csv(OUT, index=False)
    span = (ts.max() - ts.min()).total_seconds()
    print(f"[databento] wrote {len(out):,} bars -> {OUT}")
    print(f"[databento] span {ts.min()} -> {ts.max()}  ({span/3600:.1f} h)")
    print(f"[databento] volume: mean={out.volume.mean():.1f} median={out.volume.median():.0f} "
          f"max={out.volume.max():.0f}")


if __name__ == "__main__":
    main()

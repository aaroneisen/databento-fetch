# databento-fetch

A small command-line fetcher for CME futures bars from [Databento](https://databento.com),
with one feature I wanted and could not find: **it prices a request before it spends anything.**

```bash
python3 fetch_databento.py --symbol NQ --check
```

```
[databento] GLBX.MDP3 available: 2010-06-06 00:00:00+00:00 -> 2026-12-20 06:03:22.027493+00:00
[databento] requesting NQ.v.0 ohlcv-1s  2026-12-13 -> 2026-12-19
[databento] estimated cost: $0.8687   billable size: 13.33 MB
```

That block is a real run, on 2026-12-20. The availability end moves daily, so your own
dates will differ.

No download, no charge. `metadata.get_cost` and `metadata.get_billable_size` are both free
calls, so you can scope a pull — narrow the window, drop to a coarser schema, pick a different
root — before committing to it. Drop `--check` and the same request runs for the price it
just quoted.

## Why that matters

Databento bills by the byte of data delivered, and the difference between a sensible request
and a careless one is large. One minute bars for a single contract root over a week is cents.
The same window in `mbo` is a different order of magnitude. The first time you ask for
something you have not asked for before, you want the number first.

## Usage

```bash
python3 fetch_databento.py                              # MNQ, most recent full trading week
python3 fetch_databento.py --symbol ES                  # any CME root: ES, NQ, MES, GC, SI...
python3 fetch_databento.py --symbol NQ 2026-06-22 2026-06-27
python3 fetch_databento.py --symbol NQ --schema ohlcv-1m --roll c
python3 fetch_databento.py --symbol ES --check          # price it, download nothing
```

| flag | default | notes |
|---|---|---|
| `--symbol` | `MNQ` | contract root |
| `--roll` | `v` | continuous roll: `v` volume, `c` calendar, `n` open interest |
| `--schema` | `ohlcv-1s` | any Databento schema |
| `--dataset` | `GLBX.MDP3` | CME Globex |
| `--stype` | `continuous` | symbol type |
| `--check` | off | cost and availability only |
| `--out` | `data/<symbol>_1s.csv` | output path |

With no dates it picks the most recent complete Sunday-to-Saturday week that ends before the
dataset's availability end, which is usually what you want when you are sampling.

## The roll convention is a real choice

`--roll` builds the continuous symbol as `NQ.v.0`, `NQ.c.0` or `NQ.n.0`, and the three are not
interchangeable. Volume roll (`v`, the default) switches contract when volume does, which is
closest to where the liquidity actually is. Calendar roll (`c`) switches on a fixed date.

This matters more than it looks. If you are reconciling Databento against another vendor,
most of the disagreement you find will be roll weeks, not bad prices — see
[databento-vs-tradingview](https://github.com/aaroneisen/databento-vs-tradingview), where
15 years of NQ agree on 97.1% of bars to the cent, and the exceptions land on just 120
calendar days — 92% of them within three days of a contract roll.

Note the output is **not** back-adjusted: it is the raw front-month print. For a continuous
series you can run a strategy over, you have to lift the older contracts by the roll gaps
yourself. The companion repo above shows one way to do that from `instrument_id` changes.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env     # then put your key in it
```

or just `export DATABENTO_API_KEY=...`. The key is read from the environment first and from
`.env` second; `.env` is gitignored. The key is only looked up when a request is about to be
made, so `--help` works on a fresh clone with nothing configured.

## Output

`data/<symbol>_1s.csv`, columns `time,open,high,low,close,volume`, time as epoch seconds UTC,
sorted and de-duplicated. After writing it prints the span and the volume distribution, which
is the quickest way to notice you pulled a holiday week or a dead contract.

## Licence

MIT.

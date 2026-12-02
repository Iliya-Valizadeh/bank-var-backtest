# Tutorial

This page walks you through one full run of bank-var-backtest, from a fresh clone to
the demo output. You need `uv`, `make`, and the Python version named in
`pyproject.toml`. `uv` can install that Python for you.

## Step 1: get the code

```bash
git clone https://github.com/Iliya-Valizadeh/bank-var-backtest.git
cd bank-var-backtest
```

## Step 2: install

```bash
make setup
```

## Step 3: run the demo

```bash
make demo
```

The demo makes simulated daily returns with calm and stormy stretches. It runs the
three [value at risk (VaR)](glossary.md#value-at-risk-var) models on them and prints
one row per model: the [exceptions](glossary.md#exception), the count expected, the
[Kupiec test](glossary.md#kupiec-test) p-value and the most exceptions in any 250
days. The numbers are the same on every run.

## Step 4: run the real backtest

```bash
make report
```

This fetches six bank stocks from Yahoo Finance, scores each model on every day it
can, and writes `reports/metrics.json` and the chart in `reports/figures/`. The
README table is built from that file.

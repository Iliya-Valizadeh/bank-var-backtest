# Terminal kit: implied volatility VaR on Bloomberg data

This folder runs one test on a York Bloomberg terminal. The question: does a
[VaR](../docs/glossary.md#value-at-risk-var) model that reads today's
[implied volatility](../docs/glossary.md#implied-volatility) do better than the four
models in the main repo?

York's Bloomberg data must stay on the terminal it came from. So this folder holds code
and formulas only. The data is pulled on the terminal and the results are read there.
Only pass or fail lines leave it ([ADR 0005](../docs/decisions/0005-bloomberg-stays-on-terminal.md)).

## The model

`ivhs500` is historical simulation with implied volatility scaling. For each day it
takes the 500 days before. Each past return of each bank is multiplied by that bank's
implied volatility now, divided by its implied volatility on the day before that past
return. The book's scenario is the mean over the six banks, since the book holds equal
value in each. VaR and [ES](../docs/glossary.md#expected-shortfall-es) are read off the
500 scenarios as in the main repo.

This is the volatility scaling of Hull and White (1998), with implied volatility in
place of a GARCH estimate. Only the ratio of two implied volatilities is used, so the
usual gap between implied and realized volatility cancels out.

## Files

| File | What it does |
|---|---|
| `iv_var.xlsx` | Pulls the data with `BDH` and runs the whole test in Excel formulas |
| `iv_var.py` | The same test in Python, for BQuant or any Python on the terminal. It also runs the GARCH model if the `arch` package is there |
| `make_workbook.py` | Builds `iv_var.xlsx`: `uv run python terminal/make_workbook.py` |

## On the terminal

1. On the terminal PC, download `iv_var.xlsx` (and `iv_var.py`) from this repo.
2. Log in to Bloomberg. Open the workbook in Excel with the Bloomberg add-in, then
   Bloomberg ribbon, Refresh Workbook.
3. Wait until the Pull sheet has filled and Excel has finished calculating.
4. If a field is rejected, type `FLDS<GO>`, search "implied volatility", and put the
   field name on the Settings sheet.
5. Optional, PORT: build the same book in `PRTU` (the six banks, equal weight). In
   `PORT`, choose historical VaR, one day, 99%, one-year lookback. Type the VaR into
   cell B11 on the Summary sheet.
6. Optional, Python: type `BQNT<GO>`. If BQuant opens, save the Calc sheet as CSV,
   upload it with `iv_var.py`, and run `python iv_var.py Calc.csv`. Its lines should
   match the workbook's.
7. Write down only the SAFE TO SHARE lines. Close Excel without saving anywhere. Log
   out.

## What may leave the terminal

Only lines like `ivhs500: Kupiec pass, bunching pass, both tests pass, red zone never`.
No prices, volatilities, VaR values or counts. Publishing any number from this test
needs York's written yes first.

## Pass rules, set before any Bloomberg data was seen

- A model passes if its Kupiec p-value and its conditional coverage p-value are both
  0.05 or more, the rule in [eval_plan.md](../docs/eval_plan.md). <!-- not-a-claim -->
- D1: every bank has a total return on every date.
- D2: implied volatility is carried forward from an earlier day on at most 2% of dates. <!-- not-a-claim -->
- D3: the 250-day, 500-day and normal models are within 3 exceptions of the Yahoo run.
  If so, Bloomberg and Yahoo agree where it matters.
- D4: every model has a forecast on every scored day.
- P1: PORT's VaR is within 10% of ours. <!-- not-a-claim -->

The thresholds in D2, D3 and P1 are guesses, written down before the run.

## Checked before the terminal

- On the main repo's Yahoo data, with a made-up implied volatility, `iv_var.py` gives
  the main repo's exact exception counts and p-values for all four existing models.
- The workbook, filled with the same stand-in data and recalculated in desktop Excel on
  2026-12-02, gave the same results as `iv_var.py` for every model.
- `tests/test_terminal.py` checks that the script's models and tests match the package,
  that the new model uses no future data, and that the shared lines hold no numbers.
- Not checked: the Bloomberg field names, until the first run on a terminal.

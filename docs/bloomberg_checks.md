# Bloomberg terminal checks

York's Bloomberg data must stay on the terminal it came from
(https://researchguides.library.yorku.ca/c.php?g=679626). So this page holds only the
date of each check, what was compared, and pass or fail. No Bloomberg numbers.

## Planned checks

| Check | How | Status |
|---|---|---|
| Daily total returns of the six stocks match Yahoo's | `BDH` with `DAY_TO_DAY_TOT_RETURN_GROSS_DVDS`, compared on the terminal PC | Not done |
| Dividend dates and amounts | `DVD` for each stock | Not done |
| The largest one-day gain in the data, on 2020-03-13, is real | `HP` for each stock around that date | Not done |
| One-year realized volatility is close | `HVT` for each stock | Not done |
| Historical [VaR](glossary.md#value-at-risk-var) of the book is close to Bloomberg's | `PRTU` then `PORT`, if York's terminals allow it | Not done |
| The Bank of Canada 10-year benchmark yield matches the generic 10-year yield | `GCAN10YR Index` with `BDH`, field `PX_LAST` | Not done |
| D1 to D4: Bloomberg total returns give the same [exception](glossary.md#exception) counts as Yahoo, within 3 | [terminal/iv_var.xlsx](../terminal/README.md) | Not done |
| A model scaled by [implied volatility](glossary.md#implied-volatility) passes the pass rule in [eval_plan.md](eval_plan.md) | [terminal/iv_var.xlsx](../terminal/README.md), or `iv_var.py` in BQuant | Not done |
| P1: the book's VaR from `PORT` is within 10% of ours | `PRTU`, `PORT`, then cell B11 of the workbook | Not done | <!-- not-a-claim -->

## How results are recorded

Each check gets a row below with the date, the check's name and the pass or fail words
that the terminal kit prints. Nothing else from the terminal is written here.

## Done

None yet.

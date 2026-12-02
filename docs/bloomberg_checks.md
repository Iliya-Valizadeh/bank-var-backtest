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

## Done

None yet.

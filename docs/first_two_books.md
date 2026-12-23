# The first two books: bank stocks, with and without a bond

This is where the project started. The books and their numbers have not changed since 2026-12-02.

Each model gives a one-day 99% [VaR](glossary.md#value-at-risk-var) and a 97.5%
[expected shortfall (ES)](glossary.md#expected-shortfall-es) from only the days
before. All are scored on the same 3,744 trading days, from 2012-01-03 to 2026-12-01.
If a model is right, about 37.4 [exception](glossary.md#exception) days are
expected.

Six bank stocks, equal weight:

| Model | Exceptions | Kupiec p | Bunching p | Most in 250 days | Red-zone windows | ES ratio |
|---|---|---|---|---|---|---|
| Historical, 250 days | 55 | 0.007 | 0.0001 | 11 | 238 | 1.1 |
| Historical, 500 days | 49 | 0.0699 | 0.0004 | 12 | 259 | 1.06 |
| Normal, 250 days ([baseline](glossary.md#baseline)) | 97 | 0.0000 | 0.0000 | 17 | 853 | 1.29 |
| [GARCH](glossary.md#garch) filtered, 500 days | 50 | 0.0497 | 0.7009 | 9 | 0 | 1.02 |

60% in the bank stocks and 40% in a 10-year Government of Canada bond:

| Model | Exceptions | Kupiec p | Bunching p | Most in 250 days | Red-zone windows | ES ratio |
|---|---|---|---|---|---|---|
| Historical, 250 days | 58 | 0.0018 | 0.0000 | 12 | 342 | 1.11 |
| Historical, 500 days | 51 | 0.0348 | 0.0006 | 11 | 233 | 1.06 |
| Normal, 250 days ([baseline](glossary.md#baseline)) | 91 | 0.0000 | 0.0000 | 17 | 777 | 1.27 |
| GARCH filtered, 500 days | 51 | 0.0348 | 0.7274 | 7 | 0 | 1.06 |

How to read the columns:

- "Kupiec p" is the [Kupiec test](glossary.md#kupiec-test). Below 0.05 means too <!-- not-a-claim -->
  many exceptions to be bad luck. <!-- not-a-claim -->
- "Bunching p" is the [Christoffersen test](glossary.md#christoffersen-test) of
  independence. Below 0.05 means exceptions come in clusters. <!-- not-a-claim -->
- "Red-zone windows" counts the 3,495 trailing 250-day windows that sat in the red
  [traffic light zone](glossary.md#traffic-light-zones).
- "ES ratio" is the mean real loss over the mean forecast ES on the days the loss beat
  the 97.5% VaR. Above 1 means ES was too small.

What the numbers say:

- Only the GARCH filtered model
  ([filtered historical simulation](glossary.md#filtered-historical-simulation))
  has exceptions that do not bunch. It never reaches the red zone, and its ES ratio is
  the closest to 1 on the bank book.
- It still fails the Kupiec test at the 5% level on both books, by a small margin on
  the bank book (p = 0.0497). That verdict is fragile. Refit GARCH every day instead of
  every 21 days and it passes on both books (p = 0.0965 and 0.0699).
- In 14 separate 250-day blocks on the bank book, the normal baseline was in the red
  zone in 4 and the GARCH filtered model in none.
- Adding the bond cut the average VaR but not the share of exceptions. The worst
  250 days of the 250-day historical model on that book ended on 2022-10-11. Over
  those days the 10-year yield more than doubled, so the bond fell with the stocks.

![Exceptions of the 99% VaR for four models on two books, against the range the Kupiec test accepts](../reports/figures/headline.png)

![Daily return of the 60/40 book against the 250-day historical VaR, and the trailing 250-day exception count for each model](../reports/figures/banks_bond.png)

![Daily return of the 60/40 book against each model's VaR, February to April 2020](../reports/figures/banks_bond_2020.png)

In the second chart, the GARCH filtered VaR jumps within a day of the first big
losses in March 2020, while the other three lines move slowly. It also jumps after
the big gain on 2020-03-13, because the model treats a large move either way as a sign
of risk.

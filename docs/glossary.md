# Glossary

Each technical term has a heading and one plain sentence. Link a term to its heading
the first time it appears in each file. `make check-docs` checks this.

## Value at risk (VaR)

A loss size that the book should beat on most days: a 99% one-day VaR of 2% means a <!-- not-a-claim -->
loss bigger than 2% of the book's value is expected on about 1 day in 100. <!-- not-a-claim -->

## Exception

A day when the real loss was bigger than that day's VaR.

## Backtest

A check of a model against what really happened next, using only the data the model
could have seen at the time.

## Historical simulation

A VaR model that takes the past few hundred daily returns as the range of what could
happen tomorrow and reads the loss off the worst 1% of them. <!-- not-a-claim -->

## Baseline

A simple method that a better model must beat to be worth its extra parts. Here it is
the VaR you get by assuming returns follow a normal bell curve.

## Kupiec test

A test of whether the share of exception days is too far from the share the model
promised (1% for a 99% VaR) to be bad luck. A small p-value means it is too far. <!-- not-a-claim -->

## Traffic light zones

The Basel rule that sorts a bank's last 250 days by exception count: green for 0 to
4, amber for 5 to 9 and red for 10 or more.

## Basis point

One hundredth of a percent, so 5 basis points is 0.05%. <!-- not-a-claim -->

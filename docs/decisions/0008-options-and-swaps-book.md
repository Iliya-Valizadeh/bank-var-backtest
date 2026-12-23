# 0008: A book with options and swaps, and how it will be judged

Date: 2026-12-22. Status: accepted. Written and committed before any result was computed.

## Context

Every book so far moves in a straight line with its prices. A bank's trading book does
not. A [put option](../glossary.md#put-option) that was sold can lose little on a normal day and
a lot on a bad one, so a risk model that only looks at small moves can miss it.

## Decision

The book holds three positions, set up again at the same size every evening:

| Position | Size | Priced with |
|---|---|---|
| Sold one-month S&P 500 put options, 5% below the market, with the index sold short so small moves cancel ([delta](../glossary.md#delta) hedged) | US$10 million of index | Black-Scholes, one volatility for all strikes (the VIX), 2% dividend yield |
| Five-year [interest rate swap](../glossary.md#interest-rate-swap), receiving the fixed rate | C$10 million | A curve built from Government of Canada yields |
| Three-month US dollar forward, bought | US$2 million | Covered interest parity |

Four ways to get the next day's 99% [value at risk (VaR)](../glossary.md#value-at-risk-var),
each from the last 500 days of market moves:

1. Delta: the first-order effect of each move.
2. Delta-gamma-vega: adds the curve of the option and the change in volatility.
3. [Full pricing](../glossary.md#full-pricing): every position is priced again under each of the 500 moves.
4. Full pricing, scaled: the same, with old moves scaled to today's volatility
   (Hull and White, 1998, decay 0.94). <!-- not-a-claim -->

The real result for the day is the full price of last night's book at today's market.

The main model is number 4. It is chosen now, because scaling is what helped on the
seven-asset book. I expect number 1 to fail badly.

Each model is judged with the Kupiec and Christoffersen tests, the Basel zones and a formal
test of [expected shortfall](../glossary.md#expected-shortfall-es) (Acerbi and Szekely, 2014, second test),
with p-values from 2,000 simulated histories. The first two models are also compared with <!-- not-a-claim -->
full pricing using the Basel [profit and loss attribution](../glossary.md#profit-and-loss-attribution) test (MAR32), in separate blocks of
250 days.

## Consequences

- One volatility for all strikes understates what a put this far down costs. The daily
  change in that gap is missed.
- Government yields stand in for swap rates, so the swap spread is missing.
- The option, the yields and the dollar are observed at different hours of the day.
- The book is small and made up. It shows how the methods behave, not what a desk earns.

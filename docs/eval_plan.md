# Evaluation plan

Written on 2026-12-02, after the first full run. The tests and pass rules below were
set in a project plan before any code was written, but that plan is not in this repo,
so read this page as written after the results.

## Question

From 2012 to 2026, does a simple one-day 99% [value at risk (VaR)](glossary.md#value-at-risk-var)
model for a book of six Canadian bank stocks give losses beyond VaR on about 1% of <!-- not-a-claim -->
days, and do those days stay out of the Basel red zone?

## Data and split

- Daily adjusted closes and dividends for RY, TD, BNS, BMO, CM and NA on the TSX, from
  2010, fetched from Yahoo Finance at run time ([ADR 0002](decisions/0002-price-source.md)).
- No model is fitted beyond its own trailing window. Each day's VaR uses only the 250
  or 500 days before that day. A unit test changes every return from day t on and
  checks that no forecast up to day t moves.
- All models are scored on the same days: those where the 500-day window is full.

## Main metric

The count of [exceptions](glossary.md#exception) against the count expected, judged
by the [Kupiec test](glossary.md#kupiec-test) p-value.

## Baseline

VaR from a normal curve fitted to the last 250 days. It is the
[baseline](glossary.md#baseline) because it needs only a mean and a standard
deviation.

## What counts as success

A model passes if its Kupiec p-value is 0.05 or more. The share of trailing 250-day <!-- not-a-claim -->
windows in each [traffic light zone](glossary.md#traffic-light-zones) is reported for
every model, but it is a description, not a pass rule, because the windows overlap.

## What would change the conclusion

- A second price source that disagrees with Yahoo on big days, such as March 2020.
- Whether exceptions bunch together. A test for this was added later; see below.
- A different start date: the 500-day model needs 2010 and 2011 to warm up.

## Changes to this plan

- 2026-12-02, second change set: added a [filtered historical simulation](glossary.md#filtered-historical-simulation) model with
  [GARCH](glossary.md#garch), a 97.5% [expected shortfall (ES)](glossary.md#expected-shortfall-es),
  the [Christoffersen test](glossary.md#christoffersen-test), and a second book with a
  10-year Government of Canada bond. These were in the project plan before any code.
  A model now passes only if both its Kupiec p-value and its Christoffersen conditional
  coverage p-value are 0.05 or more. <!-- not-a-claim -->
- 2026-12-22: added a seven-asset book, scored from 2008-02-20. The same four models and
  pass rule apply. The weights were fixed first. The currency source changed after the
  first run, because Yahoo's dollar price turned out to be a day late
  ([ADR 0006](decisions/0006-seven-assets-and-currency-source.md)). That change made the
  result worse.
- 2026-12-22: added a data agent. Its prompt and the fixed rules were set on 20 practice
  cases. Both were then scored once on 48 test cases drawn with another seed.
- 2026-12-22: added a live forecast. It is judged by the same Kupiec test, after 250
  scored days and not before ([ADR 0007](decisions/0007-live-forecast.md)).
- 2026-12-02, third change set, before any Bloomberg data was seen: planned a fifth
  model that scales past returns by [implied volatility](glossary.md#implied-volatility),
  for the bank book only. It runs only on a Bloomberg terminal ([terminal/](../terminal/README.md))
  and is judged by the same pass rule. Its data checks and their limits are listed in
  [bloomberg_checks.md](bloomberg_checks.md).

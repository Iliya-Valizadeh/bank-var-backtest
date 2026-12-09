# 0004: Refit GARCH every 21 trading days

Date: 2026-12-02. Status: accepted.

## Context

[Filtered historical simulation](../glossary.md#filtered-historical-simulation) needs
[GARCH](../glossary.md#garch) parameters. Fitting them every day on 500 days, for two
books over 3,744 days, takes many minutes and mostly gives the same parameters.

## Options

- Refit every day. Slowest, and closest to what the data allows.
- Refit about once a month (every 21 trading days) and update only the variance each
  day with the last parameters. Much faster.
- Fit once on the whole history. Fast, but it uses future data, so it is not allowed.

## Decision

Refit every 21 trading days on the 500 days before the refit day. Between refits, the
variance is updated each day from the last parameters and the days before. If a fit
does not converge, the last good parameters are kept. A unit test checks that no
forecast uses its own day or later.

## Consequences

A full run takes a few minutes. Daily refits could move a few forecasts; this is
listed in [whats_weak.md](../whats_weak.md).

Update 2026-12-08: `make robustness` now refits every 5 days and every day. Daily refits
changed the bank book from 50 exceptions to 48 and moved the Kupiec p-value from 0.0497
to 0.0965, so the verdict flips. The main results still use 21 days. See
[robustness.md](../robustness.md).

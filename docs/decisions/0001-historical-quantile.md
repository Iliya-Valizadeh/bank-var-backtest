# 0001: Read the historical VaR with linear interpolation

Date: 2026-12-02. Status: accepted.

## Context

[Historical simulation](../glossary.md#historical-simulation) reads the 1% point of <!-- not-a-claim -->
the past returns. With 250 days, that point falls between the second-worst and the
third-worst day, so a rule is needed.

## Options

- Linear interpolation between the two nearest days (numpy's default). Smooth, and
  the same rule works for any window length.
- The third-worst day of 250. Common in banks, slightly more cautious, but it only
  works cleanly when the window times 1% is a whole number. <!-- not-a-claim -->
- The second-worst day. Less cautious.

## Decision

Linear interpolation, through `np.quantile` with its default method.

## Consequences

[VaR](../glossary.md#value-at-risk-var) sits between the second-worst and third-worst losses of the window. The
other rules were tested on 2026-12-08: see [robustness.md](../robustness.md). They move
the 250-day count on the bank book from 47 to 64 and decide some Kupiec verdicts, so the
choice matters.

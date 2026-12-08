# Checks on the checks

Two questions a reviewer should ask of any [backtest](glossary.md#backtest). Do the tests work? Would the
results change if I had made other reasonable choices? The numbers on this page come
from `make robustness` (written to `reports/robustness.json`) and `make eval`.

## Do the tests work?

### Against references

The range of [exception](glossary.md#exception) counts that the
[Kupiec test](glossary.md#kupiec-test) accepts at the 5% level for a 99% [VaR](glossary.md#value-at-risk-var) matches
the ranges usually quoted from Kupiec's paper for 255, 510 and 1,000 days. A test rebuilds the
[traffic light zones](glossary.md#traffic-light-zones) from the exact binomial
distribution: green ends below 95% cumulative probability and red starts at 99.99%. <!-- not-a-claim -->
That gives the same edges as the code, 5 and 10 exceptions in 250 days.

### By simulation

Each test ran on 5,000 made-up histories of 3,744 days, with
exception flags drawn at random from a known truth. A sound test rejects a true model
about 5% of the time at the 5% level, and rejects a wrong one often.

| Simulated truth | Kupiec rejects | Independence rejects | Conditional coverage rejects |
|---|---|---|---|
| Right rate, independent days | 5.7% | 1.6% | 3.1% |
| Too many (half as many again), independent days | 80.1% | 1.8% | 69.4% |
| Right rate, exceptions bunched | 11.5% | 98.1% | 98.4% |

What this shows:

- Kupiec's test is close to its stated size (5.7%) and finds a 50% excess in the rate
  80.1% of the time.
- Christoffersen's independence test almost never gives a false alarm (1.6%), which is
  below the 5% it promises. With exceptions this rare there are few back-to-back
  pairs to count, so the test is cautious. A p-value of 0.7009, like the [GARCH](glossary.md#garch) filtered
  model's, means no bunching was found. It is weak evidence that there is none.
- The same test does find strong bunching, 98.1% of the time when an exception makes
  the next day's exception one in five likely.
- Kupiec's test is fooled a little by bunching: 11.5% false rejections. Clusters make
  the total count swing more than the test assumes.

### From the flags alone

`reports/exceptions.csv` holds a 0 or 1 for each day, book
and model. `make verify` rebuilds every exception count, Kupiec and Christoffersen
p-value and zone count in `reports/metrics.json` from it, with no download. CI runs
it. It cannot rebuild the VaR lines or the [ES](glossary.md#expected-shortfall-es) ratio, which need prices.

## Separate blocks, not overlapping windows

The red-zone counts in the README use every trailing 250-day window, and neighbouring
windows share 249 days. <!-- not-a-claim --> These 14 back-to-back 250-day blocks do not overlap, so each
is a separate look. Bank book, blocks in each zone:

| Model | Green | Amber | Red | Most exceptions in a block |
|---|---|---|---|---|
| Historical, 250 days | 8 | 5 | 1 | 10 |
| Historical, 500 days | 9 | 4 | 1 | 11 |
| Normal, 250 days | 8 | 2 | 4 | 14 |
| GARCH filtered, 500 days | 12 | 2 | 0 | 7 |

The story matches the overlapping windows: the normal [baseline](glossary.md#baseline) is worst and the GARCH
filtered model never reaches red. The 60/40 book is in `reports/metrics.json`.

## Do other choices change the results?

Each variant below is scored on the same 3,744 days. Bank book, exceptions with the
Kupiec p-value in brackets. The 60/40 book is in `reports/robustness.json`.

### How the 1% point of the window is read <!-- not-a-claim -->

Weakness 10. "Linear" is the main result
([ADR 0001](decisions/0001-historical-quantile.md)). "Lower" and "higher" take the real
day just below or above the 1% point. "Excel EXC" is Excel's `PERCENTILE.EXC`. <!-- not-a-claim -->

| Rule | Historical, 250 days | Historical, 500 days |
|---|---|---|
| Linear (used) | 55 (0.007) | 49 (0.0699) |
| Lower | 52 (0.0239) | 44 (0.2944) |
| Higher | 64 (0.0001) | 49 (0.0699) |
| Excel EXC | 47 (0.131) | 44 (0.2944) |

The rule moves the 250-day count from 47 to 64. On the bank book the 250-day model
passes Kupiec only under Excel EXC. On the 60/40 book the 500-day model fails under
"linear" and "higher" and passes under the other two. No rule stops the exceptions
from bunching: the independence p-value stays at or below 0.0007 on both books.

### How often GARCH is refitted

Weakness 5, from [ADR 0004](decisions/0004-garch-refit.md).

| Refit | Bank book | 60/40 book |
|---|---|---|
| Every 21 days (used) | 50 (0.0497) | 51 (0.0348) |
| Every 5 days | 48 (0.0965) | 50 (0.0497) |
| Every day | 48 (0.0965) | 49 (0.0699) |

Refitting every day moves the GARCH filtered model from just failing the Kupiec test
to just passing it, on both books. Its exceptions still do not bunch, and it still
never reaches the red zone. The README's statement that it fails Kupiec holds for the
21-day refit and is not a stable result.

### A GARCH that reacts more to losses

Weakness 4. The [GJR-GARCH](glossary.md#gjr-garch) adds a term, so
a loss raises tomorrow's variance more than a gain of the same size.

| | Bank book | 60/40 book |
|---|---|---|
| Exceptions, GARCH filtered | 50 | 51 |
| Exceptions, GJR filtered | 56 | 57 |
| Kupiec p, GJR filtered | 0.0045 | 0.0029 |
| Days in the red zone, GJR filtered | 62 | 0 |
| VaR change on the next trading day after the biggest gain, GARCH filtered | 68.2% | 111.2% |
| The same, GJR filtered | 15.1% | 32.4% |

The biggest gain in both books was on 2020-03-13. The GJR model reacts much less to
it, as intended, but it breaks more often, fails Kupiec clearly and spends 62 days in
the red zone on the bank book. Fixing the jump after a rally costs coverage here. A
model that is too cautious after a rally is the safer mistake for a risk manager, so
the symmetric GARCH stays in the main results.

## What is still not tested

- There is no formal test of [expected shortfall](glossary.md#expected-shortfall-es). The ES ratio is a count and a ratio,
  with no p-value.
- The Christoffersen independence test is cautious with rare exceptions, as the
  simulation shows. A longer history or a 97.5% VaR, with more exceptions, would
  give it more to count.
- All of this uses one data source. See [whats_weak.md](whats_weak.md).

# 0010: Publish the challenger every weekday

Date: 2026-12-23. Status: accepted.

## Context

The [64-market study](../study_results.md) ended with a promise. If the challenger passed
both tests, it would be published every weekday next to the live model. It passed.

The study's data can't do that job. The returns of the 49 US industries come out weeks late.

## Decision

The challenger forecasts the same seven-asset book as the live model. That way both are
scored on the same days.

It sees the book's own past, the S&P 500 and the VIX. All three are there every evening.
Two inputs of the study are left out, because they compare the 49 industries with each other.

The three models learn from the same 64 markets, once a year, on all earlier years. The
book is never part of what they learn from.

The three steps are the study's. The book is one series, so its line comes from its own
last 500 days and not from a group.

Each line goes into `reports/live/challenger.csv` before Toronto opens. It is never edited.

## Two checks, set before they were run

1. On the practice years, 2000 to 2009, the daily version's loss must be no more than 1% <!-- not-a-claim -->
   above the study's challenger. If it is, I stop and look for other inputs.
2. On the book's own past, from January 2016 to December 18, 2026, the challenger is scored
   once next to the live model. The result is published whatever it is, and nothing is
   changed because of it.

## What the checks said

Both ran on December 23, 2026.

1. The daily version's loss was 0.7% above the study's challenger, so it passed.
2. On the book's past its loss was 5.6% lower than the live model's over 2,678 days. The 95%
   range runs from 11.9% lower to 0.04% lower. It had 28 bad days against 26.8 expected, and
   the live model had 34.

## Consequences

A failed download leaves a gap in the challenger's file. It never stops the live model's
line. The models need new files each year, once the industry data for December is out. Until
then the old ones keep running.

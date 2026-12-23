# Plan for the 64-market study

This page and the code in `study/` were committed before any model was scored on the
test years. The commit date shows it. The [results page](study_results.md) was written later.

## Two questions

1. Can one [VaR](glossary.md#value-at-risk-var) model, taught by 64 markets at once,
   beat a [GARCH](glossary.md#garch) model fitted to each market alone?
2. Does it also make better scenarios for whole books than replaying old days?

The live forecast in this repo uses GARCH today, so the answer decides what runs next
to it.

## Data

| Group | Series | Source |
|---|---|---|
| US stocks | 49 industry portfolios | Kenneth French's data library |
| Currencies | 9 against the US dollar | Federal Reserve |
| Bonds | 3 Treasury bonds of 2, 5 and 10 years, priced from daily yields | Federal Reserve |
| Oil | Brent crude, heating oil and gasoline | US Energy Information Administration |
| Fear index | VIX close, used as an input only | Cboe |

All of it is free and public. `study/panel.py` downloads it.

## Years

- Learning starts in 1970, or when a series starts.
- Practice is 2000 to 2009. I made every choice on this page with these years.
- The test is January 2010 to October 2026. It is scored once.

The learned models are fitted again every January on earlier years only. The rivals are
fitted again every 21 days on their last four or eight years, which helps them.

Currency, bond and oil prices are set before the stock market closes. For them, the stock
and VIX numbers must come from before their own last trading day. Tests change the future
and check that no forecast moves.

## The models

The first rival is GARCH with
[filtered history](glossary.md#filtered-historical-simulation), like the live model. The
second is harder to beat. It lets losses count more than gains, sees the VIX and learns
from eight years. It was the best single classic model in practice.

The challenger works in three steps.

1. Forecast how big tomorrow's move will be. Three models learn this from all 64 series
   together: a straight line, 200 small [decision trees](glossary.md#decision-trees) and
   five small [neural networks](glossary.md#neural-network) that are averaged. They see each
   series' own past moves, the stock market as a whole, the VIX and the forecast of a
   [GJR-GARCH](glossary.md#gjr-garch) model.
2. Read the 1% line from the last 500 days of surprises in the same group. The groups are
   stocks, currencies, bonds, New York oil and Brent, because each is priced at one time.
   Average the three lines with the second rival's line.
3. Correct the line with past misses. If more than 1% of a group broke its lines today,
   the group's lines move out a little tomorrow. If fewer did, they move in.

I also score plain history, a running average, four more GARCH models and a model that
forecasts the 1% line directly. Last, I give the second rival the challenger's steps 2
and 3. What is left between them comes from the learning.

## The score

The main score is the [quantile loss](glossary.md#quantile-loss) of the 99% VaR, divided
by the size of a normal day for that series so that oil and bonds count the same. Losses
are added up for each day first, because markets fall together. A holiday when only one
market is open then counts for little. That leaves
about 4,300 separate days, not 270,000 separate rows. <!-- not-a-claim -->

The challenger is tested in this order. A later test counts only if the one before it
passed.

1. Lower loss than GARCH.
2. Lower loss than the second rival.

A test passes if the 95% interval for the change in loss is fully below zero. The
interval redraws blocks of about 60 days, so a crisis stays in one piece.

These are reported too, whatever they show:

- a joint score for the 97.5% [expected shortfall](glossary.md#expected-shortfall-es)
- the share of days beyond the line, against 1% and 2.5%
- the [Kupiec](glossary.md#kupiec-test), [Christoffersen](glossary.md#christoffersen-test)
  and dynamic quantile tests for every series
- each group of markets, each year, and the result without spring 2020

## The second question

100 made-up books each hold ten random series, some long and some short, with equal risk
in each. A scenario replays one past day across all ten, so things that fell together
still fall together. I compare plain replay with replay rescaled by GARCH, by the
second rival and by the challenger's volatility.

## A side test

Chronos-2 is a large forecasting model from Amazon that was trained on many public
series. It may have seen the test years, so it is reported apart and can't win.

## What practice showed

These numbers picked the settings, so they flatter the challenger. The test decides.

| 2000 to 2009 | Loss against the second rival | Days past the 1% line |
|---|---|---|
| Challenger | 3.3% lower | 1.02% |
| Second rival with steps 2 and 3 | 0.6% lower | 1.00% |
| Second rival | | 1.25% |
| GARCH | 2.0% higher | 1.21% |
| Chronos-2 | 3.6% higher | 1.32% |

For the made-up books, rescaling cut the loss of plain replay by 22% with GARCH, 24% with
the second rival and 25% with the challenger.

Most settings I tried scored within half a point of each other. I kept small models,
because bigger trees did worse and bigger networks did no better.

## What changed before the test

The first draft had three problems. US stocks alone say little about a bank, so I added
currencies, bonds and oil. Plain GARCH was too easy a rival, so I added one that sees the
VIX. Chronos-2 was part of the average, so I took it out.

A last check of the code then found timing mistakes. Step 3 mixed markets that are priced
at different hours, so a stock crash could reach a currency forecast hours too early.
Around holidays a few forecasts saw a stock close they shouldn't have. I fixed both, gave
the second rival eight years to learn from instead of four, and ran practice again. The
challenger's lead over it went from 3.8% to 3.3%. <!-- not-a-claim -->

## If it loses

The result is published either way. If the challenger passes both tests, it will be
published every day next to the live model. If not, the live model stays as it is.

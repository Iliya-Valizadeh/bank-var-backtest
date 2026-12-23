# Glossary

Each technical term has a heading and one plain sentence. Link a term to its heading
the first time it appears in each file. `make check-docs` checks this.

## Value at risk (VaR)

A loss size that the book should beat on most days: a 99% one-day VaR of 2% means a <!-- not-a-claim -->
loss bigger than 2% of the book's value is expected on about 1 day in 100. <!-- not-a-claim -->

## Expected shortfall (ES)

The average loss on the worst days only. A 97.5% ES is the mean loss on the worst 2.5% <!-- not-a-claim -->
of days. It measures how big the losses are on the bad days.

## Exception

A day when the real loss was bigger than that day's VaR.

## Backtest

A check of a model against what really happened next, using only the data the model
could have seen at the time.

## Historical simulation

A VaR model that takes the past few hundred daily returns as the range of what could
happen tomorrow and reads the loss off the worst 1% of them. <!-- not-a-claim -->

## GARCH

A model in which today's market swings set the size of tomorrow's: after a big move,
the next day is expected to be wilder, and calm days slowly bring that back down.

## GJR-GARCH

A [GARCH](#garch) with one extra term, so a loss raises tomorrow's variance more than a
gain of the same size. It is named for Glosten, Jagannathan and Runkle.

## Filtered historical simulation

Historical simulation where each past day is first shrunk or stretched to match how
wild the market is now, using GARCH, so the VaR rises fast when markets turn rough.

## Baseline

A simple method that a better model must beat to be worth its extra parts. Here it is
the VaR you get by assuming returns follow a normal bell curve.

## Kupiec test

A test of whether the share of exception days is too far from the share the model
promised (1% for a 99% VaR) to be bad luck. A small p-value means it is too far. <!-- not-a-claim -->

## Christoffersen test

A test of whether exceptions come in clusters: whether a bad day makes another bad day
more likely tomorrow. A small p-value means they cluster.

## Traffic light zones

The Basel rule that sorts a bank's last 250 days by exception count: green for 0 to
4, amber for 5 to 9 and red for 10 or more.

## Key risk indicator

One number a risk team watches against a limit. It turns amber when it gets close and
red when it goes past.

## Stress scenario

A set of market moves applied to the book in one step to see what it would lose. A replay
uses moves that really happened. A set shock uses round numbers chosen by hand.

## Implied volatility

The size of future daily moves that option prices imply, quoted as a yearly
percentage. It moves as soon as the options market gets nervous, while volatility
measured from past returns catches up only later.

## Basis point

One hundredth of a percent, so 5 basis points is 0.05%. <!-- not-a-claim -->

## Put option

A contract that gives its buyer the right to sell something at a set price later. The one who
sold it must pay if the price falls far enough.

## Delta

How much a position gains or loses when the price under it moves by 1. A delta hedge adds
an opposite position so small moves cancel out.

## Gamma and vega

Gamma is how fast [delta](#delta) changes as the price moves, so it matters on big days.
Vega is how much a [put option](#put-option) gains when the market expects bigger swings.

## Interest rate swap

A deal to swap a fixed interest rate for one that changes. The side that receives the
fixed rate gains when rates fall.

## Full pricing

Also called full revaluation. Working out a position's value again from scratch under each market move, instead of
estimating it from a few sensitivities.

## Profit and loss attribution

A Basel test that asks if the risk model explains the desk's daily results. It compares
the two sets of results with a rank correlation and the largest gap between their curves.

## Credit default swap

Insurance on a company's debt. The buyer pays a premium each quarter and is paid out if the
company defaults. It gains value when the market gets more worried about that company.

## Standardized approach

The fixed recipe regulators give banks for working out market risk capital. The rule sets the
size of every shock and every correlation, so two banks with the same positions get the same number.
It comes from Basel's Fundamental Review of the Trading Book, which most banks call FRTB.

## Curvature

The extra loss an option takes in a big move, on top of what its [delta](#delta) already explains.

## Default risk charge

Capital for the chance that a company fails overnight, which daily price moves don't show.

## Quantile loss

A score for a line that should be crossed on 1% of days. Crossing it costs 99 times more
than sitting the same distance above it. The lowest average score goes to the line that
is right, so nobody can win by drawing it far away. <!-- not-a-claim -->

## Decision trees

A model made of yes or no questions, such as "was yesterday a big fall?". Hundreds of
small trees are added up, and each one fixes part of what the others missed.

## Neural network

A model that mixes its inputs through layers of simple steps, so it can learn curves
that a straight line can't.

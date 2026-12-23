# 0009: Regulatory capital, a credit position and the Fed's market shock

Date: 2026-12-22. Status: accepted. Written and committed before any result was computed.

## Context

A bank's trading book does not get its capital from [VaR](../glossary.md#value-at-risk-var) alone. Canadian banks follow
chapter 9 of OSFI's Capital Adequacy Requirements (2027 version used here). Royal Bank's
[third-quarter 2026 report](https://www.rbc.com/investor-relations/_assets-custom/pdf/2026q3pillar3.pdf)
(table MR1) shows it uses the [standardized approach](../glossary.md#standardized-approach), and that
credit spread and default risk are two of the largest parts. The options and swaps book in
[0008](0008-options-and-swaps-book.md) has neither, so its capital would miss them.

## Decision

A third book, called the desk, holds everything in the options and swaps book plus two
credit positions, set up again at the same size every evening:

| Position | Size | Priced with |
|---|---|---|
| A five-year corporate bond rated Baa, bought at par | US$5 million | US Treasury curve plus a credit spread |
| A five-year [credit default swap](../glossary.md#credit-default-swap) on the same company, protection bought | US$3 million | Constant default intensity, 40% recovery, quarterly premium | <!-- not-a-claim -->

The spread for both is Moody's Baa yield minus the 10-year Treasury yield, each day. No free
daily history of default swap prices exists. All US dollar positions are funded in US dollars,
so only their profit or loss carries currency risk.

Three things are measured:

1. The daily limit: the same 99% VaR and 97.5% [expected shortfall](../glossary.md#expected-shortfall-es) as the main model of 0008 (full
   pricing of 500 past moves, scaled to today's volatility), with the same tests. <!-- not-a-claim -->
2. The capital: the standardized approach on the last day and on every 21st day before it:
   [delta](../glossary.md#delta), vega and [curvature](../glossary.md#curvature) for interest rates, credit spreads,
   shares and currencies, under the low, medium and high correlation cases, plus the
   [default risk charge](../glossary.md#default-risk-charge). The residual risk add-on is zero, because
   plain options, swaps and default swaps are outside it (paragraphs 262 and 264). <!-- not-a-claim -->
3. The Fed's shock: the 2026 severely adverse market shock, applied to the last day's
   desk and split by cause. The Fed gives bonds and default swaps different spread moves, and
   both are used as given.

Choices the rule leaves open: rate and dollar weights are divided by the square root of two
(paragraphs 156 and 200), curvature covers the option only (paragraph 114), the bond's issuer <!-- not-a-claim -->
is an industrial company (bucket 4), and the index is spread over 500 equal names for default risk. <!-- not-a-claim -->

What I expect: the delta hedge will remove the option's delta charge and leave curvature as
one of the largest parts. The Fed's shock will cost more than ten days of expected shortfall
and less than the capital.

## Consequences

- Baa bonds in the Moody's index mature in 20 years or more, so the spread is a stand-in for a <!-- not-a-claim -->
  five-year one.
- The VaR history uses one spread for the bond and the default swap. The gap between them (the
  basis) only moves in the Fed's shock.
- The capital is for a made-up desk. It shows how the rule behaves, not what a bank holds.

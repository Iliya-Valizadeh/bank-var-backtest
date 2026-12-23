# 0006: A book of seven assets, and a different source for currencies

Date: 2026-12-22. Status: accepted.

## Context

The first two books hold bank stocks, with or without one bond. A bank's trading book also
carries currency, commodity and foreign stock risk. Both books also start in 2010, so the
2008 crisis is not in the test.

## Options

- Futures prices for oil and gold. They jump when a contract is rolled, and crude oil
  closed below zero in April 2020, which breaks a percentage return.
- Funds that hold the same things. Their adjusted prices already include the rolls.
- For currencies: Yahoo, the Bank of Canada, or the Federal Reserve.

## Decision

The third book holds bank stocks, US stocks (SPY), the made-up Canada bond, US dollars,
euros, gold (GLD) and a commodity fund (DBC). Everything is turned into Canadian dollars.
The weights were set before any result was seen. It has its own dates and files, from
February 2006, when the commodity fund starts. The first two books keep their numbers.

The first run used Yahoo for currencies. A check against the Bank of Canada showed that
Yahoo's daily US dollar price is filed a day late: since 2012 its moves match the Federal
Reserve's at 0.242 on the same day and at 0.747 when pulled back one day. The Federal
Reserve and the Bank of Canada match at 0.953 on the same day. So the book uses the
Federal Reserve's noon rates, which cover the whole period.

## Consequences

The fix changed the answer. On the late prices the [GARCH](../glossary.md#garch) filtered model passed the
[Kupiec test](../glossary.md#kupiec-test). On the right ones it does not. The noon rate and
the 4 PM close are still a few hours apart, which is listed in
[whats_weak.md](../whats_weak.md).

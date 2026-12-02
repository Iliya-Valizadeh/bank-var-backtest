# 0003: Two books, and a bond priced in full from the benchmark yield

Date: 2026-12-02. Status: accepted.

## Context

The bank stocks alone are one narrow risk. A bank's market risk desk also carries
interest rate risk, so a second book adds a Government of Canada bond. The only free
daily source is the Bank of Canada's 10-year benchmark yield, not a bond price.

## Options

- Duration shortcut: bond return is about minus duration times the yield change.
  Simple, but it drifts when yields move a lot.
- Full repricing of a made-up bond: each day hold a new 10-year par bond, price it the
  next day at the new yield, and add the coupon earned. Exact for that bond.
- A real bond's price history. Not free.

## Decision

Full repricing, with semiannual coupons and the coupon earned over calendar days. The
second book is 60% bank stocks and 40% bond, reset to those weights each day. The
bank-only book is kept so the effect of the bond can be seen. On stock-market days
with no published yield, the last yield is carried forward, so the bond earns only
its coupon that day and every return stays one trading day long.

## Consequences

The bond is close to, but not the same as, the real benchmark bond, which changes from
time to time. See [whats_weak.md](../whats_weak.md).

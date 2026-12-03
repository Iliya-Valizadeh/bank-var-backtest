# 0005: Bloomberg data stays on the terminal

Date: 2026-12-02. Status: accepted.

## Context

York has Bloomberg terminals. Bloomberg data could check the Yahoo prices and test a
model that needs data Yahoo does not have, such as
[implied volatility](../glossary.md#implied-volatility). York's guide says downloaded
data must stay on the terminal it came from
(https://researchguides.library.yorku.ca/c.php?g=679626).

## Options

- Export Bloomberg data and run the repo on it at home. Not allowed by York's terms.
- Use Bloomberg only to read a few numbers by eye. Allowed, but it tests nothing new.
- Bring code to the terminal, run the test there, and take away only pass or fail.

## Decision

The third option. `terminal/` holds a workbook of `BDH` formulas and a Python script.
Both run the whole test on the terminal. Only lines of pass or fail words leave it. A
test checks that those lines hold no numbers. The pass rules were set before any
Bloomberg data was seen.

## Consequences

The public repo can never rerun the Bloomberg results, and it shows no Bloomberg
numbers. Publishing any number from the terminal needs York's written yes first.

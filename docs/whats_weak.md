# What's weak

The full list of limits, with the one that could change the result most at the top.

| Rank | Weakness | How much it could change the result | What was done |
|---|---|---|---|
| 1 | One price source (Yahoo). The adjusted prices are checked only against Yahoo's own closes and dividends. | A wrong price on a big day adds or removes an [exception](glossary.md#exception), and the counts are small. | A self-check flags days where the two disagree by more than 5 [basis points](glossary.md#basis-point). A by-hand check on a Bloomberg terminal is planned ([bloomberg_checks.md](bloomberg_checks.md)). |
| 2 | The bond is made up: each day a new 10-year par bond is priced from the benchmark yield. The real benchmark bond changes every so often, and its true price is not used. | The bond's daily return is close to a real 10-year bond's, but not equal, so the 60/40 book's exceptions could shift by a few. | Full repricing, not a duration shortcut ([ADR 0003](decisions/0003-books-and-bond.md)). |
| 3 | The [GARCH](glossary.md#garch) model treats gains and losses the same, so its [VaR](glossary.md#value-at-risk-var) jumps after a big gain too (2020-03-13). | It can be too cautious right after rallies. A model that reacts more to losses could change its counts. | Not tested yet. |
| 4 | GARCH is refitted every 21 trading days on 500 days, not every day ([ADR 0004](decisions/0004-garch-refit.md)). | Daily refits could move a few forecasts near refit dates. | Not tested yet. |
| 5 | The books are narrow: six correlated bank stocks, with or without one bond, reset to their weights each day. | The results say how these models do on these books, and little about a bank's trading book. | Stated in the README and model card. |
| 6 | On 23 stock-market days the Bank of Canada published no yield, and the last yield is carried forward. | The bond's move on those days lands on the next day instead. | Counted in `reports/metrics.json`. |
| 7 | [Historical simulation](glossary.md#historical-simulation) reads the 1% point with linear interpolation ([ADR 0001](decisions/0001-historical-quantile.md)). <!-- not-a-claim --> | Other common choices, such as the third-worst day of 250, could move a few exception counts. | Not tested yet. |
| 8 | The [traffic light zones](glossary.md#traffic-light-zones) are counted on overlapping 250-day windows, and the [ES](glossary.md#expected-shortfall-es) ratio is a simple check, not a formal test. | Both describe the history but do not test it. | A formal ES test is planned. |
| 9 | The [implied volatility](glossary.md#implied-volatility) test in `terminal/` has not run on a terminal yet. Its Bloomberg field names are not confirmed. | The test could fail to load, or use a different volatility than planned. | The workbook and the script agree on stand-in data, and both match the main repo on Yahoo data. |

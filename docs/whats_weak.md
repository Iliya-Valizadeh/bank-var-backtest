# What's weak

The full list of limits, with the one that could change the result most at the top.

| Rank | Weakness | How much it could change the result | What was done |
|---|---|---|---|
| 1 | One price source (Yahoo). The adjusted prices are checked only against Yahoo's own closes and dividends. | A wrong price on a big day adds or removes an [exception](glossary.md#exception), and the counts are small. | A self-check flags days where the two disagree by more than 5 [basis points](glossary.md#basis-point). A by-hand check on a Bloomberg terminal is planned ([bloomberg_checks.md](bloomberg_checks.md)). |
| 2 | The book is six bank stocks, equal weight, reset to equal each day. It is not a bank's trading book. | The results say how these models do on one narrow, highly correlated book. They say little about other books. | A Government of Canada bond leg is planned next. |
| 3 | Only the share of exceptions is tested. Whether they bunch together is not tested yet. | A model can pass the [Kupiec test](glossary.md#kupiec-test) while its exceptions come in clusters, as they do in March 2020. | The Christoffersen tests are planned next. |
| 4 | [Historical simulation](glossary.md#historical-simulation) reads the 1% point with linear interpolation ([ADR 0001](decisions/0001-historical-quantile.md)). | Other common choices, such as the third-worst day of 250, move [VaR](glossary.md#value-at-risk-var) a little and could move a few exception counts. | Not tested yet. | <!-- not-a-claim -->
| 5 | The [traffic light zones](glossary.md#traffic-light-zones) are counted on overlapping 250-day windows. | Zone counts are not independent, so they describe the history but are not a test. | Stated in the README and the evaluation plan. |
| 6 | No expected shortfall yet. | The size of losses beyond VaR is not measured. | Planned. |

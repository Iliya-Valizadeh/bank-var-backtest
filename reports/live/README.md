# Live forecast

**After 2026-12-31, the book should lose no more than 1.01% on the next trading day, 99 times out of 100.**

Forecasts published: 6. Scored: 5. Limit beaten: 0. That is too few to judge the model. The Basel check needs 250.

The challenger is the model that won the [64-market study](../../docs/study_results.md). Its limit for the same day is 1.25%. Published: 5. Scored: 4. Limit beaten: 0, against 0 for the live model on the same days.

![Each day's return against the limit published before it](live.png)

| Published (UTC) | Data through | 99% limit | Next day | Return | Limit held? | Challenger's limit | Held? |
|---|---|---|---|---|---|---|---|
| 2027-01-01T03:16:33Z | 2026-12-31 | -1.01% |  |  | waiting | -1.25% | waiting |
| 2026-12-31T03:06:01Z | 2026-12-30 | -1.00% | 2026-12-31 | -0.30% | yes | -1.17% | yes |
| 2026-12-30T03:00:57Z | 2026-12-29 | -1.00% | 2026-12-30 | -0.21% | yes | -1.15% | yes |
| 2026-12-25T02:47:10Z | 2026-12-24 | -1.07% | 2026-12-29 | -0.03% | yes | -1.16% | yes |
| 2026-12-23T23:16:13Z | 2026-12-23 | -1.20% | 2026-12-24 | 0.23% | yes | -1.21% | yes |
| 2026-12-22T23:44:58Z | 2026-12-22 | -1.15% | 2026-12-23 | 0.52% | yes | none |  |

Every line is in [forecasts.csv](forecasts.csv) and [challenger.csv](challenger.csv).
Lines are added, never edited, and each one is committed before the Toronto market
opens. Not investment advice.

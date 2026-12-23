# Results of the 64-market study

The question was whether one [VaR](glossary.md#value-at-risk-var) model taught by 64
markets can beat a [GARCH](glossary.md#garch) model fitted to each market alone. It can.

The challenger is an average of four parts: a straight line, small
[decision trees](glossary.md#decision-trees) and small
[neural networks](glossary.md#neural-network) that learn from all 64 series, and the second
rival below, which is a stronger GARCH.

The [plan](study_plan.md), the settings and the code were committed before the test years
were scored. The test ran once, on January 2010 to October 2026.

## The two tests

| The challenger against | Change in loss | 95% interval | Passed |
|---|---|---|---|
| 1. GARCH | 5.1% lower | 2.6% to 8.0% lower | Yes |
| 2. The second rival, which sees the VIX and learns from eight years | 2.7% lower | 1.5% to 3.9% lower | Yes |

Loss here means the [quantile loss](glossary.md#quantile-loss), a score for how well the
line was placed. It is not money. A 5.1% better score does not mean 5.1% less money lost.

Practice had said 5.2% and 3.3%, so most of the lead held up on years the models had
never seen.

![Loss of each model against GARCH](../reports/figures/study.png)

## Every model

| Model | Loss against GARCH | Days past the 1% line | Pass the [Kupiec test](glossary.md#kupiec-test) | Pass the [Christoffersen test](glossary.md#christoffersen-test) | Pass the dynamic quantile test |
|---|---|---|---|---|---|
| **Challenger** | **5.1% lower** | **1.00%** | 60 of 64 | 64 of 64 | 61 of 64 |
| Second rival | 2.5% lower | 1.18% | 56 of 64 | 62 of 64 | 45 of 64 |
| Second rival with steps 2 and 3 | 2.5% lower | 1.02% | 57 of 64 | 63 of 64 | 50 of 64 |
| GARCH | | 1.14% | 63 of 64 | 54 of 64 | 37 of 64 |
| Direct 1% line | 1.8% higher | 1.22% | 50 of 64 | 60 of 64 | 23 of 64 |
| Running average | 2.5% higher | 1.12% | 64 of 64 | 52 of 64 | 23 of 64 |
| Chronos-2, a side test | 4.6% higher | 1.37% | | | |
| Plain history | 21.4% higher | 1.28% | 39 of 64 | 17 of 64 | 2 of 64 |

The last three columns ask if the number of bad days is right, if they come one at a time,
and if they can be predicted. The challenger's strength is the last one. The other GARCH
models are in `reports/study/scores.csv`.

The 97.5% [expected shortfall](glossary.md#expected-shortfall-es) score was better too,
and 2.51% of days went past that line.

## Where the lead comes from

The learning is what helped. The second rival got the challenger's last two steps and its
loss did not move, so the difference left is what the models learned from 64 markets.

Most of the lead came in rough years. The loss was 18.1% lower than GARCH's in 2020 and
12.9% lower in 2011. Without spring 2020 the lead is 3.8%.

The loss fell most on stocks, by 5.8%. It fell by 3.4% on currencies, 2.0% on oil and 0.3% on
bonds.

It beat GARCH in 15 of 17 years and the second rival in 14.

## Scenarios for whole books

| Scenario for 100 made-up books | Loss against plain replay | Days past the 1% line |
|---|---|---|
| Old days as they were | | 1.31% |
| Rescaled with GARCH | 16.8% lower | 1.07% |
| Rescaled with the second rival | 18.2% lower | 1.13% |
| Rescaled with the challenger | 19.2% lower | 1.15% |

Rescaling old days to today's volatility does most of the work. The challenger adds a
little.

## What didn't go its way

- In 2022 it was level with GARCH, and in 2026 so far its loss is 1.2% higher.
- Against the second rival it was level in 2012, 2016 and 2017. Calm years leave little
  to win.
- On bonds it hardly beats GARCH.
- GARCH passes the Kupiec test on three more series.
- Step 3 brought the days past the line from 1.03% to 1.00%. It made the loss slightly
  worse, 5.1% lower than GARCH where the version without it was 5.2% lower.

## Limits

- 49 of the 64 series are US industries. They crash together, so this is closer to four
  tests than to 64.
- The books are made up. No bank holds ten random series in equal amounts.
- The industry data comes out weeks late. A daily version has to run on other prices.
- Chronos-2 may have seen these years in training. It lost anyway.

## What happens next

The plan said a challenger that passes both tests gets published every weekday next to the
live model. It now does, in [reports/live](../reports/live/README.md).

The daily version needs data that is there every evening, so it leaves out two inputs. On the
practice years that made its loss 0.7% higher than the study's version. The limit I set
first was 1%. <!-- not-a-claim -->

Then I scored it once on the live model's own seven-asset book, from January 2016 to December
18, 2026. Its loss was 5.6% lower over 2,678 days. The 95% range runs from 11.9% lower to
0.04% lower, so the lead is only just clear of zero. It had 28 bad days and the live model had
34, with 26.8 expected.

Those years are also inside the study's test. So this shows the daily version works on this
book, and it is not a second proof.

## Check it yourself

`pytest tests/test_study_results.py` rebuilds both tests from the daily losses in
`reports/study/`. `python study/run.py RAW OUT` runs the whole study again from the public
data.

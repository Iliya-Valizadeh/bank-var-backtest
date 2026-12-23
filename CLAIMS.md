# Claims

Every number in this repo's Markdown files has a row here. Each row says where the
number comes from and which command makes that file. `make check-docs` fails if a
number in the docs has no row, or if a row does not match its source.

Small whole numbers (0 to 10), years, dates and version numbers are skipped. To skip
one line by hand, add the comment `<!-- not-a-claim -->` to it.

The model rows list, in order: exceptions, Kupiec p, bunching p, most in 250 days,
red-zone windows and [ES](docs/glossary.md#expected-shortfall-es) ratio. Each value is read from that model's object in
`reports/metrics.json`.

| Claim | Value | Source | Command |
|---|---|---|---|
| [VaR](docs/glossary.md#value-at-risk-var) and [ES](docs/glossary.md#expected-shortfall-es) levels | 99%, 97.5% | `reports/metrics.json#backtest` | `make report` |
| Days scored | 3,744 | `reports/metrics.json#backtest.scored_days` | `make report` |
| Exceptions expected at 99% | 37.4 | `reports/metrics.json#backtest.books.banks.models.hs250.expected` | `make report` |
| Windows | 250 and 500 days | `reports/metrics.json#backtest.windows` | `make report` |
| [GARCH](docs/glossary.md#garch) refit | every 21 days | `reports/metrics.json#backtest.garch_refit_days` | `make report` |
| Trailing 250-day windows | 3,495 | `reports/metrics.json#backtest.trailing_windows` | `make report` |
| Book weights | 60%, 40% | `reports/metrics.json#backtest.books.banks_bond.weights` | `make report` |
| Banks, historical 250 | 55, 0.007, 0.0001, 11, 238, 1.1 | `reports/metrics.json#backtest.books.banks.models.hs250` | `make report` |
| Banks, historical 500 | 49, 0.0699, 0.0004, 12, 259, 1.06 | `reports/metrics.json#backtest.books.banks.models.hs500` | `make report` |
| Banks, normal 250 | 97, 0.0000, 17, 853, 1.29 | `reports/metrics.json#backtest.books.banks.models.normal250` | `make report` |
| Banks, GARCH filtered 500 | 50, 0.0497, 0.7009, 1.02 | `reports/metrics.json#backtest.books.banks.models.fhs500` | `make report` |
| Banks and bond, historical 250 | 58, 0.0018, 12, 342, 1.11 | `reports/metrics.json#backtest.books.banks_bond.models.hs250` | `make report` |
| Banks and bond, historical 500 | 51, 0.0348, 0.0006, 11, 233, 1.06 | `reports/metrics.json#backtest.books.banks_bond.models.hs500` | `make report` |
| Banks and bond, normal 250 | 91, 17, 777, 1.27 | `reports/metrics.json#backtest.books.banks_bond.models.normal250` | `make report` |
| Banks and bond, GARCH filtered 500 | 51, 0.0348, 0.7274, 1.06 | `reports/metrics.json#backtest.books.banks_bond.models.fhs500` | `make report` |
| [Exception](docs/glossary.md#exception) counts the [Kupiec test](docs/glossary.md#kupiec-test) accepts | 27, 49 | `reports/metrics.json#backtest.kupiec_no_reject_range` | `make report` |
| Kupiec ranges usually quoted, checked in a test | 255, 510, 1,000 days | `tests/test_backtest.py` | `make test` |
| Non-overlapping blocks | 14 | `reports/metrics.json#backtest.books.banks.models.hs250.nonoverlapping_250d.blocks` | `make report` |
| Banks, historical 250, blocks in green, amber, red, and most in a block | 8, 5, 1, 10 | `reports/metrics.json#backtest.books.banks.models.hs250.nonoverlapping_250d` | `make report` |
| Banks, historical 500, blocks in green, amber, red, and most in a block | 9, 4, 1, 11 | `reports/metrics.json#backtest.books.banks.models.hs500.nonoverlapping_250d` | `make report` |
| Banks, normal 250, blocks in green, amber, red, and most in a block | 8, 2, 4, 14 | `reports/metrics.json#backtest.books.banks.models.normal250.nonoverlapping_250d` | `make report` |
| Banks, GARCH filtered 500, blocks in green, amber, red, and most in a block | 12, 2, 0, 7 | `reports/metrics.json#backtest.books.banks.models.fhs500.nonoverlapping_250d` | `make report` |
| Simulated histories and their length | 5,000, 3,744 days | `reports/robustness.json#test_calibration` | `make robustness` |
| Tests on a true model, independent days: Kupiec, independence and conditional coverage reject | 5.7%, 1.6%, 3.1% | `reports/robustness.json#test_calibration.scenarios.correct_independent` | `make robustness` |
| Tests on 1.5% exceptions, independent days: same three tests reject | 80.1%, 1.8%, 69.4% | `reports/robustness.json#test_calibration.scenarios.too_many_independent` | `make robustness` |
| Tests on the right rate with bunched exceptions: same three tests reject | 11.5%, 98.1%, 98.4% | `reports/robustness.json#test_calibration.scenarios.correct_rate_bunched` | `make robustness` |
| Banks, historical quantile rules: exceptions and Kupiec p | 55, 0.007, 49, 0.0699, 52, 0.0239, 44, 0.2944, 64, 0.0001, 47, 0.131 | `reports/robustness.json#books.banks.historical_quantile` | `make robustness` |
| Highest independence p across the quantile rules, both books | 0.0007 | `reports/robustness.json#books.banks.historical_quantile` | `make robustness` |
| Banks, GARCH refit every 21, 5 and 1 days: exceptions and Kupiec p | 50, 0.0497, 48, 0.0965 | `reports/robustness.json#books.banks.garch_refit` | `make robustness` |
| Banks and bond, GARCH refit every 21, 5 and 1 days: exceptions and Kupiec p | 51, 0.0348, 50, 0.0497, 49, 0.0699 | `reports/robustness.json#books.banks_bond.garch_refit` | `make robustness` |
| Banks, GJR filtered: exceptions, Kupiec p and red-zone days | 56, 0.0045, 62 | `reports/robustness.json#books.banks.asymmetric_garch` | `make robustness` |
| Banks and bond, GJR filtered: exceptions and Kupiec p | 57, 0.0029 | `reports/robustness.json#books.banks_bond.asymmetric_garch` | `make robustness` |
| Banks, VaR change the day after the biggest gain: GARCH, then GJR | 68.2%, 15.1% | `reports/robustness.json#books.banks.var_change_day_after_biggest_gain_pct` | `make robustness` |
| Banks and bond, VaR change the day after the biggest gain: GARCH, then GJR | 111.2%, 32.4% | `reports/robustness.json#books.banks_bond.var_change_day_after_biggest_gain_pct` | `make robustness` |
| Daily returns used | 4,244 | `reports/metrics.json#data.return_days` | `make report` |
| Days with the yield carried forward | 23 | `reports/metrics.json#data.days_yield_carried_forward` | `make report` |
| Adjustment check tolerance | 5 basis points | `reports/metrics.json#data.adjustment_check_tolerance_bp` | `make report` |
| Daily move treated as a data error | 25% | `src/bank_var/prices.py` | none (a setting) |
| Seven assets: days scored | 4,613 | `reports/multi_asset.json#scored_days` | `make multi` |
| Seven assets: bad days expected | 46.1 | `reports/multi_asset.json#models.fhs500.expected` | `make multi` |
| Seven assets: count the Kupiec test accepts | 34, 59 | `reports/multi_asset.json#kupiec_no_reject_range` | `make multi` |
| Seven assets, historical 250: bad days, most in 250 days, red-zone days, ES ratio | 78, 13, 430, 1.09, 0.0000 | `reports/multi_asset.json#models.hs250` | `make multi` |
| Seven assets, historical 500 | 72, 0.0004, 19, 440, 1.07, 0.0000 | `reports/multi_asset.json#models.hs500` | `make multi` |
| Seven assets, normal 250 | 104, 0.0000, 15, 697, 1.22 | `reports/multi_asset.json#models.normal250` | `make multi` |
| Seven assets, GARCH filtered 500 | 61, 0.036, 0.2555, 8, 1.04 | `reports/multi_asset.json#models.fhs500` | `make multi` |
| Seven assets, GARCH filtered on Yahoo's late dollar price | 56, 0.1523 | `reports/multi_asset.json#data.us_dollar_check.main_model_on_yahoo_usd` | `make multi` |
| US dollar moves: Federal Reserve against the Bank of Canada | 0.953 | `reports/multi_asset.json#data.us_dollar_check.bank_of_canada_same_day` | `make multi` |
| US dollar moves: Federal Reserve against Yahoo, same day and pulled back a day | 0.242, 0.747 | `reports/multi_asset.json#data.us_dollar_check` | `make multi` |
| Loss in a repeat of the 2020 crash | 15.81% | `reports/multi_asset.json#stress.Covid crash, 2020` | `make multi` |
| Bank stocks: share of money | 35% | `reports/multi_asset.json#weights.bank_stocks` | `make multi` |
| Bank stocks: share of risk | 57.83% | `reports/multi_asset.json#latest.risk_share_pct.bank_stocks` | `make multi` |
| Simulated 10-day limit: periods and expected | 411, 4.1 | `reports/multi_asset.json#simulated_10_day` | `make multi` |
| Agent practice cases | 20 | `reports/agent_tune.json#agent.cases` | `python -m bank_var.data_agent --split tune` |
| Agent test cases | 48 | `reports/agent_test.json#agent.cases` | `make agent` |
| Options book: days scored | 4,604 | `reports/options_book.json#scored_days` | `make options` |
| Options book: range the Kupiec test accepts | 34 to 59 | `reports/options_book.json#kupiec_no_reject_range` | `make options` |
| Options book: bad days expected | 46.0 | `reports/options_book.json#models.full.expected` | `make options` |
| Options book, [delta](docs/glossary.md#delta) only: bad days, Kupiec p, bunching p, most in 250 days, red-zone days | 167, 0.0000, 0.0000, 28, 1,700 | `reports/options_book.json#models.delta` | `make options` |
| Options book, delta-gamma-vega | 64, 0.0120, 0.0730, 11, 63 | `reports/options_book.json#models.delta_gamma_vega` | `make options` |
| Options book, [full pricing](docs/glossary.md#full-pricing) | 44, 0.7608, 0.0084, 9, 0 | `reports/options_book.json#models.full` | `make options` |
| Options book, full pricing scaled | 44, 0.7608, 0.0084, 7, 0 | `reports/options_book.json#models.full_scaled` | `make options` |
| Options book, delta only: shortfall test p | 0.0005 | `reports/options_book.json#models.delta.es_test.p` | `make options` |
| Options book, delta-gamma-vega: shortfall test p | 0.0635 | `reports/options_book.json#models.delta_gamma_vega.es_test.p` | `make options` |
| Options book, full pricing: shortfall test p | 0.8381 | `reports/options_book.json#models.full.es_test.p` | `make options` |
| Options book, full pricing scaled: shortfall test p | 0.9000 | `reports/options_book.json#models.full_scaled.es_test.p` | `make options` |
| Options book, bad days shared by the two full pricing models | 23 | `reports/options_book_daily.csv` | `make options` |
| Options book, loss on the worst day, 2020-03-16, in Canadian dollars | 548,774 | `reports/options_book.json#worst_day.result` | `make options` |
| Options book, limits on the worst day: delta, scaled | 36,065 and 803,662 | `reports/options_book.json#worst_day.var` | `make options` |
| Options book, worst day by cause: gamma, vega | 222,813 and 371,737 | `reports/options_book.json#worst_day.by_cause` | `make options` |
| Attribution test, delta: green, amber and red blocks of 18 | 11, 4, 3 | `reports/options_book.json#attribution.delta` | `make options` |
| Attribution test, delta-gamma-vega: green blocks of 18 | 18 | `reports/options_book.json#attribution.delta_gamma_vega` | `make options` |
| Desk: days scored | 4,604 | `reports/desk.json#scored_days` | `make desk` |
| Desk: bad days, expected, Kupiec p, bunching p | 44, 46.0, 0.7608, 0.4428 | `reports/desk.json#daily` | `make desk` |
| Desk: limit for the next day and ten-day shortfall, in Canadian dollars | 404,567 and 1,232,545 | `reports/desk.json#last_evening` | `make desk` |
| Desk: loss in the Fed's 2026 shock, in Canadian dollars | 2,415,738 | `reports/desk.json#last_evening.fed_shock.result` | `make desk` |
| Desk: capital, in Canadian dollars | 2,501,851 | `reports/desk.json#last_evening.capital.total` | `make desk` |
| Desk: share of the capital from [curvature](docs/glossary.md#curvature) | 42.5% | `reports/desk.json#last_evening.index_curvature_share_pct` | `make desk` |
| Desk: share of the bond covered, and share of its credit loss paid back in the Fed's shock | 60%, 23.2% | `reports/desk.json#last_evening` | `make desk` |
| Desk: dates with capital, highest over lowest capital, highest over lowest daily limit | 220, 1.5, 30.9 | `reports/desk.json#through_time` | `make desk` |
| Agent: errors found, planted, false alarms | 27, 35, 1 | `reports/agent_test.json#agent` | `make agent` |
| Agent: clean tables left alone, clean tables | 12, 13 | `reports/agent_test.json#agent` | `make agent` |
| Fixed rules: errors found, planted, false alarms | 33, 35, 17 | `reports/agent_test.json#rules` | `make agent` |
| Fixed rules: clean tables left alone, clean tables | 11, 13 | `reports/agent_test.json#rules` | `make agent` |
| Agent on the practice cases: errors found and planted | 14, 15 | `reports/agent_tune.json#agent` | `python -m bank_var.data_agent --split tune` |
| Study: industries, series, bond terms in years | 49, 64, 10 | `study/panel.py` | `python study/run.py RAW OUT --practice` |
| Study: trees, days of surprises, books | 200, 500, 100 | `study/run.py` | `python study/run.py RAW OUT --practice` |
| Study: average days in a redrawn block | 60 | `study/score.py` | `python study/run.py RAW OUT --practice` |
| Study: level of the interval, share beyond the lower line | 95%, 2.5% | `docs/study_plan.md` | set in the plan |
| Study, practice: challenger's loss against the second rival, share of days past the line | 3.3%, 1.02% | `reports/study/practice.json#rows.challenger` | `python study/run.py RAW OUT --practice` |
| Study, practice: second rival's share of days past the line | 1.25% | `reports/study/practice.json#rows.second_rival` | `python study/run.py RAW OUT --practice` |
| Study, practice: GARCH's loss against the second rival, share of days past the line | 2.0%, 1.21% | `reports/study/practice.json#rows.garch` | `python study/run.py RAW OUT --practice` |
| Study, practice: Chronos-2's loss against the second rival, share of days past the line | 3.6%, 1.32% | `reports/study/practice.json#rows.chronos2` | `python study/run.py RAW OUT --practice` |
| Study, practice: second rival with the challenger's last two steps, loss and share of days past the line | 0.6%, 1.00% | `reports/study/practice.json#rows.second_rival_with_steps_2_and_3` | `python study/run.py RAW OUT --practice` |
| Study, practice: books, loss under plain replay with GARCH, the second rival and the challenger | 22%, 24%, 25% | `reports/study/practice.json#books.loss_vs_plain_replay_percent` | `python study/run.py RAW OUT --practice` |
| Study, practice: challenger's loss against GARCH | 5.2% | `reports/study/practice.json#rows.challenger` | `python study/run.py RAW OUT --practice` |
| Study, test: challenger's loss against GARCH, ends of the 95% interval | 5.1%, 2.6%, 8.0% | `reports/study/summary.json#tests.garch1000` | `python study/summary.py reports/study` |
| Study, test: challenger's loss against the second rival, ends of the interval | 2.7%, 1.5%, 3.9% | `reports/study/summary.json#tests.gjrx2000` | `python study/summary.py reports/study` |
| Study, test: challenger's lead over GARCH without spring 2020 | 3.8% | `reports/study/summary.json#tests.garch1000` | `python study/summary.py reports/study` |
| Study, test: challenger against GARCH in 2020, 2011 and 2026 | 18.1%, 12.9%, 1.2% | `reports/study/summary.json#years_vs_rivals_percent` | `python study/summary.py reports/study` |
| Study, test: years with a lower loss than GARCH and than the second rival, years | 15, 14, 17 | `reports/study/summary.json#years` | `python study/summary.py reports/study` |
| Study, test: challenger against GARCH on stocks, currencies, oil and bonds | 5.8%, 3.4%, 2.0%, 0.3% | `reports/study/summary.json#groups_vs_garch_percent` | `python study/summary.py reports/study` |
| Study, test: share of days past the 1% line: challenger, without step 3, second rival, second rival with steps 2 and 3, GARCH | 1.00%, 1.03%, 1.18%, 1.02%, 1.14% | `reports/study/summary.json#models` | `python study/summary.py reports/study` |
| Study, test: share of days past the 1% line: direct line, running average, plain history | 1.22%, 1.12%, 1.28% | `reports/study/summary.json#models` | `python study/summary.py reports/study` |
| Study, test: loss against GARCH: without step 3, second rival, direct line, running average, plain history | 5.2%, 2.5%, 1.8%, 2.5%, 21.4% | `reports/study/summary.json#models` | `python study/summary.py reports/study` |
| Study, test: series that pass Kupiec, in table order | 60, 56, 57, 63, 50, 64, 39 | `reports/study/summary.json#models` | `python study/summary.py reports/study` |
| Study, test: series that pass Christoffersen, in table order | 64, 62, 63, 54, 60, 52, 17 | `reports/study/summary.json#models` | `python study/summary.py reports/study` |
| Study, test: series that pass the dynamic quantile test, in table order | 61, 45, 50, 37, 23, 23, 2 | `reports/study/summary.json#models` | `python study/summary.py reports/study` |
| Study, test: challenger's share of days past the 97.5% line | 2.51% | `reports/study/summary.json#models` | `python study/summary.py reports/study` |
| Study, test: books: loss under plain replay with GARCH, the second rival and the challenger | 16.8%, 18.2%, 19.2% | `reports/study/summary.json#books` | `python study/summary.py reports/study` |
| Study, test: books: share of days past the line for plain replay, GARCH, the second rival and the challenger | 1.31%, 1.07%, 1.13%, 1.15% | `reports/study/summary.json#books` | `python study/summary.py reports/study` |
| Study, test: Chronos-2's loss against GARCH, share of days past the line | 4.6%, 1.37% | `reports/study/summary.json#chronos2` | `python study/summary.py reports/study` |
| Daily challenger, practice: loss above the study's challenger | 0.7% | `reports/study/daily_practice.json#daily_loss_vs_study_percent` | `python study/daily_train.py RAW BOOK_FILE OUT_FOLDER` |
| Daily challenger, live book's past: days, loss against the live model, ends of the 95% interval | 2,678, 5.6%, 11.9%, 0.04% | `reports/study/daily_check.json` | `python study/daily_check.py` |
| Daily challenger, live book's past: bad days, live model's bad days, bad days expected | 28, 34, 26.8 | `reports/study/daily_check.json` | `python study/daily_check.py` |

Example row, for the format only:
`| Test AUC | 0.58 (0.55 to 0.61) | reports/metrics.json#auc | make eval |`

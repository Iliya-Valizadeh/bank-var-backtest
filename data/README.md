# Data

`raw/` holds the prices that `make report` fetches from Yahoo Finance. Git ignores it,
so no raw prices are committed. Each run writes the hash of the file it used to
`reports/metrics.json`.

# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and each release matches a
git tag.

## [Unreleased]

### Added

- Project skeleton generated from `ds-project-standard`.
- Price fetch from Yahoo Finance with a cache, a file hash and data checks.
- Historical (250 and 500 days) and normal [VaR](docs/glossary.md#value-at-risk-var), with a rolling forecast that uses only
  past days.
- Exceptions, the [Kupiec test](docs/glossary.md#kupiec-test) and Basel zones, with tests for each.
- `make report` writes `reports/metrics.json` and one chart. `make demo` runs offline.

### Removed

- The template's worked example and its ML Test Score page, which described that
  example and not this project.

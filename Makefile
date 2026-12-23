# One command for each step. CI runs the same targets.
# Every target runs inside the uv environment, so no global installs are needed.

PKG := bank_var
RUN := uv run
DOCS := README.md CLAIMS.md CHANGELOG.md $(wildcard MODEL_CARD.md DATASHEET.md) docs

.PHONY: setup lint test eval robustness multi options desk r-check pack agent live verify report demo check-docs all

setup:
	uv sync

lint:
	$(RUN) ruff check .
	$(RUN) ruff format --check .
	$(RUN) mypy

test:
	$(RUN) pytest

eval:
	$(RUN) python -m $(PKG).evaluate

# Tests of the tests and the sensitivity runs. Slow: GARCH is refitted every day once.
robustness:
	$(RUN) python -m $(PKG).robustness

# Seven assets: backtest, stress scenarios, then the Excel and PowerPoint risk pack.
multi:
	$(RUN) python -m $(PKG).multi_asset

# A sold option, a swap and a currency forward under four risk models.
options:
	$(RUN) python -m $(PKG).options_book

# The desk with credit risk: daily limit, OSFI capital and the Fed's market shock.
desk:
	$(RUN) python -m $(PKG).desk

# Recompute the desk's capital and tests in R and compare. Needs R with jsonlite.
r-check:
	Rscript r/challenger.R reports

pack:
	$(RUN) python -m $(PKG).risk_pack

# Score the data quality agent on the test cases. Needs GEMINI_API_KEY and `make multi` first.
agent:
	$(RUN) python -m $(PKG).data_agent --split test

# Publish the next trading day's loss limit and score the last one. CI runs it on weekdays.
# The challenger goes first. If it fails, the live model's line still goes out.
live:
	-$(RUN) python study/daily_publish.py
	$(RUN) python -m $(PKG).live

# Rebuild the published flag-based numbers from reports/exceptions.csv. No download.
verify:
	$(RUN) python -m $(PKG).verify

report: eval robustness multi options desk pack

demo:
	$(RUN) python -m $(PKG).demo

check-docs:
	$(RUN) python tools/writing_style_check.py $(DOCS)
	$(RUN) python tools/claims_check.py $(DOCS)
	$(RUN) python tools/readability_check.py --glossary docs/glossary.md $(DOCS)
	$(RUN) python tools/links_check.py $(DOCS)
	$(RUN) python tools/readme_sections.py check README.md
	$(RUN) python tools/readme_sections.py repo-map README.md --check

all: setup lint test eval robustness verify demo check-docs

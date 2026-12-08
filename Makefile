# One command for each step. CI runs the same targets.
# Every target runs inside the uv environment, so no global installs are needed.

PKG := bank_var
RUN := uv run
DOCS := README.md CLAIMS.md CHANGELOG.md $(wildcard MODEL_CARD.md DATASHEET.md) docs

.PHONY: setup lint test eval robustness verify report demo check-docs all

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

# Rebuild the published flag-based numbers from reports/exceptions.csv. No download.
verify:
	$(RUN) python -m $(PKG).verify

report: eval robustness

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

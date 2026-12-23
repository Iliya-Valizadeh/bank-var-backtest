"""Check the published results against the files that are committed with them.

Two checks, both with no download and no GARCH refit (it takes seconds):

1. `reports/exceptions.csv` holds a 0/1 flag for each day, book and model. The
   exception counts, Kupiec and Christoffersen p-values, Basel zones and the rest of
   the flag-based numbers in `reports/metrics.json` are rebuilt from it and compared.
2. If `data/raw/` holds the price and yield files, their SHA-256 hashes are compared
   with the ones in `metrics.json`. A match means a rerun used the same input.

Run with `make verify`. It exits 1 when a published number does not match.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from bank_var import backtest, boc, desk, evaluate, options_book, prices
from bank_var.var_models import VAR_LEVEL

REPORTS = Path("reports")


def read_flags(path: Path) -> pd.DataFrame:
    """The exception flags as booleans, indexed by date."""
    return pd.read_csv(path, index_col="date", parse_dates=True).astype(bool)


def check_flags(metrics: dict[str, Any], flags: pd.DataFrame) -> list[str]:
    """Rebuild the flag-based numbers for every book and model; list each mismatch."""
    problems: list[str] = []
    scored = metrics["backtest"]["scored_days"]
    if len(flags) != scored:
        problems.append(f"exceptions.csv has {len(flags)} days, metrics.json says {scored}")
    for book, body in metrics["backtest"]["books"].items():
        for model, published in body["models"].items():
            column = f"{book}_{model}"
            if column not in flags:
                problems.append(f"{column}: no column in exceptions.csv")
                continue
            rebuilt = backtest.flag_stats(flags[column], VAR_LEVEL)
            for key, value in rebuilt.items():
                if published.get(key) != value:
                    problems.append(
                        f"{column}.{key}: published {published.get(key)}, rebuilt {value}"
                    )
    low, high = backtest.kupiec_range(scored, VAR_LEVEL)
    if metrics["backtest"]["kupiec_no_reject_range"] != [low, high]:
        problems.append("kupiec_no_reject_range does not match a rebuild")
    return problems


def as_book(multi: dict[str, Any]) -> dict[str, Any]:
    """The seven-asset results in the shape `check_flags` reads."""
    return {
        "backtest": {
            "scored_days": multi["scored_days"],
            "kupiec_no_reject_range": multi["kupiec_no_reject_range"],
            "books": {"multi_asset": {"models": multi["models"]}},
        }
    }


def check_multi_asset(reports: Path) -> list[str]:
    """Rebuild the seven-asset test results, when that run has been published."""
    results = reports / "multi_asset.json"
    if not results.exists():
        return []
    multi = json.loads(results.read_text(encoding="utf-8"))
    flags = read_flags(reports / "multi_asset_exceptions.csv")
    print(f"flags: rebuilt {flags.shape[1]} columns over {len(flags)} days, seven-asset book")
    return check_flags(as_book(multi), flags)


def check_options_book(reports: Path) -> list[str]:
    """Rebuild the options book results from its daily file. The simulated p-value is skipped."""
    results = reports / "options_book.json"
    if not results.exists():
        return []
    published = json.loads(results.read_text(encoding="utf-8"))
    table = pd.read_csv(reports / "options_book_daily.csv", index_col="date", parse_dates=True)
    print(f"options book: rebuilt {len(options_book.MODELS)} models over {len(table)} days")
    for body in published["models"].values():
        body.pop("es_test")
    rebuilt = {
        "scored_days": len(table),
        "models": options_book.judge(table),
        "worst_day": options_book.worst_day(table),
        "attribution": {
            name: options_book.attribution(table["result"].to_numpy(), simple)
            for name, simple in options_book.explained(table).items()
        },
    }
    return [
        f"options book: {key} does not match a rebuild"
        for key, value in rebuilt.items()
        if published[key] != value
    ]


def check_desk(reports: Path) -> list[str]:
    """Rebuild the desk's daily tests and its capital. The simulated p-value is skipped."""
    results = reports / "desk.json"
    if not results.exists():
        return []
    published = json.loads(results.read_text(encoding="utf-8"))
    table = pd.read_csv(reports / "desk_daily.csv", index_col="date", parse_dates=True)
    history = pd.read_csv(reports / "desk_capital.csv", index_col="date")
    inputs = pd.read_csv(reports / "desk_sensitivities.csv")
    print(f"desk: rebuilt {len(table)} days and the capital from {len(inputs)} sensitivities")
    published["daily"].pop("es_test")
    rebuilt = {
        "daily": (published["daily"], desk.judge(table)),
        "capital": (
            published["last_evening"]["capital"],
            desk.rounded(desk.capital_from(inputs)),
        ),
        "through_time": (published["through_time"], desk.compare_through_time(history, table)),
    }
    return [
        f"desk: {k} does not match a rebuild" for k, (old, new) in rebuilt.items() if old != new
    ]


def check_hashes(metrics: dict[str, Any], price_file: Path, yield_file: Path) -> list[str]:
    """Compare local raw files with the hashes the published run recorded."""
    problems = []
    for label, path, key in (
        ("prices", price_file, "sha256"),
        ("yields", yield_file, "bond_sha256"),
    ):
        if path.exists() and prices.fingerprint(path) != metrics["data"][key]:
            problems.append(f"{label}: {path} is not the file the published run used")
    return problems


def main(reports: Path = REPORTS) -> int:
    metrics = json.loads((reports / "metrics.json").read_text(encoding="utf-8"))
    flags = read_flags(reports / evaluate.EXCEPTIONS_FILE)
    problems = check_flags(metrics, flags)
    print(f"flags: rebuilt {flags.shape[1]} columns over {len(flags)} days from exceptions.csv")
    problems += check_multi_asset(reports)
    problems += check_options_book(reports)
    problems += check_desk(reports)
    present = [p for p in (prices.CACHE, boc.CACHE) if p.exists()]
    problems += check_hashes(metrics, prices.CACHE, boc.CACHE)
    if present:
        print(f"hashes: checked {len(present)} raw file(s) in data/raw/")
    else:
        print("hashes: no raw files in data/raw/ (run `make report` to fetch them)")
    for line in problems:
        print(f"MISMATCH {line}")
    print("verify: all published numbers match" if not problems else "verify: FAILED")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from bank_var import boc, evaluate, prices, verify

REPORTS = Path(__file__).resolve().parent.parent / "reports"


def _published() -> tuple[dict[str, Any], pd.DataFrame]:
    metrics = json.loads((REPORTS / "metrics.json").read_text(encoding="utf-8"))
    return metrics, verify.read_flags(REPORTS / evaluate.EXCEPTIONS_FILE)


def test_committed_exception_flags_rebuild_every_flag_based_number() -> None:
    """The flags in reports/exceptions.csv give back the committed metrics, with no data."""
    metrics, flags = _published()
    assert verify.check_flags(metrics, flags) == []
    assert flags.shape == (metrics["backtest"]["scored_days"], 8)


def test_a_changed_flag_is_caught() -> None:
    metrics, flags = _published()
    column = "banks_hs250"
    flags.loc[flags.index[100], column] = not flags.loc[flags.index[100], column]
    problems = verify.check_flags(metrics, flags)
    assert any(p.startswith(f"{column}.exceptions") for p in problems)


def test_a_missing_column_or_short_file_is_caught() -> None:
    metrics, flags = _published()
    problems = verify.check_flags(metrics, flags.drop(columns="banks_fhs500").iloc[:-5])
    assert any("banks_fhs500: no column" in p for p in problems)
    assert any("days" in p for p in problems)


def test_hash_check_only_complains_about_files_that_exist_and_differ(tmp_path: Path) -> None:
    price_file, yield_file = tmp_path / "p.csv", tmp_path / "y.csv"
    metrics = {"data": {"sha256": "a" * 64, "bond_sha256": "b" * 64}}
    assert verify.check_hashes(metrics, price_file, yield_file) == []
    price_file.write_text("date,ticker\n", encoding="utf-8")
    assert len(verify.check_hashes(metrics, price_file, yield_file)) == 1
    metrics["data"]["sha256"] = prices.fingerprint(price_file)
    assert verify.check_hashes(metrics, price_file, yield_file) == []


def test_main_passes_on_the_committed_reports(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(prices, "CACHE", tmp_path / "none_p.csv")
    monkeypatch.setattr(boc, "CACHE", tmp_path / "none_y.csv")
    assert verify.main(REPORTS) == 0
    assert "all published numbers match" in capsys.readouterr().out


def test_main_fails_when_a_published_number_is_wrong(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(prices, "CACHE", tmp_path / "none_p.csv")
    monkeypatch.setattr(boc, "CACHE", tmp_path / "none_y.csv")
    metrics, flags = _published()
    metrics["backtest"]["books"]["banks"]["models"]["hs250"]["kupiec_p"] = 0.5
    (tmp_path / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    flags.rename_axis("date").to_csv(tmp_path / evaluate.EXCEPTIONS_FILE)
    assert verify.main(tmp_path) == 1
    assert "MISMATCH banks_hs250.kupiec_p" in capsys.readouterr().out


def test_a_changed_seven_asset_flag_is_caught(tmp_path: Path) -> None:
    assert verify.check_multi_asset(tmp_path) == []
    assert verify.check_multi_asset(verify.REPORTS) == []
    text = (verify.REPORTS / "multi_asset.json").read_text(encoding="utf-8")
    (tmp_path / "multi_asset.json").write_text(text, encoding="utf-8")
    flags = pd.read_csv(verify.REPORTS / "multi_asset_exceptions.csv")
    flags["multi_asset_fhs500"] = 1 - flags["multi_asset_fhs500"]
    flags.to_csv(tmp_path / "multi_asset_exceptions.csv", index=False)
    assert any("multi_asset_fhs500" in line for line in verify.check_multi_asset(tmp_path))

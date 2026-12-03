"""Tests for the terminal kit: the standalone script and the Excel workbook builder.

The script cannot import the package (only one file goes to the terminal), so these
tests check that its copies of the models and tests give the package's numbers.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook
from openpyxl.worksheet.formula import ArrayFormula

from bank_var import backtest
from bank_var import var_models as vm

TERMINAL = Path(__file__).resolve().parents[1] / "terminal"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, TERMINAL / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


iv = _load("iv_var")
mw = _load("make_workbook")


def _assets(days: int = 700, seed: int = 3) -> tuple[np.ndarray, np.ndarray]:
    """Six correlated bank returns and an implied vol path for each."""
    rng = np.random.default_rng(seed)
    common = rng.standard_normal((days, 1))
    assets = 0.01 * (0.7 * common + 0.7 * rng.standard_normal((days, 6)))
    vol = 20 * np.exp(0.2 * rng.standard_normal((days, 6)))
    return assets, vol


def test_historical_and_normal_match_the_package() -> None:
    book = pd.Series(np.random.default_rng(1).standard_t(4, 400) / 100)
    for window in (50, 250):
        ours = iv.rolling(book.to_numpy(), window, iv.empirical)
        np.testing.assert_allclose(ours, vm.rolling_historical(book, window).to_numpy())
    ours = iv.rolling(book.to_numpy(), 250, iv.normal)
    np.testing.assert_allclose(ours, vm.rolling_normal(book, 250).to_numpy())


def test_coverage_tests_match_the_package() -> None:
    flags = np.random.default_rng(2).random(1500) < 0.015
    n_exc, n_obs = int(flags.sum()), int(flags.size)
    assert iv.kupiec(n_exc, n_obs) == pytest.approx(backtest.kupiec_pof(n_exc, n_obs, 0.99))
    chris = backtest.christoffersen(pd.Series(flags), 0.99)
    p_ind, p_cc = iv.christoffersen(flags.astype(int))
    assert (p_ind, p_cc) == pytest.approx((chris["p_ind"], chris["p_cc"]))


def test_constant_implied_vol_gives_plain_historical_simulation() -> None:
    assets, _ = _assets()
    flat = np.full_like(assets, 18.0)
    ours = iv.implied_vol_hs(assets, flat, 500)
    plain = iv.rolling(assets.mean(axis=1), 500, iv.empirical)
    np.testing.assert_allclose(ours, plain, rtol=1e-12, equal_nan=True)


def test_var_moves_with_todays_implied_vol() -> None:
    assets, vol = _assets()
    base = iv.implied_vol_hs(assets, vol, 500)
    doubled = vol.copy()
    doubled[600] *= 2  # the implied vol at the close before day 600
    out = iv.implied_vol_hs(assets, doubled, 500)
    np.testing.assert_allclose(out[600], 2 * base[600])
    np.testing.assert_allclose(out[550], base[550])


def test_implied_vol_model_never_looks_ahead() -> None:
    assets, vol = _assets()
    base = iv.implied_vol_hs(assets, vol, 500)
    t = 620
    changed_assets, changed_vol = assets.copy(), vol.copy()
    changed_assets[t:] *= -3  # returns from day t on
    changed_vol[t + 1 :] *= 5  # implied vol from the close of day t on
    out = iv.implied_vol_hs(changed_assets, changed_vol, 500)
    np.testing.assert_array_equal(out[: t + 1], base[: t + 1])


def test_run_prints_only_pass_or_fail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assets, vol = _assets(days=640)
    index = np.vstack([np.full(6, 100.0), 100 * np.cumprod(1 + assets, axis=0)])
    vols = np.vstack([vol, vol[-1:]])  # one row per date
    frame = pd.DataFrame(
        {"date": pd.bdate_range("2020-01-01", periods=len(index)).strftime("%Y-%m-%d")}
    )
    for k, bank in enumerate(iv.BANKS):
        frame[f"tr_{bank}"] = index[:, k]
        frame[f"iv_{bank}"] = vols[:, k]
    frame["iv_filled"] = 0
    frame["extra"] = "ignored"  # the Calc sheet has many more columns
    path = tmp_path / "calc.csv"
    frame.to_csv(path, index=False)
    monkeypatch.chdir(tmp_path)

    lines = iv.run(str(path), port=2.0)

    assert lines[0].endswith("pass") and lines[3].endswith("pass")  # D1, D4
    assert any(line.startswith("ivhs500: ") for line in lines)
    assert lines[-1].startswith("P1 ")
    for line in lines:  # no Bloomberg-derived number may leave the terminal
        assert not re.search(r"\d\.\d", line)
        assert line.endswith(("pass", "fail", "yes", "no", "not run"))
    assert "STAYS ON THE TERMINAL" in capsys.readouterr().out
    assert len((tmp_path / iv.LOG).read_text(encoding="utf-8").splitlines()) == len(lines)


def test_workbook_has_the_pulls_and_formulas(tmp_path: Path) -> None:
    path = tmp_path / "iv_var.xlsx"
    mw.build(path)
    wb = load_workbook(path)
    assert wb.sheetnames == ["Read me", "Summary", "Settings", "Pull", "Calc"]
    pull = wb["Pull"]
    formulas = [str(pull.cell(3, 2 * k + 1).value) for k in range(12)]
    assert all(f.startswith("=BDH(Settings!$B$") for f in formulas)
    assert wb["Settings"]["B3"].value == mw.TR_FIELD
    assert wb["Settings"]["B4"].value == mw.IV_FIELD
    calc = wb["Calc"]
    first = mw.SCORED
    assert calc[f"{mw.RISK['hs250'][0]}{first - 1}"].value is None  # nothing before scoring
    cell = calc[f"{mw.RISK['ivhs500'][0]}{first}"].value
    assert isinstance(cell, ArrayFormula)
    # The window is the 500 days before, scaled by implied vol at the close before.
    assert f"$H{first - 1}*V{first - 500}:V{first - 1}" in str(cell.text)
    summary = wb["Summary"]
    shared = [str(summary[f"A{r}"].value) for r in range(16, 25)]
    assert shared[0].startswith('="D1 ') and shared[-1].startswith('="P1 ')

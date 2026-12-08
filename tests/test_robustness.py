from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from conftest import fake_fetch, fake_yields

from bank_var import boc, evaluate, prices, robustness
from bank_var import var_models as vm


def test_simulated_flags_have_the_requested_rate_and_bunching() -> None:
    rng = np.random.default_rng(1)
    plain = robustness.simulate_flags(400, 2000, 0.01, rng)
    assert plain.mean() == pytest.approx(0.01, abs=0.002)
    bunched = robustness.simulate_flags(400, 2000, 0.01, rng, repeat=0.3)
    assert bunched.mean() == pytest.approx(0.01, abs=0.003)
    after_exception = bunched[:, 1:][bunched[:, :-1]].mean()
    assert after_exception == pytest.approx(0.3, abs=0.05)
    assert plain[:, 1:][plain[:, :-1]].mean() < 0.05


def test_the_tests_reject_a_true_model_about_5_percent_of_the_time() -> None:
    """Size check at 99% on 3,744 days, as in the real backtest.

    Kupiec should reject a correct model close to 5% of the time. Christoffersen's
    independence test is known to under-reject when exceptions are this rare, so it
    must not go above 5%.
    """
    rng = np.random.default_rng(7)
    flags = robustness.simulate_flags(800, 3744, 0.01, rng)
    rates = robustness.rejection_rates(flags, 0.99)
    assert 0.03 <= rates["kupiec"] <= 0.08
    assert rates["christoffersen_ind"] <= 0.06


def test_christoffersen_is_close_to_5_percent_when_exceptions_are_not_rare() -> None:
    """At a 95% level the exceptions are 5% of days, so the chi-square tail is accurate."""
    rng = np.random.default_rng(11)
    flags = robustness.simulate_flags(800, 2000, 0.05, rng)
    rates = robustness.rejection_rates(flags, 0.95)
    assert 0.03 <= rates["christoffersen_ind"] <= 0.075
    assert 0.03 <= rates["christoffersen_cc"] <= 0.075


def test_the_tests_have_power_against_the_failure_each_one_targets() -> None:
    rng = np.random.default_rng(5)
    too_many = robustness.rejection_rates(robustness.simulate_flags(300, 3744, 0.015, rng), 0.99)
    bunched = robustness.rejection_rates(
        robustness.simulate_flags(300, 3744, 0.01, rng, repeat=0.2), 0.99
    )
    assert too_many["kupiec"] > 0.7  # a 1.5% rate is 50% over target
    assert bunched["christoffersen_ind"] > 0.9
    assert bunched["christoffersen_cc"] > 0.9


def test_calibration_is_repeatable() -> None:
    first = robustness.calibration(runs=40, days=600, seed=3)
    assert first == robustness.calibration(runs=40, days=600, seed=3)
    assert set(first["scenarios"]) == {
        "correct_independent",
        "too_many_independent",
        "correct_rate_bunched",
    }


def _returns(days: int, seed: int = 4) -> pd.Series:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2015-01-01", periods=days)
    return pd.Series(rng.standard_t(5, days) * 0.008, index=idx, name="book")


def test_historical_table_matches_the_main_model_for_linear_quantiles() -> None:
    returns = _returns(700)
    ours = robustness.historical_table(returns, 250, "linear")
    main = vm.rolling_historical(returns, 250)
    pd.testing.assert_series_equal(ours["var"], main["var"])


def test_lower_quantile_is_the_third_worst_day_of_250() -> None:
    returns = _returns(300)
    table = robustness.historical_table(returns, 250, "lower")
    past = np.sort(returns.to_numpy()[0:250])
    assert table["var"].iloc[250] == pytest.approx(-past[2])
    higher = robustness.historical_table(returns, 250, "higher")
    assert higher["var"].iloc[250] == pytest.approx(-past[3])


def test_biggest_gain_day_is_the_date_of_the_largest_return() -> None:
    returns = pd.Series([0.01, 0.05, -0.2, 0.03], index=pd.bdate_range("2020-03-09", periods=4))
    assert robustness.biggest_gain_day(returns) == "2020-03-10"


def test_sensitivity_reruns_the_main_models_and_adds_the_variants() -> None:
    returns = _returns(800)
    main = evaluate.score(returns, evaluate.forecasts(returns))
    out = robustness.sensitivity("test", returns, main, refit_runs=(vm.REFIT_EVERY,))
    quantile = out["historical_quantile"]
    assert quantile["hs250_linear"]["exceptions"] == main["hs250"]["exceptions"]
    assert set(quantile) == {
        f"{m}_{q}" for m in robustness.HISTORICAL for q in robustness.QUANTILE_METHODS
    }
    assert out["garch_refit"]["every_21_days"]["exceptions"] == main["fhs500"]["exceptions"]
    assert out["asymmetric_garch"]["exceptions"] >= 0
    jump = out["var_change_day_after_biggest_gain_pct"]
    assert jump["date"] == robustness.biggest_gain_day(returns)


def test_sensitivity_stops_when_a_rerun_does_not_match_the_main_run() -> None:
    returns = _returns(800)
    main = evaluate.score(returns, evaluate.forecasts(returns))
    main["hs250"]["exceptions"] += 1
    with pytest.raises(RuntimeError, match="hs250"):
        robustness.sensitivity("test", returns, main, refit_runs=(vm.REFIT_EVERY,))


def test_run_writes_robustness_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The wiring only: the heavy parts are stubbed and tested on their own above."""
    cache, ycache = tmp_path / "raw" / "p.csv", tmp_path / "raw" / "y.csv"
    prices.load_prices(cache, fetch=fake_fetch)
    boc.load_yields(ycache, fetch=fake_yields)
    metrics = {"backtest": {"books": {name: {"models": {"m": 1}} for name in evaluate.BOOKS}}}
    metrics_path = tmp_path / "metrics.json"
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
    seen: list[tuple[str, int]] = []

    def stub(name: str, returns: pd.Series, main: dict[str, Any]) -> dict[str, Any]:
        seen.append((name, len(returns)))
        assert main == {"m": 1}
        return {"ok": True}

    real_calibration = robustness.calibration
    monkeypatch.setattr(robustness, "calibration", lambda: real_calibration(10, 300))
    monkeypatch.setattr(robustness, "sensitivity", stub)
    out = tmp_path / "robustness.json"
    result: dict[str, Any] = robustness.run(metrics_path, out, cache, ycache)
    assert json.loads(out.read_text(encoding="utf-8")) == result
    assert [name for name, _ in seen] == list(evaluate.BOOKS)
    assert seen[0][1] == 799
    assert result["test_calibration"]["runs"] == 10
    assert result["books"]["banks"] == {"ok": True}

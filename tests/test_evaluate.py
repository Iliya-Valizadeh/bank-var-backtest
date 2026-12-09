from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from conftest import fake_fetch, fake_prices, fake_yields

from bank_var import demo, evaluate, verify

REAL_RUN = evaluate.run


def test_book_return_is_the_equal_weight_mean() -> None:
    assets = pd.DataFrame({"A": [0.01, -0.02], "B": [0.03, 0.0]})
    assert evaluate.book_returns(assets).tolist() == pytest.approx([0.02, -0.01])
    with pytest.raises(ValueError):
        evaluate.book_returns(pd.DataFrame({"A": [0.01, np.nan]}))


def test_build_returns_carries_the_yield_over_missing_days() -> None:
    frame = fake_prices(days=30, tickers=["A", "B"])
    yields = fake_yields("S", "", days=30).set_index("date")["value"]
    missing = yields.index[10]
    assets, bond, info = evaluate.build_returns(frame, yields.drop(missing))
    assert info["days_yield_carried_forward"] == 1
    assert info["days_without_any_yield"] == 0
    assert len(assets) == len(bond) == 29
    # With the yield carried forward, that day's bond return is one day of coupon only.
    assert bond.loc[missing] == pytest.approx(yields.iloc[9] / 100 / 365)


def _run(tmp_path: Path, **kwargs: Any) -> dict[str, Any]:
    return REAL_RUN(
        cache=tmp_path / "raw" / "prices.csv",
        yield_cache=tmp_path / "raw" / "yields.csv",
        reports=tmp_path / "reports",
        fetch=fake_fetch,
        fetch_yields=fake_yields,
        **kwargs,
    )


def test_run_writes_metrics_and_charts(tmp_path: Path) -> None:
    metrics = _run(tmp_path)
    saved = json.loads((tmp_path / "reports" / "metrics.json").read_text(encoding="utf-8"))
    assert saved == metrics
    for name in evaluate.BOOKS:
        for suffix in ("", "_2020"):
            path = tmp_path / "reports" / "figures" / f"{name}{suffix}.png"
            assert path.stat().st_size > 0
    bt = metrics["backtest"]
    # 800 price days give 799 returns; the longest window (500 days) leaves 299 scored days.
    assert bt["scored_days"] == 799 - 500
    assert set(bt["books"]) == set(evaluate.BOOKS)
    for book in bt["books"].values():
        assert book["scored_days"] == bt["scored_days"]
        assert set(book["models"]) == {"hs250", "hs500", "normal250", "fhs500"}
        for model in book["models"].values():
            assert sum(model["zone_days"].values()) == bt["scored_days"] - 249
            for key in ("kupiec_p", "christoffersen_ind_p", "christoffersen_cc_p"):
                assert 0.0 <= model[key] <= 1.0
    assert metrics["data"]["adjustment_check_days_over"] == dict.fromkeys(
        metrics["data"]["tickers"], 0
    )
    assert "banks_bond" in evaluate.summary(metrics)
    # The exception flags written next to the metrics rebuild every flag-based number.
    flags = verify.read_flags(tmp_path / "reports" / evaluate.EXCEPTIONS_FILE)
    assert verify.check_flags(metrics, flags) == []
    assert metrics["backtest"]["kupiec_no_reject_range"][0] < 3 < 12


def test_main_prints_summary(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    def fake_run(refresh: bool = False) -> dict[str, Any]:
        return _run(tmp_path, refresh=refresh)

    monkeypatch.setattr(evaluate, "run", fake_run)
    evaluate.main(["--refresh"])
    assert "Scored 299 days" in capsys.readouterr().out


def test_demo_is_repeatable_and_runs(capsys: pytest.CaptureFixture[str]) -> None:
    first = demo.simulate(days=600)
    pd.testing.assert_series_equal(first, demo.simulate(days=600))
    assert first.std() == pytest.approx(0.01, rel=0.5)
    demo.main()
    assert "fhs500" in capsys.readouterr().out

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from conftest import fake_fetch

from bank_var import demo, evaluate


def test_book_return_is_the_equal_weight_mean() -> None:
    assets = pd.DataFrame({"A": [0.01, -0.02], "B": [0.03, 0.0]})
    assert evaluate.book_returns(assets).tolist() == pytest.approx([0.02, -0.01])
    with pytest.raises(ValueError):
        evaluate.book_returns(pd.DataFrame({"A": [0.01, np.nan]}))


def test_run_writes_metrics_and_chart(tmp_path: Path) -> None:
    metrics = evaluate.run(
        cache=tmp_path / "raw" / "prices.csv", reports=tmp_path / "reports", fetch=fake_fetch
    )
    saved = json.loads((tmp_path / "reports" / "metrics.json").read_text(encoding="utf-8"))
    assert saved == metrics
    assert (tmp_path / "reports" / "figures" / "pnl_vs_var.png").stat().st_size > 0
    bt = metrics["backtest"]
    # 800 price days give 799 returns; the longest window (500 days) leaves 299 scored days.
    assert bt["scored_days"] == 799 - 500
    assert set(bt["models"]) == {"hs250", "hs500", "normal250"}
    for model in bt["models"].values():
        assert sum(model["zone_days"].values()) == bt["scored_days"] - 249
        assert 0.0 <= model["kupiec_p"] <= 1.0
    assert metrics["data"]["adjustment_check_days_over"] == dict.fromkeys(
        metrics["data"]["tickers"], 0
    )
    assert "hs250" in evaluate.summary(metrics)


def test_main_prints_summary(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    real_run = evaluate.run

    def fake_run(refresh: bool = False) -> dict[str, Any]:
        return real_run(
            cache=tmp_path / "p.csv", reports=tmp_path / "r", refresh=refresh, fetch=fake_fetch
        )

    monkeypatch.setattr(evaluate, "run", fake_run)
    evaluate.main(["--refresh"])
    assert "Scored 299 days" in capsys.readouterr().out


def test_demo_is_repeatable_and_runs(capsys: pytest.CaptureFixture[str]) -> None:
    first = demo.simulate(days=600)
    pd.testing.assert_series_equal(first, demo.simulate(days=600))
    assert first.std() == pytest.approx(0.01, rel=0.5)
    demo.main()
    assert "normal250" in capsys.readouterr().out

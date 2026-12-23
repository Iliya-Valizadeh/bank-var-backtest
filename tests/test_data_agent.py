from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

from bank_var import data_agent, data_cases
from bank_var.data_cases import KINDS, SERIES, Case, Error


def _table(days: int = 400) -> pd.DataFrame:
    rng = np.random.default_rng(8)
    index = pd.bdate_range("2017-01-02", periods=days)
    walk = 50 * np.exp(np.cumsum(rng.normal(0, 0.008, (days, len(SERIES))), axis=0))
    return pd.DataFrame(walk, index=index, columns=list(SERIES))


def _case(kind: str, seed: int = 1) -> Case:
    window = _table().iloc[:60]
    bad, error = data_cases.plant(window, kind, np.random.default_rng(seed))
    return Case(kind, bad, window["USDCAD"], (error,))


@pytest.mark.parametrize("kind", KINDS)
def test_rules_find_each_planted_kind(kind: str) -> None:
    case = _case(kind)
    index = pd.DatetimeIndex(case.prices.index)
    assert any(data_cases.matches(e, case.planted[0], index) for e in data_agent.run_rules(case))


def test_cases_are_repeatable_and_leave_clean_windows_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(data_cases, "CRASHES", {"test": ("2017-06-01",)})
    table = _table()
    args: dict[str, Any] = {"per_kind": 1, "calm": 2, "crashes": "test", "seed": 5}
    first = data_cases.make_cases(table, table["USDCAD"], **args)
    again = data_cases.make_cases(table, table["USDCAD"], **args)
    assert [c.name for c in first] == [c.name for c in again]
    assert len(first) == len(KINDS) + 3
    for case in first:
        same = case.prices.equals(table.loc[case.prices.index])
        assert same == (not case.planted)


def test_score_counts_finds_and_false_alarms() -> None:
    case, clean = _case("bad_tick"), Case("clean", _table().iloc[:60], pd.Series(dtype=float), ())
    truth = case.planted[0]
    wrong = Error(truth.series, "wrong_unit", truth.date)
    got = data_cases.score([case, clean, clean], [[truth, wrong], [], [wrong]])
    assert (got["planted"], got["found"], got["false_alarms"]) == (1, 1, 2)
    assert (got["clean_windows"], got["clean_windows_left_alone"]) == (2, 1)
    index = pd.DatetimeIndex(case.prices.index)
    assert not data_cases.matches(Error(truth.series, truth.kind, "not a date"), truth, index)


def _reply(name: str, args: dict[str, Any]) -> dict[str, Any]:
    part = {"functionCall": {"name": name, "args": args, "id": "1"}}
    return {"candidates": [{"content": {"role": "model", "parts": [part]}}]}


def test_agent_calls_tools_and_then_reports() -> None:
    case = _case("wrong_unit")
    truth = case.planted[0]
    finding = {"series": truth.series, "kind": truth.kind, "first_bad_date": truth.date}
    script = [
        _reply("overview", {}),
        _reply("largest_moves", {"series": "NOPE"}),
        _reply("values_around", {"date": truth.date}),
        _reply("report", {"errors": [finding | {"evidence": "jump"}]}),
    ]
    seen: list[dict[str, Any]] = []

    def ask(body: dict[str, Any]) -> dict[str, Any]:
        seen.append(body)
        return script[len(seen) - 1]

    found, used = data_agent.run_agent(case, ask)
    assert found == [truth]
    assert used == ["overview", "largest_moves", "values_around", "report"]
    # A bad argument comes back as an error the model can read, and the run goes on.
    answers = [p for c in seen[-1]["contents"] for p in c["parts"] if "functionResponse" in p]
    assert "error" in str(answers[1])


def test_agent_that_never_reports_finds_nothing() -> None:
    found, used = data_agent.run_agent(_case("bad_tick"), lambda _: _reply("overview", {}))
    assert found == []
    assert used[-1] == "no report"


def test_a_window_without_a_second_source_gives_no_match() -> None:
    empty = Case("x", _table().iloc[:60], pd.Series(np.nan, index=_table().index[:60]), ())
    assert set(data_agent.second_source(empty).values()) == {None}

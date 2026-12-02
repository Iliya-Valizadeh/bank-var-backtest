from __future__ import annotations

import io
import json
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from conftest import fake_yields

from bank_var import boc


def test_parse_skips_blanks_and_sorts() -> None:
    payload = {
        "observations": [
            {"d": "2020-01-03", "S": {"v": "1.5"}},
            {"d": "2020-01-02", "S": {"v": "1.4"}},
            {"d": "2020-01-06", "S": {"v": ""}},
            {"d": "2020-01-07"},
        ]
    }
    frame = boc.parse_observations(payload, "S")
    assert frame["value"].tolist() == [1.4, 1.5]


def test_parse_rejects_empty_reply() -> None:
    with pytest.raises(ValueError):
        boc.parse_observations({"observations": []}, "S")


def test_fetch_series_builds_url(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_get(url: str) -> bytes:
        seen.append(url)
        return json.dumps({"observations": [{"d": "2020-01-02", "X": {"v": "2"}}]}).encode()

    monkeypatch.setattr(boc, "get_bytes", fake_get)
    frame = boc.fetch_series("X", start="2020-01-01")
    assert seen == [boc.VALET_URL.format(series="X", start="2020-01-01")]
    assert frame["value"].tolist() == [2.0]


def test_get_bytes_reads_the_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request: Any, timeout: int) -> io.BytesIO:
        assert "bank-var-backtest" in request.get_header("User-agent")
        return io.BytesIO(b"hello")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert boc.get_bytes("https://example.org") == b"hello"


def test_load_yields_caches_and_indexes_by_date(tmp_path: Path) -> None:
    calls: list[int] = []

    def fetch(series: str, start: str) -> pd.DataFrame:
        calls.append(1)
        return fake_yields(series, start, days=5)

    cache = tmp_path / "raw" / "y.csv"
    first = boc.load_yields(cache, fetch=fetch)
    boc.load_yields(cache, fetch=fetch)
    assert len(calls) == 1
    assert first.name == "yield_pct"
    assert first.index.is_monotonic_increasing


def test_load_yields_rejects_duplicate_dates(tmp_path: Path) -> None:
    cache = tmp_path / "y.csv"
    cache.write_text("date,value\n2020-01-02,1.0\n2020-01-02,1.1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        boc.load_yields(cache)

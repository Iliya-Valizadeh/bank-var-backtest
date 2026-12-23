"""An AI agent that checks market data, scored against fixed rules on planted errors.

The agent (a small Gemini model) gets five read-only tools and decides which to call. It
ends by filing a report. The fixed rules see the same windows. Both are scored on errors
that were planted, so the truth is known. Needs a key in GEMINI_API_KEY. Run with
`make agent`. Only the scores are published; prices stay in data/raw/.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from bank_var import boc, markets, prices
from bank_var.data_cases import KINDS, SERIES, Case, Error, make_cases, score

MODEL = "gemini-3.5-flash-lite"
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_STEPS = 14
LIMIT = 3.5  # a bad tick is this many usual moves (scaled to a standard deviation)
REPORTS = Path("reports")
# Tuning cases are for writing the prompt and the rules. Test cases are scored at the end.
SPLITS: dict[str, dict[str, Any]] = {
    "tune": {"per_kind": 3, "calm": 3, "crashes": "tune", "seed": 11},
    "test": {"per_kind": 7, "calm": 7, "crashes": "test", "seed": 2026},
}

PROMPT = """You check daily market data for a bank's risk team before it goes into a model.
The table has 60 trading days of six series: RY (Royal Bank stock), SPY (US stocks), GLD
(gold), DBC (commodities), USDCAD (Canadian dollars per US dollar) and GOC10Y (10-year
Canada yield, percent). There may be one data error, or none.

Kinds of error:
- missing_days: one series has no value on days when the others do
- stale_price: one series repeats the same value for four or more days
- bad_tick: one wrong value that jumps away and comes straight back the next day
- wrong_unit: from one day on, a series is on a different scale and stays there
- day_late: USDCAD values are filed one day late; the second source shows it

Before you report, always call flat_and_missing, second_source and jumps_that_came_back.
Then look at values_around for any day that looks wrong.

How to judge a jump that came back: it is a bad_tick when that one series jumped by several
times its usual move and returned almost to where it was, while the other series were calm.
In a market crash many series make large moves on the same days, and that is not an error.
Read every tool answer in full. In flat_and_missing, a longest_run_of_same_value of 5 or more
is a stale_price. In second_source, a good file has the higher match on the same day. If
match_if_ours_is_a_day_late is clearly higher, that is day_late: report the table's first
date.

Call report once, at the end. For each of the five checks, first write what the tools showed,
with the numbers, and then decide. Reporting an error that is not there is as bad as missing one."""


def _moves(values: pd.Series) -> pd.Series:
    return values.dropna().pct_change(fill_method=None).dropna()


def overview(case: Case) -> dict[str, Any]:
    out = {}
    for name in SERIES:
        values, moves = case.prices[name], _moves(case.prices[name])
        out[name] = {
            "first": round(float(values.dropna().iloc[0]), 4),
            "last": round(float(values.dropna().iloc[-1]), 4),
            "days_without_value": int(values.isna().sum()),
            "usual_daily_move_pct": round(100 * float(moves.abs().median()), 2),
            "biggest_rise": _day(moves, int(moves.argmax())),
            "biggest_fall": _day(moves, int(moves.argmin())),
        }
    return out


def _day(moves: pd.Series, at: int) -> str:
    return f"{100 * float(moves.iloc[at]):.2f}% on {pd.Timestamp(moves.index[at]).date()}"


def largest_moves(case: Case, series: str) -> list[str]:
    moves = _moves(case.prices[series])
    order = np.argsort(-moves.abs().to_numpy())[:6]
    return [_day(moves, int(i)) for i in order]


def jumps_that_came_back(case: Case) -> list[dict[str, Any]]:
    """The five largest one-day jumps, by usual move, that reversed the next day."""
    found: list[dict[str, Any]] = []
    for name in SERIES:
        moves = _moves(case.prices[name])
        values, usual = moves.to_numpy(), float(moves.abs().median())
        for t in range(len(values) - 1):
            left = (1 + values[t]) * (1 + values[t + 1]) - 1
            if abs(values[t]) > 3 * usual and abs(left) < 0.4 * abs(values[t]):
                found.append(
                    {
                        "series": name,
                        "date": str(pd.Timestamp(moves.index[t]).date()),
                        "move_pct": round(100 * float(values[t]), 2),
                        "times_usual_move": round(abs(float(values[t])) / usual, 1),
                        "left_after_next_day_pct": round(100 * float(left), 2),
                    }
                )
    return sorted(found, key=lambda row: float(row["times_usual_move"]), reverse=True)[:5]


def values_around(case: Case, date: str) -> dict[str, list[str]]:
    """Every series for four days on each side, so moves can be compared."""
    at = int(case.prices.index.searchsorted(pd.Timestamp(date)))
    part = case.prices.iloc[max(at - 4, 0) : at + 5]
    head = {"dates": [str(pd.Timestamp(d).date()) for d in part.index]}
    return head | {n: ["none" if pd.isna(v) else f"{v:.4f}" for v in part[n]] for n in SERIES}


def flat_and_missing(case: Case) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in SERIES:
        values = case.prices[name]
        gaps = [str(pd.Timestamp(d).date()) for d in values.index[values.isna()]]
        run = (values.diff() != 0).cumsum()
        lengths = values.groupby(run).agg(["size"])["size"]
        longest = int(lengths.max())
        start = values.index[(run == lengths.idxmax()).to_numpy()][0]
        out[name] = {
            "missing": gaps,
            "longest_run_of_same_value": longest,
            "run_starts": str(pd.Timestamp(start).date()) if longest > 1 else None,
        }
    return out


def second_source(case: Case) -> dict[str, float | None]:
    """How well USDCAD moves match the central bank's, on the same day and a day late."""
    ours = case.prices["USDCAD"]
    match = {
        "match_same_day": markets.move_match(case.second, ours),
        "match_if_ours_is_a_day_late": markets.move_match(case.second, ours, 1),
    }
    # A window with no overlap has no match. JSON has no word for "not a number".
    return {k: None if math.isnan(v) else v for k, v in match.items()}


TOOLS: dict[str, tuple[str, dict[str, str]]] = {
    "overview": ("Summary of every series. Call this first.", {}),
    "largest_moves": ("The six largest daily moves of one series.", {"series": "series name"}),
    "values_around": (
        "Values of all six series for four days on each side of a date.",
        {"date": "YYYY-MM-DD"},
    ),
    "jumps_that_came_back": ("Jumps in any series that reversed the next day.", {}),
    "flat_and_missing": ("Missing days and the longest run of one repeated value.", {}),
    "second_source": ("Compare USDCAD with the central bank's rate.", {}),
}
CALLS: dict[str, Callable[..., Any]] = {
    "overview": overview,
    "largest_moves": largest_moves,
    "values_around": values_around,
    "flat_and_missing": flat_and_missing,
    "jumps_that_came_back": jumps_that_came_back,
    "second_source": second_source,
}


def declarations() -> list[dict[str, Any]]:
    """The tools in the form the Gemini API reads."""
    out = []
    for name, (text, args) in TOOLS.items():
        item: dict[str, Any] = {"name": name, "description": text}
        if args:
            properties = {k: {"type": "STRING", "description": v} for k, v in args.items()}
            item["parameters"] = {
                "type": "OBJECT",
                "properties": properties,
                "required": list(args),
            }
        out.append(item)
    finding = {
        "type": "OBJECT",
        "properties": {
            "series": {"type": "STRING", "enum": list(SERIES)},
            "kind": {"type": "STRING", "enum": list(KINDS)},
            "first_bad_date": {"type": "STRING", "description": "YYYY-MM-DD"},
            "evidence": {"type": "STRING"},
        },
        "required": ["series", "kind", "first_bad_date", "evidence"],
    }
    out.append(
        {
            "name": "report",
            "description": "File the final report. Leave errors empty when the data is fine.",
            "parameters": {
                "type": "OBJECT",
                # One line per check comes before the verdict, so none can be skipped.
                "properties": {
                    **{f"check_{kind}": {"type": "STRING"} for kind in KINDS},
                    "errors": {"type": "ARRAY", "items": finding},
                },
                "propertyOrdering": [*(f"check_{kind}" for kind in KINDS), "errors"],
                "required": [*(f"check_{kind}" for kind in KINDS), "errors"],
            },
        }
    )
    return out


Ask = Callable[[dict[str, Any]], dict[str, Any]]


def ask_gemini(body: dict[str, Any]) -> dict[str, Any]:
    """One API call. Waits and tries again when the free limit or the server says so."""
    request = urllib.request.Request(
        URL.format(model=MODEL),
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": os.environ["GEMINI_API_KEY"],
        },
    )
    for wait in (5, 15, 30, 60, 60, 0):
        try:
            with urllib.request.urlopen(request, timeout=90) as reply:
                answer: dict[str, Any] = json.load(reply)
                return answer
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 503) or not wait:
                raise
        except OSError:
            if not wait:
                raise
        time.sleep(wait)
    raise RuntimeError("unreachable")


def run_agent(case: Case, ask: Ask = ask_gemini) -> tuple[list[Error], list[str]]:
    """Let the model call tools until it files a report. Returns the report and the calls."""
    contents: list[dict[str, Any]] = [{"role": "user", "parts": [{"text": "Check this table."}]}]
    used: list[str] = []
    for _ in range(MAX_STEPS):
        answer = ask(
            {
                "systemInstruction": {"parts": [{"text": PROMPT}]},
                "contents": contents,
                "tools": [{"functionDeclarations": declarations()}],
                "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
                "generationConfig": {"temperature": 0},
            }
        )
        message = answer["candidates"][0].get("content", {"role": "model", "parts": []})
        calls = [p["functionCall"] for p in message.get("parts", []) if "functionCall" in p]
        if not calls:
            break
        contents.append(message)
        replies = []
        for call in calls:
            name, args = call["name"], call.get("args", {})
            used.append(name)
            if os.environ.get("AGENT_LOG"):
                print("  ", name, json.dumps(args)[:400], flush=True)
            if name == "report":
                return [
                    Error(e["series"], e["kind"], e["first_bad_date"])
                    for e in args.get("errors", [])
                ], used
            try:
                result = CALLS[name](case, **args)
            except (KeyError, TypeError, ValueError) as error:
                result = f"error: {error}"
            reply = {"name": name, "response": {"result": result}}
            replies.append(
                {"functionResponse": reply | ({"id": call["id"]} if "id" in call else {})}
            )
        contents.append({"role": "user", "parts": replies})
    return [], [*used, "no report"]


def run_rules(case: Case) -> list[Error]:
    """The fixed rules a data team might write, with limits set on the tuning cases."""
    out = []
    for name in SERIES:
        values = case.prices[name]
        if values.isna().any():
            out.append(Error(name, "missing_days", str(values.index[values.isna()][0].date())))
            continue
        run = (values.diff() != 0).cumsum()
        sizes = values.groupby(run).transform("size")
        if (sizes >= 5).any():
            first = int(np.argmax((sizes >= 5).to_numpy()))
            out.append(Error(name, "stale_price", str(values.index[first + 1].date())))
        moves = values.pct_change(fill_method=None).fillna(0).to_numpy()
        limit = LIMIT * 1.4826 * float(np.median(np.abs(moves)))
        for t in range(1, len(moves) - 1):
            back = (1 + moves[t]) * (1 + moves[t + 1]) - 1
            if abs(moves[t]) > limit and abs(back) < 0.3 * abs(moves[t]):
                out.append(Error(name, "bad_tick", str(values.index[t].date())))
            elif abs(moves[t]) > 0.25:
                out.append(Error(name, "wrong_unit", str(values.index[t].date())))
    same, late = second_source(case).values()
    if same is not None and late is not None and late > same + 0.2:
        out.append(Error("USDCAD", "day_late", str(case.prices.index[1].date())))
    return out


def load_table(raw: Path = markets.RAW) -> tuple[pd.DataFrame, pd.Series]:
    """The six series on common days, and the Bank of Canada's US dollar rate."""
    funds = prices.wide(markets.load_prices((), raw / markets.FUND_FILE), "adj_close")
    stocks = prices.wide(markets.load_prices((), raw / markets.STOCK_FILE), "adj_close")
    series = {
        "RY": stocks["RY.TO"],
        **{t: funds[t] for t in ("SPY", "GLD", "DBC")},
        "USDCAD": markets.load_series(markets.FED_USD, raw / f"markets_{markets.FED_USD}.csv"),
        "GOC10Y": markets.load_series(boc.GOC_10Y, raw / f"markets_{boc.GOC_10Y}.csv"),
    }
    table = pd.concat(series, axis=1, sort=True).dropna()
    second = markets.load_series(markets.BOC_USD, raw / f"markets_{markets.BOC_USD}.csv")
    return table, second


def evaluate(split: str, ask: Ask = ask_gemini, raw: Path = markets.RAW) -> dict[str, Any]:
    """Score the agent and the rules on one split, saving after every case."""
    table, second = load_table(raw)
    cases = make_cases(table, second, **SPLITS[split])
    agent_reports, rule_reports, rows = [], [], []
    for case in cases:
        found, used = run_agent(case, ask)
        rules = run_rules(case)
        agent_reports.append(found)
        rule_reports.append(rules)
        rows.append(
            {
                "case": case.name,
                "planted": [vars(e) for e in case.planted],
                "agent": [vars(e) for e in found],
                "rules": [vars(e) for e in rules],
                "tool_calls": used,
            }
        )
        print(case.name, [vars(e) for e in found], len(used), flush=True)
    calls = [len(r["tool_calls"]) for r in rows]
    return {
        "model": MODEL,
        "split": split,
        "settings": SPLITS[split],
        "agent": score(cases, agent_reports),
        "rules": score(cases, rule_reports),
        "agent_found_by_kind": by_kind(cases, agent_reports),
        "rules_found_by_kind": by_kind(cases, rule_reports),
        "median_tool_calls": float(np.median(calls)),
        "cases": rows,
    }


def by_kind(cases: list[Case], reports: list[list[Error]]) -> dict[str, str]:
    out = {}
    for kind in KINDS:
        chosen = [(c, r) for c, r in zip(cases, reports, strict=True) if kind in c.name]
        part = score([c for c, _ in chosen], [r for _, r in chosen])
        out[kind] = f"{part['found']} of {part['planted']}"
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=list(SPLITS), default="tune")
    args = parser.parse_args(argv)
    result = evaluate(args.split)
    path = REPORTS / f"agent_{args.split}.json"
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "cases"}, indent=2))


if __name__ == "__main__":
    main()

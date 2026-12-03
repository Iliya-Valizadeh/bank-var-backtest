"""Build terminal/iv_var.xlsx: the implied volatility VaR test as Excel formulas.

The workbook holds formulas only, no data. On a Bloomberg terminal its BDH formulas
pull the data, and every other sheet recalculates from it, so the data never leaves
that PC. Run: uv run --with openpyxl python terminal/make_workbook.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.worksheet.worksheet import Worksheet

BANKS = [
    ("RY", "RY CN Equity"),
    ("TD", "TD CN Equity"),
    ("BNS", "BNS CN Equity"),
    ("BMO", "BMO CN Equity"),
    ("CM", "CM CN Equity"),
    ("NA", "NA CN Equity"),
]
TR_FIELD = "TOT_RETURN_INDEX_GROSS_DVDS"
IV_FIELD = "30DAY_IMPVOL_100.0%MNY_DF"
START, END = "20100101", "20261201"
YAHOO = {"hs250": 55, "hs500": 49, "normal250": 97}  # reports/metrics.json, bank book

FIRST = 2  # Calc row of the first date; the first return is on the next row
LAST = FIRST + 4400 - 1  # room for 4,400 dates; 2010 to 2026 has about 4,250
SCORED = FIRST + 1 + 500  # Calc row of the 501st return, the first one scored
PULL_FIRST, PULL_LAST = 3, 5000
BOLD = Font(bold=True)

# Calc columns
DATE = "A"
TR = [get_column_letter(2 + k) for k in range(6)]  # B:G
IV = [get_column_letter(8 + k) for k in range(6)]  # H:M
FILLED = "N"
RET = [get_column_letter(15 + k) for k in range(6)]  # O:T
BOOK = "U"
SHOCK = [get_column_letter(22 + k) for k in range(6)]  # V:AA
READY = "AB"
MODELS = ["hs250", "hs500", "normal250", "ivhs500"]
RISK = {m: [get_column_letter(29 + 3 * i + j) for j in range(3)] for i, m in enumerate(MODELS)}
EXC = {m: get_column_letter(41 + i) for i, m in enumerate(MODELS)}  # AO:AR
HIT = {m: get_column_letter(45 + i) for i, m in enumerate(MODELS)}  # AS:AV
TRAIL = {m: get_column_letter(49 + i) for i, m in enumerate(MODELS)}  # AW:AZ


def pull_cols(k: int) -> tuple[str, str]:
    """Pull sheet columns (dates, values) of series k: 0-5 total return, 6-11 implied vol."""
    return get_column_letter(2 * k + 1), get_column_letter(2 * k + 2)


def pull_range(col: str) -> str:
    return f"Pull!${col}${PULL_FIRST}:${col}${PULL_LAST}"


def settings(wb: Workbook) -> None:
    ws = wb.create_sheet("Settings")
    rows = [
        ("Start date", START),
        ("End date", END),
        ("Total return field", TR_FIELD),
        ("Implied vol field", IV_FIELD),
        ("", ""),
    ]
    rows += [(code, ticker) for code, ticker in BANKS]
    rows += [
        ("", ""),
        ("Normal z at 1%", "=NORMSINV(0.01)"),
        ("Normal z at 2.5%", "=NORMSINV(0.025)"),
        ("Normal ES factor", "=NORMDIST(B14,0,1,FALSE)/0.025"),
    ]
    for i, (label, value) in enumerate(rows, start=1):
        ws.cell(i, 1, label)
        ws.cell(i, 2, value)
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 30


def pull(wb: Workbook) -> None:
    ws = wb.create_sheet("Pull")
    for k in range(12):
        bank = k % 6
        field = "$B$3" if k < 6 else "$B$4"
        dates, _ = pull_cols(k)
        ws[f"{dates}1"] = f"{BANKS[bank][0]} {'total return' if k < 6 else 'implied vol'}"
        ws[f"{dates}2"] = f"=Settings!{field}"
        ws[f"{dates}{PULL_FIRST}"] = (
            f"=BDH(Settings!$B${6 + bank},Settings!{field},Settings!$B$1,Settings!$B$2,"
            '"Dts=S","Days=T")'
        )


def lookup_exact(k: int, row: int) -> str:
    dates, values = (pull_range(c) for c in pull_cols(k))
    pos = f"MATCH(${DATE}{row},{dates},1)"
    value = f"INDEX({values},{pos})"
    return (
        f'=IF(${DATE}{row}="","",IFERROR(IF(INDEX({dates},{pos})=${DATE}{row},'
        f'IF(ISNUMBER({value}),{value},""),""),""))'
    )


def lookup_last(k: int, row: int) -> str:
    """The latest value on or before the date, so a missing day carries the last one."""
    dates, values = (pull_range(c) for c in pull_cols(k))
    value = f"INDEX({values},MATCH(${DATE}{row},{dates},1))"
    return f'=IF(${DATE}{row}="","",IFERROR(IF(ISNUMBER({value}),{value},""),""))'


def carried(row: int) -> str:
    parts = []
    for k in range(6, 12):
        dates = pull_range(pull_cols(k)[0])
        parts.append(f"IFERROR(--(INDEX({dates},MATCH(${DATE}{row},{dates},1))<>${DATE}{row}),1)")
    return f'=IF(${DATE}{row}="","",' + "+".join(parts) + ")"


def scenarios(row: int) -> str:
    """The 500 rescaled book returns for the day on `row`, as an array expression."""
    terms = [f"${IV[k]}{row - 1}*{SHOCK[k]}{row - 500}:{SHOCK[k]}{row - 1}" for k in range(6)]
    return "((" + "+".join(terms) + ")/6)"


def calc_row(ws: Worksheet, r: int) -> None:
    src = r + PULL_FIRST - FIRST
    ws[f"{DATE}{r}"] = f'=IF(ISNUMBER(Pull!$A{src}),Pull!$A{src},"")'
    ws[f"{DATE}{r}"].number_format = "yyyy-mm-dd"
    ws[f"{TR[0]}{r}"] = f'=IF(${DATE}{r}="","",IF(ISNUMBER(Pull!$B{src}),Pull!$B{src},""))'
    for k in range(1, 6):
        ws[f"{TR[k]}{r}"] = lookup_exact(k, r)
    for k in range(6):
        ws[f"{IV[k]}{r}"] = lookup_last(6 + k, r)
    ws[f"{FILLED}{r}"] = carried(r)
    if r == FIRST:
        return
    for k in range(6):
        ws[f"{RET[k]}{r}"] = (
            f"=IF(AND(ISNUMBER({TR[k]}{r}),ISNUMBER({TR[k]}{r - 1})),"
            f'{TR[k]}{r}/{TR[k]}{r - 1}-1,"")'
        )
        ws[f"{SHOCK[k]}{r}"] = (
            f"=IFERROR(IF(AND(ISNUMBER({RET[k]}{r}),ISNUMBER({IV[k]}{r - 1})),"
            f'{RET[k]}{r}/{IV[k]}{r - 1},""),"")'
        )
    ws[f"{BOOK}{r}"] = f'=IF(COUNT({RET[0]}{r}:{RET[5]}{r})=6,AVERAGE({RET[0]}{r}:{RET[5]}{r}),"")'
    if r < SCORED:
        return
    has = f"ISNUMBER(${BOOK}{r})"
    for model, window in (("hs250", 250), ("hs500", 500)):
        var, var_es, es = RISK[model]
        past = f"${BOOK}{r - window}:${BOOK}{r - 1}"
        ws[f"{var}{r}"] = f'=IF({has},-PERCENTILE({past},0.01),"")'
        ws[f"{var_es}{r}"] = f'=IF({has},-PERCENTILE({past},0.025),"")'
        ws[f"{es}{r}"] = f'=IF({has},-AVERAGEIF({past},"<="&-{var_es}{r}),"")'
    var, var_es, es = RISK["normal250"]
    past = f"${BOOK}{r - 250}:${BOOK}{r - 1}"
    ws[f"{var}{r}"] = f'=IF({has},-(AVERAGE({past})+Settings!$B$13*STDEV({past})),"")'
    ws[f"{var_es}{r}"] = f'=IF({has},-(AVERAGE({past})+Settings!$B$14*STDEV({past})),"")'
    ws[f"{es}{r}"] = f'=IF({has},-AVERAGE({past})+STDEV({past})*Settings!$B$15,"")'
    var, var_es, es = RISK["ivhs500"]
    s = scenarios(r)
    for col, level in ((var, "0.01"), (var_es, "0.025")):
        ws[f"{col}{r}"] = ArrayFormula(
            f"{col}{r}", f'=IF({has},IFERROR(-PERCENTILE({s},{level}),""),"")'
        )
    ws[f"{es}{r}"] = ArrayFormula(
        f"{es}{r}", f'=IF({has},IFERROR(-AVERAGE(IF({s}<=-{var_es}{r},{s})),""),"")'
    )
    count = ",".join(f"{RISK[m][0]}{r}" for m in MODELS)
    ws[f"{READY}{r}"] = f'=IF(AND({has},COUNT({count})=4),1,"")'
    for m in MODELS:
        ws[f"{EXC[m]}{r}"] = f'=IF(${READY}{r}=1,IF(${BOOK}{r}<-{RISK[m][0]}{r},1,0),"")'
        ws[f"{HIT[m]}{r}"] = f'=IF(${READY}{r}=1,IF(${BOOK}{r}<-{RISK[m][1]}{r},1,0),"")'
        if r >= SCORED + 249:
            ws[f"{TRAIL[m]}{r}"] = (
                f'=IF(ISNUMBER({EXC[m]}{r}),SUM({EXC[m]}{r - 249}:{EXC[m]}{r}),"")'
            )


def calc(wb: Workbook) -> None:
    ws = wb.create_sheet("Calc")
    headers = {DATE: "date", FILLED: "iv_filled", BOOK: "book", READY: "scored"}
    for k, (code, _) in enumerate(BANKS):
        headers |= {TR[k]: f"tr_{code}", IV[k]: f"iv_{code}"}
        headers |= {RET[k]: f"r_{code}", SHOCK[k]: f"shock_{code}"}
    for m in MODELS:
        var, var_es, es = RISK[m]
        headers |= {var: f"{m}_var", var_es: f"{m}_var975", es: f"{m}_es"}
        headers |= {EXC[m]: f"{m}_exc", HIT[m]: f"{m}_hit975", TRAIL[m]: f"{m}_250d"}
    for col, name in headers.items():
        ws[f"{col}1"] = name
        ws[f"{col}1"].font = BOLD
    for r in range(FIRST, LAST + 1):
        calc_row(ws, r)
    ws.freeze_panes = "B2"


def rng(col: str, first: int = SCORED, last: int = LAST) -> str:
    return f"Calc!${col}${first}:${col}${last}"


def summary(wb: Workbook) -> None:
    ws = wb.create_sheet("Summary", 0)
    ws["A1"] = "Implied vol VaR test. Every number on this sheet stays on the terminal."
    ws["A1"].font = BOLD
    heads = [
        "Model", "Days", "Exceptions", "Expected", "Kupiec LR", "Kupiec p", "n00", "n01",
        "n10", "n11", "Bunching LR", "Bunching p", "Both tests p", "Most in 250 days",
        "Red windows", "ES ratio", "Yahoo run",
    ]  # fmt: skip
    for pos, head in enumerate(heads, start=1):
        ws.cell(3, pos, head).font = BOLD
    for i, m in enumerate(MODELS):
        r = 4 + i
        exc = rng(EXC[m])
        prev, cur = rng(EXC[m], SCORED, LAST - 1), rng(EXC[m], SCORED + 1, LAST)
        ws[f"A{r}"] = m
        ws[f"B{r}"] = f"=COUNT({exc})"
        ws[f"C{r}"] = f"=SUM({exc})"
        ws[f"D{r}"] = f"=B{r}*0.01"
        expected = f"IF(B{r}-C{r}>0,(B{r}-C{r})*LN(0.99),0)+IF(C{r}>0,C{r}*LN(0.01),0)"
        observed = f"IF(B{r}-C{r}>0,(B{r}-C{r})*LN(1-C{r}/B{r}),0)+IF(C{r}>0,C{r}*LN(C{r}/B{r}),0)"
        ws[f"E{r}"] = f"=MAX(-2*(({expected})-({observed})),0)"
        ws[f"F{r}"] = f"=CHIDIST(E{r},1)"
        for col, (a, b) in zip("GHIJ", ((0, 0), (0, 1), (1, 0), (1, 1)), strict=True):
            ws[f"{col}{r}"] = f"=COUNTIFS({prev},{a},{cur},{b})"
        g, h, i_, j = (f"{c}{r}" for c in "GHIJ")
        split = (
            f"IF({g}>0,{g}*LN(1-{h}/({g}+{h})),0)+IF({h}>0,{h}*LN({h}/({g}+{h})),0)"
            f"+IF({i_}>0,{i_}*LN(1-{j}/({i_}+{j})),0)+IF({j}>0,{j}*LN({j}/({i_}+{j})),0)"
        )
        total = f"({g}+{h}+{i_}+{j})"
        pooled = (
            f"IF({g}+{i_}>0,({g}+{i_})*LN(1-({h}+{j})/{total}),0)"
            f"+IF({h}+{j}>0,({h}+{j})*LN(({h}+{j})/{total}),0)"
        )
        ws[f"K{r}"] = f"=MAX(-2*(({pooled})-({split})),0)"
        ws[f"L{r}"] = f"=CHIDIST(K{r},1)"
        ws[f"M{r}"] = f"=CHIDIST(K{r}+E{r},2)"
        ws[f"N{r}"] = f"=MAX({rng(TRAIL[m])})"
        ws[f"O{r}"] = f'=COUNTIF({rng(TRAIL[m])},">=10")'
        hit, es = rng(HIT[m]), rng(RISK[m][2])
        ws[f"P{r}"] = f'=IFERROR(-SUMIFS({rng(BOOK)},{hit},1)/SUMIFS({es},{hit},1),"")'
        ws[f"Q{r}"] = YAHOO.get(m, "")
        for col in "FLM":
            ws[f"{col}{r}"].number_format = "0.0000"
        ws[f"P{r}"].number_format = "0.00"

    ws["A10"] = "PORT check"
    ws["A10"].font = BOLD
    ws["A11"], ws["A12"], ws["A13"] = "PORT 1-day 99% VaR, % (type it)", "Lookback days", "Ours, %"
    ws["B12"] = 250
    ws["B13"] = (
        f"=-PERCENTILE(OFFSET(Calc!${BOOK}${FIRST + 1},COUNT({rng(BOOK, FIRST + 1)})-B12,0,"
        "B12,1),0.01)*100"
    )
    ws["B13"].number_format = "0.00"

    ws["A15"] = "SAFE TO SHARE (pass or fail only, no Bloomberg numbers)"
    ws["A15"].font = BOLD
    dates, returns = f"COUNT({rng(DATE, FIRST)})", f"COUNT({rng(BOOK, FIRST + 1)})"
    gap = "MAX(" + ",".join(f"ABS(C{4 + i}-Q{4 + i})" for i in range(3)) + ")"
    lines = [
        f'="D1 every bank has a total return on every date: "&IF({returns}={dates}-1,'
        '"pass","fail")',
        f'="D2 implied vol carried forward on at most 2% of dates: "&IF(COUNTIF('
        f'{rng(FILLED, FIRST)},">0")<=0.02*{dates},"pass","fail")',
        f'="D3 hs250, hs500 and normal250 within 3 exceptions of the Yahoo run: "&IF({gap}<=3,'
        '"pass","fail")',
        f'="D4 every model has a forecast on every scored day: "&IF(COUNT({rng(READY)})='
        f'COUNT({rng(BOOK)}),"pass","fail")',
    ]
    for i in range(len(MODELS)):
        r = 4 + i
        lines.append(
            f'=A{r}&": Kupiec "&IF(F{r}>=0.05,"pass","fail")&", bunching "&IF(L{r}>=0.05,'
            f'"pass","fail")&", both tests "&IF(AND(F{r}>=0.05,M{r}>=0.05),"pass","fail")'
            f'&", red zone "&IF(O{r}=0,"never","reached")&", ES ratio near 1 "&IF(ABS(P{r}-1)'
            '<=0.05,"yes","no")'
        )
    lines.append(
        '="P1 PORT VaR within 10% of ours: "&IF(B11="","not run",IF(ABS(B11/B13-1)<=0.1,'
        '"pass","fail"))'
    )
    for i, line in enumerate(lines):
        ws[f"A{16 + i}"] = line
    ws.column_dimensions["A"].width = 34


def readme(wb: Workbook) -> None:
    ws = wb.active
    assert ws is not None
    ws.title = "Read me"
    steps = [
        "Implied vol VaR test for bank-var-backtest. Use it only on a York Bloomberg terminal.",
        "1. Log in to Bloomberg, then open this file in Excel with the Bloomberg add-in on.",
        "2. Bloomberg ribbon: Refresh Workbook. Wait until the Pull sheet stops showing"
        " #N/A Requesting Data.",
        "3. If the Pull sheet shows an invalid field error, change the field name on Settings.",
        "4. Wait for Excel to finish calculating (the status bar). This can take a few minutes.",
        "5. Optional: run PORT on the same book and type its VaR into Summary cell B11.",
        "6. Write down only the SAFE TO SHARE lines on the Summary sheet.",
        "7. Close without saving to any drive, USB, email or cloud. Log out.",
    ]
    for i, text in enumerate(steps, start=1):
        ws.cell(i, 1, text)
    ws["A1"].font = BOLD
    ws.column_dimensions["A"].width = 100


def build(path: Path) -> None:
    wb = Workbook()
    readme(wb)
    summary(wb)
    settings(wb)
    pull(wb)
    calc(wb)
    wb.move_sheet("Read me", -wb.index(wb["Read me"]))
    wb.save(path)


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("iv_var.xlsx"))

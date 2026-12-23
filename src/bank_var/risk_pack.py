"""Build the risk report for the seven-asset book as an Excel file and a PowerPoint deck.

Reads the results `make multi` wrote, so it needs no market data. Every status in the
workbook is a live formula against the limits on the same sheet. The limits are examples
chosen for this project, not a bank's. Run with `make pack`.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from bank_var.plots import ASSETS, LABELS

REPORTS = Path("reports")
RED, AMBER, GREEN = "DC3C3D", "FBB315", "00B894"
NAVY, BLUE = "1F3A5F", "257DE0"
STATUS = {"Red": RED, "Amber": AMBER, "Green": GREEN}


def indicators(metrics: dict[str, Any]) -> list[tuple[str, float, float, float, str]]:
    """Name, value, amber limit, red limit and unit of each key risk indicator."""
    latest = metrics["latest"]
    shares = latest["risk_share_pct"]
    replays = [b["total_pct"] for b in metrics["stress"].values() if b["kind"] == "replay"]
    top = max(shares, key=shares.__getitem__)
    return [
        ("Past days with a lower VaR", latest["var_share_of_past_days_below_pct"], 75, 95, "%"),
        ("VaR exceptions in the last 250 days", latest["exceptions_250d"], 4, 9, "days"),
        (f"Risk that comes from {ASSETS[top][0].lower()}", shares[top], 50, 75, "%"),
        ("Loss in the worst replay", -min(replays), 10, 15, "% of the book"),
        ("Simulated 10-day 99% loss", metrics["simulated_10_day"]["latest_limit_pct"], 5, 8, "%"),
    ]


def status(value: float, amber: float, red: float) -> str:
    """Red above the red limit, amber above the amber limit, green otherwise."""
    return "Red" if value > red else "Amber" if value > amber else "Green"


def tidy(chart: Any) -> None:
    """Put the title and legend outside the plot, and fill bars below zero."""
    chart.x_axis.delete = chart.y_axis.delete = False
    chart.x_axis.tickLblPos = "low"
    chart.title.overlay = chart.legend.overlay = False
    chart.legend.position = "b"
    for series in chart.series:
        series.smooth = False
        series.invertIfNegative = False


def build_workbook(metrics: dict[str, Any], history: list[dict[str, str]], path: Path) -> None:
    """Four sheets: indicators, VaR history, stress and model checks, with native charts."""
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, Reference
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.worksheet import Worksheet

    bold = Font(bold=True)
    head = PatternFill("solid", fgColor="E7E7E7")

    def header(sheet: Worksheet, row: int, names: list[str], widths: list[int]) -> None:
        for i, (name, width) in enumerate(zip(names, widths, strict=True), start=1):
            cell = sheet.cell(row, i, name)
            cell.font, cell.fill = bold, head
            sheet.column_dimensions[cell.column_letter].width = width

    book = Workbook()
    kri = book.active
    assert kri is not None
    kri.title = "Indicators"
    kri["A1"] = f"Key risk indicators, {metrics['last_scored_date']}"
    kri["A1"].font = Font(bold=True, size=14)
    kri["A2"] = "Change a limit in column C or D and the status updates. The limits are examples."
    header(kri, 4, ["Indicator", "Value", "Amber above", "Red above", "Unit", "Status"],
           [46, 10, 13, 11, 15, 10])  # fmt: skip
    rows = indicators(metrics)
    for r, (name, value, amber, red, unit) in enumerate(rows, start=5):
        for c, item in enumerate((name, value, amber, red, unit), start=1):
            kri.cell(r, c, item)
        kri.cell(r, 6, f'=IF(B{r}>D{r},"Red",IF(B{r}>C{r},"Amber","Green"))')
    last = 4 + len(rows)
    for word, colour in STATUS.items():
        fill = PatternFill("solid", bgColor=colour)
        kri.conditional_formatting.add(
            f"F5:F{last}", CellIsRule(operator="equal", formula=[f'"{word}"'], fill=fill)
        )
    kri.cell(last + 2, 1, "Indicators at red")
    kri.cell(last + 2, 2, f'=COUNTIF(F5:F{last},"Red")')
    kri.cell(last + 3, 1, "Basel capital multiplier for this exception count")
    kri.cell(last + 3, 2, metrics["latest"]["capital_multiplier"])

    days = book.create_sheet("VaR history")
    header(days, 1, ["Date", "Return", "Minus VaR", "Exception"], [12, 10, 11, 10])
    for r, row in enumerate(history, start=2):
        days.cell(r, 1, row["date"])
        days.cell(r, 2, float(row["return"])).number_format = "0.00%"
        days.cell(r, 3, -float(row["var"])).number_format = "0.00%"
        days.cell(r, 4, f"=IF(B{r}<C{r},1,0)")
    end = len(history) + 1
    days["F1"], days["F2"] = "Exceptions", f"=SUM(D2:D{end})"
    line = LineChart()
    line.title, line.height, line.width = "Daily return against the 99% VaR", 8, 20
    line.y_axis.number_format = "0%"
    line.x_axis.tickLblSkip = line.x_axis.tickMarkSkip = 42
    line.add_data(
        Reference(days, min_col=2, max_col=3, min_row=1, max_row=end), titles_from_data=True
    )
    line.set_categories(Reference(days, min_col=1, min_row=2, max_row=end))
    tidy(line)
    days.add_chart(line, "F4")

    stress = book.create_sheet("Stress")
    keys = list(metrics["weights"])
    header(stress, 1, ["Scenario", *(ASSETS[k][0] for k in keys), "Total"],
           [34, *([13] * len(keys)), 10])  # fmt: skip
    for r, (name, body) in enumerate(metrics["stress"].items(), start=2):
        stress.cell(r, 1, name)
        for c, key in enumerate(keys, start=2):
            stress.cell(r, c, body["parts_pct"].get(key, 0.0))
        stress.cell(r, len(keys) + 2, f"=SUM(B{r}:{chr(65 + len(keys))}{r})")
    bottom = len(metrics["stress"]) + 1
    bars = BarChart()
    bars.type, bars.grouping, bars.overlap = "bar", "stacked", 100
    bars.title, bars.height, bars.width = "Change in the book by scenario, %", 10, 24
    bars.add_data(
        Reference(stress, min_col=2, max_col=len(keys) + 1, min_row=1, max_row=bottom),
        titles_from_data=True,
    )
    bars.set_categories(Reference(stress, min_col=1, min_row=2, max_row=bottom))
    tidy(bars)
    stress.add_chart(bars, f"A{bottom + 3}")

    checks = book.create_sheet("Model checks")
    header(checks, 1, ["Model", "Exceptions", "Expected", "Kupiec p", "Most in 250 days",
                       "Passes at 5%"], [28, 12, 10, 10, 17, 13])  # fmt: skip
    for r, (key, m) in enumerate(metrics["models"].items(), start=2):
        values = (LABELS[key], m["exceptions"], m["expected"], m["kupiec_p"],
                  m["max_250d_exceptions"])  # fmt: skip
        for c, item in enumerate(values, start=1):
            checks.cell(r, c, item)
        checks.cell(r, 6, f'=IF(D{r}>=0.05,"Yes","No")')
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def build_deck(metrics: dict[str, Any], path: Path) -> None:
    """Four slides. Each title says what the slide shows."""
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt

    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    latest, stress = metrics["latest"], metrics["stress"]

    def slide(title: str, note: str) -> Any:
        page = deck.slides.add_slide(deck.slide_layouts[5])
        head = page.shapes.title
        head.left, head.top, head.width, head.height = (
            Inches(0.6), Inches(0.4), Inches(12.1), Inches(1.0))  # fmt: skip
        head.text = title
        head.text_frame.paragraphs[0].runs[0].font.size = Pt(28)
        head.text_frame.paragraphs[0].runs[0].font.bold = True
        head.text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT
        box = page.shapes.add_textbox(Inches(0.6), Inches(6.7), Inches(12.1), Inches(0.5))
        box.text_frame.text = note
        box.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
        return page

    def table(page: Any, rows: list[list[str]], widths: list[float]) -> Any:
        shape = page.shapes.add_table(
            len(rows),
            len(rows[0]),
            Inches(0.6),
            Inches(1.7),
            Inches(sum(widths)),
            Inches(0.55 * len(rows)),
        )
        for c, width in enumerate(widths):
            shape.table.columns[c].width = Inches(width)
        for r, row in enumerate(rows):
            for c, text in enumerate(row):
                cell = shape.table.cell(r, c)
                cell.text = text
                cell.text_frame.paragraphs[0].runs[0].font.size = Pt(18)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                if r == 0:
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = RGBColor.from_string(NAVY)
        return shape.table

    rows = indicators(metrics)
    states = [status(v, a, r) for _, v, a, r, _ in rows]
    red = states.count("Red")
    verb = "is" if red == 1 else "are"
    page = slide(
        f"{red} of {len(rows)} risk indicators {verb} red on {metrics['last_scored_date']}",
        "The limits are examples chosen for this project, not a bank's limits.",
    )
    body = [["Indicator", "Value", "Amber above", "Red above", "Status"]]
    body += [[n, f"{v:.1f}".removesuffix(".0") + f" {u}", f"{a:g}", f"{r:g}", s]
             for (n, v, a, r, u), s in zip(rows, states, strict=True)]  # fmt: skip
    grid = table(page, body, [5.0, 2.9, 1.6, 1.4, 1.2])
    for r, state in enumerate(states, start=1):
        cell = grid.cell(r, 4)
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor.from_string(STATUS[state])

    worst = min(stress, key=lambda k: stress[k]["total_pct"])
    page = slide(
        f"A repeat of the worst scenario ({worst}) would cost "
        f"{-stress[worst]['total_pct']:.1f}% of the book",
        "Replays use real market moves. Set shocks are round numbers chosen by hand.",
    )
    data = CategoryChartData()
    data.categories = list(stress)[::-1]
    data.add_series("Change in the book, %", [stress[k]["total_pct"] for k in list(stress)[::-1]])
    frame = page.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.6), Inches(1.5), Inches(12.1), Inches(5.1), data
    )
    chart = frame.chart
    chart.has_legend = False
    chart.has_title = False
    chart.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    chart.category_axis.tick_labels.font.size = Pt(14)
    chart.value_axis.visible = False
    chart.value_axis.has_major_gridlines = False
    plot = chart.plots[0]
    plot.gap_width = 60
    plot.series[0].invert_if_negative = False
    plot.series[0].format.fill.solid()
    plot.series[0].format.fill.fore_color.rgb = RGBColor.from_string(BLUE)
    plot.has_data_labels = True
    plot.data_labels.font.size = Pt(14)
    plot.data_labels.number_format, plot.data_labels.number_format_is_linked = "0.0", False
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END

    shares = latest["risk_share_pct"]
    top = max(shares, key=shares.__getitem__)
    page = slide(
        f"{ASSETS[top][0]} bring {shares[top]:.0f}% of the risk "
        f"from {100 * metrics['weights'][top]:.0f}% of the money",
        f"Holding the seven together cuts the VaR by {latest['diversification_cut_pct']:.0f}% "
        "against adding up each one alone.",
    )
    body = [["Asset", "Share of money", "Share of risk", "VaR on its own"]]
    body += [[ASSETS[k][0], f"{100 * w:.0f}%", f"{shares[k]:.0f}%",
              f"{latest['standalone_var_pct'][k]:.2f}%"]
             for k, w in metrics["weights"].items()]  # fmt: skip
    table(page, body, [4.0, 2.4, 2.4, 2.4])

    models = metrics["models"]
    passed = [LABELS[k] for k, m in models.items() if m["kupiec_p"] >= 0.05]
    best = min(models, key=lambda k: abs(models[k]["exceptions"] - models[k]["expected"]))
    title = (
        f"{len(passed)} of {len(models)} models pass the coverage test"
        if passed
        else f"No model passes the coverage test. {LABELS[best]} comes closest"
    )
    page = slide(title, f"99% VaR on {metrics['scored_days']:,} days. Kupiec test at the 5% level.")
    body = [["Model", "Bad days", "Expected", "Kupiec p", "Most in 250 days"]]
    body += [[LABELS[k], str(m["exceptions"]), str(m["expected"]), f"{m['kupiec_p']:.3f}",
              str(m["max_250d_exceptions"])] for k, m in metrics["models"].items()]  # fmt: skip
    table(page, body, [4.4, 1.8, 1.8, 1.8, 2.3])
    path.parent.mkdir(parents=True, exist_ok=True)
    deck.save(str(path))


def main(reports: Path = REPORTS) -> None:
    metrics = json.loads((reports / "multi_asset.json").read_text(encoding="utf-8"))
    with (reports / "multi_asset_last_year.csv").open(encoding="utf-8", newline="") as handle:
        history = list(csv.DictReader(handle))
    build_workbook(metrics, history, reports / "risk_pack.xlsx")
    build_deck(metrics, reports / "risk_pack.pptx")
    for name, value, amber, red, unit in indicators(metrics):
        print(f"{status(value, amber, red):<6} {name}: {value:g} {unit}")


if __name__ == "__main__":
    main()

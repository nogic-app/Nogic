"""Render a data chart for a Markdown table in a generated PDF memo.

Technical memos often state quantities in a Markdown table. ReportLab has no
native chart flowable, so the table's numeric column is drawn with Matplotlib
into a PNG that is inserted above the table. The chart is derived only from
figures the document already contains; no values are invented.
"""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass

_TABLE_ROW = re.compile(r"^\s*\|(.+)\|\s*$")
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?\s*$")
_NUMBER = re.compile(r"-?\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?")
_UNIT = re.compile(
    r"(mm|cm|m\u00b2|m2|m\u00b3|m3|ha|%|\u00b0c|kg|t|dh|mad|jours?|mois|ans?|m)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ChartTable:
    """One parsed numeric table ready to be drawn."""

    title: str
    labels: list[str]
    values: list[float]
    unit: str


def _clean_cell(cell: str) -> str:
    text = str(cell or "").replace("**", "").replace("__", "").strip()
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    return text.strip("` ").strip()


def _parse_number(cell: str) -> tuple[float, str] | None:
    text = _clean_cell(cell)
    match = _NUMBER.search(text)
    if not match:
        return None
    raw = match.group(0).replace("\u00a0", "").replace("\u202f", "")
    raw = raw.replace(" ", "")
    if "," in raw and "." in raw:
        raw = raw.replace(".", "").replace(",", ".")
    else:
        raw = raw.replace(",", ".")
    try:
        value = float(raw)
    except ValueError:
        return None
    unit_match = _UNIT.search(text[match.end() :])
    unit = unit_match.group(1) if unit_match else ""
    return value, unit


def _table_rows(markdown: str) -> list[list[list[str]]]:
    """Return every Markdown table as a list of rows of cells."""
    tables: list[list[list[str]]] = []
    current: list[list[str]] = []
    for raw in str(markdown or "").splitlines():
        line = raw.rstrip()
        if _TABLE_RULE.match(line):
            continue
        match = _TABLE_ROW.match(line)
        if not match:
            if current:
                tables.append(current)
                current = []
            continue
        cells = [_clean_cell(cell) for cell in match.group(1).split("|")]
        cells = [cell for cell in cells if cell]
        if cells:
            current.append(cells)
    if current:
        tables.append(current)
    return tables


def chart_table(markdown: str) -> ChartTable | None:
    """Pick the first table with at least three numeric rows."""
    for rows in _table_rows(markdown):
        if len(rows) < 4:
            continue
        header, body = rows[0], rows[1:]
        for column in range(len(header)):
            values: list[float] = []
            labels: list[str] = []
            unit = ""
            for row in body:
                if column >= len(row):
                    continue
                parsed = _parse_number(row[column])
                if parsed is None:
                    continue
                label = next(
                    (
                        cell
                        for index, cell in enumerate(row)
                        if index != column and cell and _parse_number(cell) is None
                    ),
                    "",
                )
                if not label:
                    continue
                values.append(parsed[0])
                labels.append(label[:38])
                unit = unit or parsed[1]
            if len(values) >= 3:
                title = header[column] or "Données clés"
                return ChartTable(title=title, labels=labels, values=values, unit=unit)
    return None


def render_chart_png(table: ChartTable, output_dir: str | None = None) -> str:
    """Draw a horizontal bar chart and return the PNG path."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    directory = output_dir or tempfile.mkdtemp(prefix="nogic_chart_")
    path = os.path.join(directory, "memo_chart.png")
    ordered = sorted(zip(table.labels, table.values), key=lambda item: abs(item[1]))
    labels = [item[0] for item in ordered]
    values = [item[1] for item in ordered]
    figure_height = max(2.6, min(6.0, 0.45 * len(labels) + 1.2))
    figure, axis = plt.subplots(figsize=(8.2, figure_height))
    axis.barh(labels, values, color="#4A6B4E")
    axis.set_title(table.title, fontsize=11, color="#1F1F1D", loc="left")
    axis.tick_params(axis="both", labelsize=8, colors="#2B2B28")
    for spine in ("top", "right"):
        axis.spines[spine].set_visible(False)
    axis.grid(axis="x", color="#D9D9D4", linewidth=0.6, alpha=0.7)
    axis.set_axisbelow(True)
    if table.unit:
        axis.set_xlabel(table.unit, fontsize=8, color="#6B6B66")
    figure.tight_layout()
    figure.savefig(path, dpi=150, facecolor="white")
    plt.close(figure)
    return path


def chart_for_markdown(markdown: str) -> tuple[str, str] | None:
    """Return ``(png_path, title)`` for the first chartable table, if any."""
    table = chart_table(markdown)
    if table is None:
        return None
    try:
        return render_chart_png(table), table.title
    except Exception:  # noqa: BLE001 - a missing chart must not fail the export
        return None

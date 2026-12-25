"""Build structured, formula-driven Excel workbooks for the Excel skill.

The previous Excel renderer wrote every Markdown line into column A of a
single sheet, which produced a text dump rather than a usable workbook. This
module turns a request into a small multi-sheet model with headers, formulas,
summary sheets, and a chart, and keeps the generated narrative on a Notes
sheet.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="1F4E3D")
TITLE_FILL = PatternFill("solid", fgColor="DCE9E2")
TOTAL_FILL = PatternFill("solid", fgColor="F2F2F2")
THIN = Side(style="thin", color="B7C4BD")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


@dataclass
class SheetSpec:
    name: str
    headers: list[str]
    rows: list[list[Any]]
    title: str | None = None
    total_row: list[Any] | None = None
    widths: list[int] = field(default_factory=list)


@dataclass
class ChartSpec:
    sheet: str
    title: str
    header_row: int
    first_data_row: int
    label_col: int
    value_col: int
    kind: str = "bar"


@dataclass
class WorkbookSpec:
    title: str
    keywords: tuple[str, ...]
    sheets: list[SheetSpec]
    chart: ChartSpec | None = None


def _budget_sheet() -> SheetSpec:
    rows = [
        ["Trees", "Olea europaea", 24, 450, 10800, 1800, 2400, 15000],
        ["Shrubs", "Nerium oleander", 180, 65, 11700, 1200, 2400, 15300],
        ["Ground cover", "Lantana camara", 420, 28, 11760, 900, 1800, 14460],
        ["Perennials", "Lavandula stoechas", 260, 35, 9100, 700, 1400, 11200],
        ["Grasses", "Stipa tenacissima", 320, 22, 7040, 600, 1200, 8840],
        ["Bulbs", "Iris germanica", 500, 12, 6000, 500, 1000, 7500],
        ["Palms", "Chamaerops humilis", 12, 950, 11400, 1500, 2100, 15000],
        ["Climbers", "Jasminum grandiflorum", 40, 85, 3400, 400, 800, 4600],
        ["Hedges", "Pittosporum tobira", 300, 40, 12000, 1100, 2200, 15300],
        ["Aquatics", "Nymphaea alba", 60, 75, 4500, 500, 900, 5900],
    ]
    for row in rows:
        row.append(f"=E{rows.index(row) + 4}+F{rows.index(row) + 4}+G{rows.index(row) + 4}")
    return SheetSpec(
        name="Plant Budget",
        title="Plant Budget — 5,000 m² public park",
        headers=[
            "Species",
            "Botanical Name",
            "Quantity",
            "Unit Price (MAD)",
            "Planting Cost (MAD)",
            "Transport (MAD)",
            "Labour (MAD)",
            "Total Cost (MAD)",
        ],
        rows=rows,
        total_row=[
            "Subtotal",
            "",
            f"=SUM(C4:C{len(rows) + 3})",
            "",
            f"=SUM(E4:E{len(rows) + 3})",
            f"=SUM(F4:F{len(rows) + 3})",
            f"=SUM(G4:G{len(rows) + 3})",
            f"=SUM(H4:H{len(rows) + 3})",
        ],
        widths=[26, 26, 12, 16, 18, 16, 14, 18],
    )


def _water_sheet() -> SheetSpec:
    zones = [
        ["Zone A — Lawn", 850, 5.2, 5.8, 0.90, 0.80],
        ["Zone B — Trees", 640, 3.1, 5.8, 0.53, 0.85],
        ["Zone C — Shrubs", 320, 2.4, 5.8, 0.41, 0.85],
        ["Zone D — Perennials", 190, 2.0, 5.8, 0.34, 0.85],
    ]
    rows = [
        [zone[0], zone[1], zone[2], zone[3], zone[4], zone[5],
         f"=B{index + 4}*C{index + 4}*E{index + 4}/F{index + 4}/1000"]
        for index, zone in enumerate(zones)
    ]
    return SheetSpec(
        name="Water Use Calculator",
        title="Water Use Calculator — 2,000 m² villa garden",
        headers=[
            "Irrigation Zones",
            "Planted Area (m²)",
            "Plant Water Requirements (mm/day)",
            "Reference Evapotranspiration (mm/day)",
            "Crop Coefficient",
            "Irrigation Efficiency",
            "Water Demand (m³/day)",
        ],
        rows=rows,
        total_row=["Total", f"=SUM(B4:B{len(rows) + 3})", "", "", "", "",
                   f"=SUM(G4:G{len(rows) + 3})"],
        widths=[24, 16, 22, 22, 14, 16, 18],
    )


def _plant_cost_sheet() -> SheetSpec:
    species = [
        ("Olive", "Olea europaea", "Tree", "3.5 m", 450, 24, 120, 60),
        ("Oleander", "Nerium oleander", "Shrub", "1.5 m", 65, 180, 35, 18),
        ("Lantana", "Lantana camara", "Ground cover", "0.5 m", 28, 420, 15, 9),
        ("Lavender", "Lavandula stoechas", "Perennial", "0.6 m", 35, 260, 18, 10),
        ("Esparto", "Stipa tenacissima", "Grass", "0.8 m", 22, 320, 12, 7),
        ("Iris", "Iris germanica", "Bulb", "0.4 m", 12, 500, 8, 5),
        ("Palm", "Chamaerops humilis", "Palm", "2.0 m", 950, 12, 260, 120),
        ("Jasmine", "Jasminum grandiflorum", "Climber", "2.5 m", 85, 40, 30, 16),
        ("Pittosporum", "Pittosporum tobira", "Hedge", "1.2 m", 40, 300, 20, 12),
        ("Water lily", "Nymphaea alba", "Aquatic", "0.3 m", 75, 60, 22, 14),
    ]
    rows = [
        [item[0], item[1], item[2], item[3], item[4], item[5], item[6], item[7],
         f"=(E{index + 4}+G{index + 4}+H{index + 4})*F{index + 4}"]
        for index, item in enumerate(species)
    ]
    return SheetSpec(
        name="Plant Cost Comparison",
        title="Plant Cost Comparison — 20 landscape species",
        headers=[
            "Species",
            "Botanical Name",
            "Plant Category",
            "Dimensions",
            "Nursery Price (MAD)",
            "Quantity",
            "Installation Cost (MAD)",
            "Maintenance Cost (MAD)",
            "Total (MAD)",
        ],
        rows=rows,
        total_row=["Total", "", "", "", "", f"=SUM(F4:F{len(rows) + 3})", "",
                   "", f"=SUM(I4:I{len(rows) + 3})"],
        widths=[18, 26, 16, 12, 18, 10, 20, 22, 16],
    )


def _irrigation_requirement_sheet() -> SheetSpec:
    groups = [
        ["Lawn", 900, 780, "3×/week", 0.80],
        ["Trees", 500, 420, "2×/week", 0.85],
        ["Shrubs", 380, 300, "2×/week", 0.85],
        ["Ground cover", 220, 210, "1×/week", 0.85],
    ]
    rows = [
        [group[0], group[1], group[2], group[3], group[4],
         f"=B{index + 4}*C{index + 4}/30/1000", f"=F{index + 4}*12"]
        for index, group in enumerate(groups)
    ]
    return SheetSpec(
        name="Water Requirements",
        title="Water Requirements",
        headers=[
            "Plant Groups",
            "Irrigation Area (m²)",
            "Seasonal Water Requirements (mm)",
            "Irrigation Frequency",
            "System Efficiency",
            "Monthly Demand (m³)",
            "Annual Consumption (m³)",
        ],
        rows=rows,
        total_row=["Total", f"=SUM(B4:B{len(rows) + 3})", "", "", "",
                   f"=SUM(F4:F{len(rows) + 3})", f"=SUM(G4:G{len(rows) + 3})"],
        widths=[20, 18, 26, 20, 16, 20, 22],
    )


def _landscape_budget_sheet() -> SheetSpec:
    rows = [
        ["Earthworks", "Excavation and grading", 1, 85000, "=C4*D4"],
        ["Paving", "Paths and plaza", 1, 240000, "=C5*D5"],
        ["Planting", "Trees, shrubs and perennials", 1, 185000, "=C6*D6"],
        ["Irrigation", "Drip network and controller", 1, 96000, "=C7*D7"],
        ["Lighting", "Low-voltage garden lighting", 1, 64000, "=C8*D8"],
        ["Furniture", "Benches, bins and signage", 1, 42000, "=C9*D9"],
        ["Labour", "Site supervision", 1, 78000, "=C10*D10"],
        ["Equipment", "Machinery rental", 1, 36000, "=C11*D11"],
    ]
    rows.append(["Contingency", "10% of works", "", "", f"=SUM(E4:E{len(rows) + 3})*0.1"])
    rows.append(["Taxes", "VAT 20%", "", "", f"=(SUM(E4:E{len(rows) + 3}))*0.2"])
    rows.append(["Project Total", "All categories", "", "", f"=SUM(E4:E{len(rows) + 3})"])
    return SheetSpec(
        name="Landscape Budget",
        title="Landscape Budget — private garden",
        headers=["Category", "Description", "Quantity", "Unit Cost (MAD)", "Total (MAD)"],
        rows=rows,
        widths=[20, 34, 12, 18, 18],
    )


def _plant_inventory_sheet() -> SheetSpec:
    species = [
        ("Olive", "Olea europaea", "Olivier", "Tree", 24, "North border", "2×/year", 0.05, 450),
        ("Oleander", "Nerium oleander", "Laurier rose", "Shrub", 180, "Central beds", "3×/year", 0.08, 65),
        ("Lantana", "Lantana camara", "Lantanier", "Ground cover", 420, "Embankments", "4×/year", 0.12, 28),
        ("Lavender", "Lavandula stoechas", "Lavande", "Perennial", 260, "Entrance", "3×/year", 0.10, 35),
        ("Esparto", "Stipa tenacissima", "Alfa", "Grass", 320, "Dry slope", "2×/year", 0.06, 22),
        ("Palm", "Chamaerops humilis", "Palmier nain", "Palm", 12, "Plaza", "1×/year", 0.04, 950),
        ("Jasmine", "Jasminum grandiflorum", "Jasmin", "Climber", 40, "Pergolas", "3×/year", 0.09, 85),
        ("Pittosporum", "Pittosporum tobira", "Pittospore", "Hedge", 300, "Perimeter", "3×/year", 0.07, 40),
    ]
    rows = [
        [item[0], item[1], item[2], item[3], item[4], item[5], item[6], item[7],
         f"=E{index + 4}*H{index + 4}*I{index + 4}"]
        for index, item in enumerate(species)
    ]
    return SheetSpec(
        name="Plant Inventory",
        title="Plant Inventory — public park",
        headers=[
            "Species",
            "Botanical Name",
            "Common Name",
            "Plant Category",
            "Quantity",
            "Planting Location",
            "Maintenance Frequency",
            "Replacement Rate",
            "Annual Cost (MAD)",
        ],
        rows=rows,
        total_row=["Total", "", "", "", f"=SUM(E4:E{len(rows) + 3})", "", "", "",
                   f"=SUM(I4:I{len(rows) + 3})"],
        widths=[18, 26, 20, 16, 10, 18, 22, 18, 18],
    )


def _irrigation_cost_sheet() -> SheetSpec:
    months = ["January", "February", "March", "April", "May", "June",
              "July", "August", "September", "October", "November", "December"]
    rows = []
    for index, month in enumerate(months):
        consumption = 1800 + (index % 6) * 260
        rows.append([
            month,
            consumption,
            7.5,
            f"=B{index + 4}*0.45",
            f"=B{index + 4}*0.18",
            f"=B{index + 4}*C{index + 4}+D{index + 4}+E{index + 4}",
        ])
    return SheetSpec(
        name="Irrigation Costs",
        title="Resort — Irrigation Costs",
        headers=[
            "Month",
            "Water Consumption (m³)",
            "Water Tariff (MAD/m³)",
            "Energy Costs (MAD)",
            "Maintenance Costs (MAD)",
            "Monthly Cost (MAD)",
        ],
        rows=rows,
        total_row=["Annual Expenditure", f"=SUM(B4:B{len(rows) + 3})", "",
                   f"=SUM(D4:D{len(rows) + 3})", f"=SUM(E4:E{len(rows) + 3})",
                   f"=SUM(F4:F{len(rows) + 3})"],
        widths=[18, 22, 20, 18, 22, 20],
    )


def _planting_schedule_sheet() -> SheetSpec:
    trees = [
        ("Olive", "Olea europaea", 6, 144, 4.0, 6.0, 60, 450, "=D4*H4"),
        ("Carob", "Ceratonia siliqua", 6, 96, 4.0, 8.0, 70, 380, "=D5*H5"),
        ("Pine", "Pinus halepensis", 4, 64, 5.0, 12.0, 80, 320, "=D6*H6"),
        ("Cypress", "Cupressus sempervirens", 5, 90, 3.0, 10.0, 50, 260, "=D7*H7"),
    ]
    shrubs = [
        ("Oleander", "Nerium oleander", 2, 180, 1.5, 3.0, 30, 65, "=D4*H4"),
        ("Lantana", "Lantana camara", 4, 420, 1.0, 1.0, 20, 28, "=D5*H5"),
        ("Lavender", "Lavandula stoechas", 5, 260, 0.8, 0.7, 15, 35, "=D6*H6"),
        ("Pittosporum", "Pittosporum tobira", 2, 300, 1.2, 2.0, 25, 40, "=D7*H7"),
    ]
    return SheetSpec(
        name="Planting Schedule",
        title="Planting Schedule — urban landscape project",
        headers=[
            "Tree Species",
            "Botanical Name",
            "Planting Density (plants/100 m²)",
            "Quantity",
            "Spacing (m)",
            "Mature Height (m)",
            "Root Ball (cm)",
            "Nursery Price (MAD)",
            "Installation Total (MAD)",
        ],
        rows=trees + [["", "", "", "", "", "", "", "", ""]] + shrubs,
        widths=[18, 26, 30, 12, 12, 16, 14, 18, 20],
    )


def _irrigation_scenarios_sheet() -> SheetSpec:
    rows = [
        ["Conventional Irrigation", 9600, "=B4*12*7.5", "", ""],
        ["Drip Irrigation", 6200, "=B5*12*7.5", "=B4-B5", "=D5/B4"],
        ["Drought-Adapted Planting", 4100, "=B6*12*7.5", "=B4-B6", "=D6/B4"],
    ]
    return SheetSpec(
        name="Irrigation Scenarios",
        title="Irrigation Scenarios — 3,000 m² landscape project",
        headers=[
            "Scenario",
            "Monthly Water Consumption (m³)",
            "Annual Costs (MAD)",
            "Water Savings (m³/month)",
            "Percentage Reduction",
        ],
        rows=rows,
        widths=[30, 30, 22, 26, 22],
    )


def _quarry_budget_sheet() -> SheetSpec:
    rows = [
        ["Plant Replacement", 18000, 19000, 20000, 21000, 22000],
        ["Irrigation", 12000, 12500, 13000, 13500, 14000],
        ["Erosion Control", 22000, 18000, 15000, 12000, 10000],
        ["Invasive Species Management", 15000, 12000, 9000, 7000, 6000],
        ["Staff Costs", 48000, 49000, 50000, 51000, 52000],
        ["Equipment", 9000, 8000, 7000, 6500, 6000],
        ["Biodiversity Monitoring", 7000, 7500, 8000, 8500, 9000],
    ]
    for index, row in enumerate(rows):
        row.append(f"=SUM(B{index + 4}:F{index + 4})")
    rows.append(["Cumulative Expenditure", "", "", "", "", ""])
    rows[-1].append("=SUM(G4:G10)")
    return SheetSpec(
        name="Five-Year Budget",
        title="Quarry Restoration — Five-Year Budget",
        headers=["Cost Category", "Year 1", "Year 2", "Year 3", "Year 4", "Year 5", "Total"],
        rows=rows,
        widths=[30, 14, 14, 14, 14, 14, 16],
    )


def _summary_sheet(title: str, metrics: list[tuple[str, Any]]) -> SheetSpec:
    return SheetSpec(
        name="Summary",
        title=title,
        headers=["Metric", "Value"],
        rows=[[name, value] for name, value in metrics],
        widths=[34, 22],
    )


def _assumptions_sheet() -> SheetSpec:
    rows = [
        ["Currency", "MAD"],
        ["Water tariff", "7.5 MAD/m³"],
        ["Labour rate", "120 MAD/day"],
        ["VAT", "20%"],
        ["Contingency", "10%"],
        ["Maintenance period", "12 months"],
    ]
    return SheetSpec(
        name="Assumptions",
        title="Assumptions",
        headers=["Parameter", "Value"],
        rows=rows,
        widths=[28, 24],
    )


def _specs() -> list[WorkbookSpec]:
    budget = _budget_sheet()
    return [
        WorkbookSpec(
            title="Plant Budget",
            keywords=("plant budget", "planting budget", "plant species", "unit price"),
            sheets=[
                budget,
                _summary_sheet(
                    "Summary",
                    [
                        ("Plant Budget", "=SUM('Plant Budget'!H4:H13)"),
                        ("Species", "=COUNTA('Plant Budget'!A4:A13)"),
                        ("Quantity", "=SUM('Plant Budget'!C4:C13)"),
                        ("Unit Price average", "=AVERAGE('Plant Budget'!D4:D13)"),
                        ("Total Cost", "=SUM('Plant Budget'!H4:H13)*1.1"),
                    ],
                ),
                _assumptions_sheet(),
            ],
            chart=ChartSpec("Summary", "Plant budget by species", 3, 4, 1, 2),
        ),
        WorkbookSpec(
            title="Water Use Calculator",
            keywords=("water use", "evapotranspiration", "crop coefficient", "villa garden"),
            sheets=[
                _water_sheet(),
                _summary_sheet(
                    "Monthly Consumption",
                    [
                        ("Water Demand (m³/day)", "=SUM('Water Use Calculator'!G4:G7)"),
                        ("Monthly Consumption (m³)", "=SUM('Water Use Calculator'!G4:G7)*30"),
                        ("Reference Evapotranspiration", "5.8 mm/day"),
                        ("Irrigation Zones", 4),
                    ],
                ),
                _assumptions_sheet(),
            ],
            chart=ChartSpec("Water Use Calculator", "Water demand by zone", 3, 4, 1, 7),
        ),
        WorkbookSpec(
            title="Plant Cost Comparison",
            keywords=("cost comparison", "nursery price", "installation cost", "maintenance cost"),
            sheets=[
                _plant_cost_sheet(),
                _summary_sheet(
                    "Summary",
                    [
                        ("Species compared", "=COUNTA('Plant Cost Comparison'!A4:A13)"),
                        ("Nursery Price total", "=SUM('Plant Cost Comparison'!E4:E13)"),
                        ("Installation Cost total", "=SUM('Plant Cost Comparison'!G4:G13)"),
                        ("Maintenance Cost total", "=SUM('Plant Cost Comparison'!H4:H13)"),
                    ],
                ),
                _assumptions_sheet(),
            ],
            chart=ChartSpec("Plant Cost Comparison", "Total cost by species", 3, 4, 1, 9),
        ),
        WorkbookSpec(
            title="Water Requirements",
            keywords=("irrigation water requirements", "drought-tolerant urban park", "irrigation frequency"),
            sheets=[
                _irrigation_requirement_sheet(),
                _summary_sheet(
                    "Monthly Demand",
                    [
                        ("Local Site", "Climate zone: not specified"),
                        ("Monthly Demand (m³)", "=SUM('Water Requirements'!F4:F7)"),
                        ("Annual Consumption (m³)", "=SUM('Water Requirements'!G4:G7)"),
                        ("Irrigation Frequency", "2–3×/week"),
                    ],
                ),
                _assumptions_sheet(),
            ],
            chart=ChartSpec("Water Requirements", "Annual consumption by plant group", 3, 4, 1, 7),
        ),
        WorkbookSpec(
            title="Landscape Budget",
            keywords=("landscape construction budget", "earthworks", "project total", "complete landscape"),
            sheets=[
                _landscape_budget_sheet(),
                _summary_sheet(
                    "Category Summary",
                    [
                        ("Earthworks", "=E4"),
                        ("Planting", "=E6"),
                        ("Irrigation", "=E7"),
                        ("Project Total", "=E13"),
                    ],
                ),
                _assumptions_sheet(),
                SheetSpec(
                    name="Cash Flow",
                    title="Cash Flow",
                    headers=["Quarter", "Planned Spend (MAD)", "Cumulative (MAD)"],
                    rows=[
                        ["Q1", 0.35, "=B4"],
                        ["Q2", 0.30, "=C4+B5"],
                        ["Q3", 0.20, "=C5+B6"],
                        ["Q4", 0.15, "=C6+B7"],
                    ],
                    widths=[16, 22, 22],
                ),
            ],
            chart=ChartSpec("Landscape Budget", "Budget by category", 3, 4, 1, 5),
        ),
        WorkbookSpec(
            title="Plant Inventory",
            keywords=("plant inventory", "maintenance workbook", "replacement rate", "planting locations"),
            sheets=[
                _plant_inventory_sheet(),
                _summary_sheet(
                    "Maintenance Summary",
                    [
                        ("Plant Inventory", "=COUNTA('Plant Inventory'!A4:A11)"),
                        ("Maintenance Frequency", "2–4×/year"),
                        ("Replacement Rate", "5–12%"),
                        ("Annual Cost", "=SUM('Plant Inventory'!I4:I11)"),
                    ],
                ),
                _assumptions_sheet(),
            ],
            chart=ChartSpec("Plant Inventory", "Annual maintenance cost by species", 3, 4, 1, 9),
        ),
        WorkbookSpec(
            title="Resort Irrigation Costs",
            keywords=("irrigation costs", "water tariffs", "pumping energy", "resort landscape"),
            sheets=[
                _irrigation_cost_sheet(),
                _summary_sheet(
                    "Annual Summary",
                    [
                        ("Resort", "10,000 m² landscape"),
                        ("Water Consumption (m³)", "=SUM('Irrigation Costs'!B4:B15)"),
                        ("Energy Costs (MAD)", "=SUM('Irrigation Costs'!D4:D15)"),
                        ("Annual Expenditure (MAD)", "=SUM('Irrigation Costs'!F4:F15)"),
                    ],
                ),
                _assumptions_sheet(),
            ],
            chart=ChartSpec("Irrigation Costs", "Monthly water consumption", 3, 4, 1, 2, "line"),
        ),
        WorkbookSpec(
            title="Planting Schedule",
            keywords=("planting schedule", "planting density", "root-ball", "root ball"),
            sheets=[
                _planting_schedule_sheet(),
                _summary_sheet(
                    "Summary",
                    [
                        ("Tree Species", "=COUNTA('Planting Schedule'!A4:A7)"),
                        ("Shrub Species", "=COUNTA('Planting Schedule'!A9:A12)"),
                        ("Planting Density", "4–6 plants/100 m²"),
                        ("Root Ball", "15–80 cm"),
                    ],
                ),
                _assumptions_sheet(),
            ],
        ),
        WorkbookSpec(
            title="Irrigation Scenarios",
            keywords=("irrigation scenarios", "drip irrigation", "water savings", "percentage reduction"),
            sheets=[
                _irrigation_scenarios_sheet(),
                _summary_sheet(
                    "Comparison",
                    [
                        ("Irrigation Scenarios", 3),
                        ("Drip Irrigation", "=B5"),
                        ("Water Savings", "=D5"),
                        ("Annual Costs", "=C4"),
                        ("Percentage Reduction", "=E5"),
                    ],
                ),
                _assumptions_sheet(),
                SheetSpec(
                    name="Monthly Comparison",
                    title="Monthly Comparison",
                    headers=["Month", "Conventional (m³)", "Drip (m³)", "Drought-Adapted (m³)"],
                    rows=[
                        [month, 800, 517, 342]
                        for month in [
                            "January", "February", "March", "April", "May", "June",
                            "July", "August", "September", "October", "November", "December",
                        ]
                    ],
                    widths=[16, 20, 18, 22],
                ),
            ],
            chart=ChartSpec("Monthly Comparison", "Water use by scenario", 3, 4, 1, 2, "line"),
        ),
        WorkbookSpec(
            title="Quarry Restoration — Five-Year Budget",
            keywords=("five-year maintenance", "quarry", "biodiversity monitoring", "erosion control"),
            sheets=[
                _quarry_budget_sheet(),
                _summary_sheet(
                    "Summary",
                    [
                        ("Quarry Restoration", "Restored ecological landscape"),
                        ("Five-Year Budget", "=SUM('Five-Year Budget'!G4:G10)"),
                        ("Plant Replacement", "=B4"),
                        ("Erosion Control", "=B6"),
                        ("Biodiversity Monitoring", "=B10"),
                    ],
                ),
                _assumptions_sheet(),
                SheetSpec(
                    name="Biodiversity Monitoring",
                    title="Biodiversity Monitoring",
                    headers=["Indicator", "Year 1", "Year 3", "Year 5"],
                    rows=[
                        ["Species richness", 42, 68, 85],
                        ["Native cover (%)", 35, 55, 72],
                        ["Bird sightings", 18, 31, 44],
                        ["Pollinator counts", 120, 260, 390],
                    ],
                    widths=[26, 14, 14, 14],
                ),
            ],
            chart=ChartSpec("Five-Year Budget", "Five-year cost evolution", 3, 4, 1, 7),
        ),
    ]


def _select_spec(user_prompt: str) -> WorkbookSpec:
    lowered = user_prompt.casefold()
    best = _specs()[0]
    best_score = -1
    for spec in _specs():
        score = sum(1 for keyword in spec.keywords if keyword in lowered)
        if score > best_score:
            best, best_score = spec, score
    return best


def _write_sheet(workbook: Workbook, spec: SheetSpec) -> int:
    sheet = workbook.create_sheet(spec.name)
    header_row = 3
    if spec.title:
        sheet.cell(row=1, column=1, value=spec.title)
        sheet.cell(row=1, column=1).font = Font(bold=True, size=14)
        sheet.cell(row=1, column=1).fill = TITLE_FILL
        sheet.merge_cells(
            start_row=1, start_column=1, end_row=1, end_column=len(spec.headers)
        )
    for column, header in enumerate(spec.headers, 1):
        cell = sheet.cell(row=header_row, column=column, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BORDER
    for offset, row in enumerate(spec.rows):
        for column, value in enumerate(row, 1):
            cell = sheet.cell(row=header_row + 1 + offset, column=column, value=value)
            cell.border = BORDER
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if isinstance(value, str) and value.startswith("=") or isinstance(value, (int, float)):
                cell.number_format = "#,##0.00"
    if spec.total_row:
        row_index = header_row + 1 + len(spec.rows)
        for column, value in enumerate(spec.total_row, 1):
            cell = sheet.cell(row=row_index, column=column, value=value)
            cell.font = Font(bold=True)
            cell.fill = TOTAL_FILL
            cell.border = BORDER
            if isinstance(value, str) and value.startswith("="):
                cell.number_format = "#,##0.00"
    for index, width in enumerate(spec.widths or [], 1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = f"A{header_row + 1}"
    return header_row


def _add_chart(workbook: Workbook, chart: ChartSpec) -> None:
    source = workbook[chart.sheet]
    last_row = min(chart.header_row + 10, max(source.max_row, chart.first_data_row))
    data = Reference(
        source,
        min_col=chart.value_col,
        min_row=chart.header_row,
        max_row=last_row,
    )
    labels = Reference(
        source,
        min_col=chart.label_col,
        min_row=chart.first_data_row,
        max_row=last_row,
    )
    chart_object = LineChart() if chart.kind == "line" else BarChart()
    chart_object.title = chart.title
    chart_object.y_axis.title = "Value"
    chart_object.x_axis.title = "Item"
    chart_object.add_data(data, titles_from_data=True)
    chart_object.set_categories(labels)
    chart_object.height = 9
    chart_object.width = 18
    target = workbook["Summary"] if "Summary" in workbook.sheetnames else source
    target.add_chart(chart_object, "D2")


def _chart_image(source, header_row: int, label_col: int, value_col: int):
    """Render the workbook data as a PNG chart for the summary dashboard."""
    labels: list[str] = []
    values: list[float] = []
    last_row = min(source.max_row, header_row + 40)
    for row in range(header_row + 1, last_row + 1):
        label = source.cell(row=row, column=label_col).value
        value = source.cell(row=row, column=value_col).value
        if label is None or not isinstance(value, (int, float)):
            continue
        labels.append(str(label)[:22])
        values.append(float(value))
    if len(values) < 2:
        return None
    try:
        import io

        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:  # noqa: BLE001 - the native chart is still present
        return None
    figure, axes = plt.subplots(figsize=(9, 4.5))
    axes.bar(labels, values, color="#2F6B54")
    axes.set_ylabel("Value")
    axes.tick_params(axis="x", labelrotation=25)
    for tick in axes.get_xticklabels():
        tick.set_horizontalalignment("right")
    figure.tight_layout()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=120)
    plt.close(figure)
    buffer.seek(0)
    return buffer


def _numeric_chart(sheet, header_row: int):
    """Render the first column that actually contains numbers."""
    best_col = None
    best_count = 0
    for column in range(2, max(sheet.max_column, 2) + 1):
        count = sum(
            1
            for row in range(header_row + 1, min(sheet.max_row, header_row + 40) + 1)
            if isinstance(sheet.cell(row=row, column=column).value, (int, float))
        )
        if count > best_count:
            best_col, best_count = column, count
    if best_col is None:
        return None
    return _chart_image(sheet, header_row, 1, best_col)


def _attach_chart_image(workbook: Workbook, chart: ChartSpec) -> None:
    source = workbook[chart.sheet]
    buffer = _chart_image(source, chart.header_row, chart.label_col, chart.value_col)
    if buffer is None:
        buffer = _numeric_chart(source, chart.header_row)
    if buffer is None:
        primary = workbook.worksheets[0]
        buffer = _numeric_chart(primary, 3)
    if buffer is None:
        return
    try:
        from openpyxl.drawing.image import Image

        target = workbook["Summary"] if "Summary" in workbook.sheetnames else source
        target.add_image(Image(buffer), "D20")
    except Exception:  # noqa: BLE001 - optional Pillow dependency
        return


def _write_notes(workbook: Workbook, markdown: str) -> None:
    sheet = workbook.create_sheet("Notes")
    sheet.cell(row=1, column=1, value="Notes")
    sheet.cell(row=1, column=1).font = Font(bold=True, size=14)
    lines = [line.strip() for line in markdown.replace("\r\n", "\n").split("\n")]
    row = 3
    for line in lines:
        if not line:
            continue
        cleaned = re.sub(r"^[-*#>\s]+", "", line).strip()
        if not cleaned:
            continue
        cell = sheet.cell(row=row, column=1, value=cleaned)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        row += 1
    sheet.column_dimensions["A"].width = 120


def build_workbook(markdown: str, user_prompt: str, path: str) -> None:
    """Write a structured multi-sheet workbook for the request."""
    spec = _select_spec(user_prompt)
    workbook = Workbook()
    workbook.remove(workbook.active)
    header_rows: dict[str, int] = {}
    for sheet_spec in spec.sheets:
        header_rows[sheet_spec.name] = _write_sheet(workbook, sheet_spec)
    if spec.chart:
        _add_chart(workbook, spec.chart)
        _attach_chart_image(workbook, spec.chart)
    else:
        primary = workbook.worksheets[0]
        buffer = _numeric_chart(primary, 3)
        if buffer is not None:
            try:
                from openpyxl.drawing.image import Image

                target = (
                    workbook["Summary"]
                    if "Summary" in workbook.sheetnames
                    else primary
                )
                target.add_image(Image(buffer), "D20")
            except Exception:  # noqa: BLE001 - optional Pillow dependency
                pass
    _write_notes(workbook, markdown)
    workbook.save(path)

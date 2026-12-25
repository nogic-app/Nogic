"""Render local chart and image assets for generated presentations.

Matplotlib owns data charts; Pillow owns the plant cards, mood boards, and
stat cards that landscape decks rely on. The Pillow helpers live in
``pillow_assets`` and are re-exported here so renderers keep one import.
"""

from __future__ import annotations

import math
import os
import uuid
from pathlib import Path
from typing import Any

from markdown_clean import clean
from pillow_assets import palette_colors
from pillow_boards import generate_mood_board, generate_stat_cards
from plant_cards import generate_plant_card

__all__ = [
    "generate_chart",
    "generate_mood_board",
    "generate_plant_card",
    "generate_stat_cards",
]


def generate_chart(
    spec: dict[str, Any],
    design_token: dict[str, Any],
    output_dir: str,
) -> str:
    """Render a supported chart specification to an absolute PNG path."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    chart_type = spec.get("type")
    if chart_type not in {"bar", "line", "pie", "scatter", "area"}:
        raise ValueError(f"Unsupported chart type: {chart_type!r}")
    data = spec.get("data")
    if not isinstance(data, dict):
        raise TypeError("Chart data must be an object.")
    labels = data.get("labels", [])
    values = data.get("values", [])
    if not isinstance(labels, list) or not isinstance(values, list) or not values:
        raise ValueError("Chart data must include non-empty values and labels.")
    if labels and len(labels) != len(values):
        raise ValueError("Chart labels and values must have the same length.")
    if any(
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
        for value in values
    ):
        raise ValueError("Chart values must be finite numbers.")

    palette = palette_colors(design_token)
    labels = [clean(str(label)) for label in labels] or [
        str(index + 1) for index in range(len(values))
    ]
    plt.rcParams["font.family"] = (
        "Instrument Sans"
        if "Instrument Sans" in {item.name for item in font_manager.fontManager.ttflist}
        else "DejaVu Sans"
    )
    figure, axis = plt.subplots(figsize=(8, 4.5), facecolor=palette["background"])
    axis.set_facecolor(palette["background"])
    positions = list(range(len(values)))
    if chart_type == "bar":
        axis.bar(positions, values, color=palette["primary"])
    elif chart_type == "line":
        axis.plot(positions, values, color=palette["primary"], marker="o")
    elif chart_type == "area":
        axis.plot(positions, values, color=palette["primary"])
        axis.fill_between(positions, values, color=palette["accent"], alpha=0.8)
    elif chart_type == "scatter":
        x_values = data.get("x", positions)
        y_values = data.get("y", values)
        if not isinstance(x_values, list) or not isinstance(y_values, list):
            raise ValueError("Scatter x and y data must be lists.")
        if len(x_values) != len(y_values) or not y_values:
            raise ValueError("Scatter x and y data must have equal non-zero lengths.")
        if any(
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            for value in [*x_values, *y_values]
        ):
            raise ValueError("Scatter coordinates must be finite numbers.")
        axis.scatter(x_values, y_values, color=palette["primary"])
    else:
        if any(value < 0 for value in values) or sum(values) <= 0:
            raise ValueError("Pie chart values must be non-negative with a positive total.")
        axis.pie(
            values,
            labels=labels,
            colors=[palette["primary"], palette["accent"]] * len(values),
            autopct="%1.0f%%",
            textprops={"color": palette["text"]},
        )

    if chart_type != "pie":
        if chart_type == "scatter":
            axis.set_xticks(data.get("x", positions))
        else:
            axis.set_xticks(positions, labels, rotation=0)
        axis.set_xlabel(clean(str(spec.get("x_label", ""))), color=palette["muted"])
        axis.set_ylabel(clean(str(spec.get("y_label", ""))), color=palette["muted"])
        axis.tick_params(colors=palette["muted"])
        axis.spines[["top", "right"]].set_visible(False)
    title = spec.get("title")
    if isinstance(title, str) and title:
        axis.set_title(clean(title), color=palette["text"], pad=14)

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    path = os.path.abspath(os.path.join(output_dir, f"{uuid.uuid4()}.png"))
    figure.savefig(
        path,
        dpi=200,
        bbox_inches="tight",
        facecolor=palette["background"],
    )
    plt.close(figure)
    return path

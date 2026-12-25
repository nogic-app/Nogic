"""Pre-render the tier-2 chart template PNGs used by the PPTX renderer.

Each template is a quiet 800x600 graphic in Nogic's palette with a reserved
"Chart" title strip. The real chart title is overlaid by python-pptx on that
strip, so the baked label stays generic.

Usage: python scripts/generate_chart_templates.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

OUTPUT_DIR = (
    Path(__file__).resolve().parent.parent / "backend" / "assets" / "chart_templates"
)
FIGURE_SIZE = (4, 3)  # 800x600 at 200 dpi
DPI = 200
SIZE = (800, 600)

# DESIGN.md brand values (ADR-106): Forest, Sage, Leaf, and Border strong.
BRAND = {
    "primary": "#3F5E45",
    "accent": "#DDE6D8",
    "leaf": "#4A6B4E",
    "soft": "#B9B49F",
    "background": "#F7F5EF",
    "text": "#1E2327",
    "muted": "#4F5A54",
}
# The neutral variant is a single grey for every chart element.
NEUTRAL = {
    "primary": "#888888",
    "accent": "#D9D5C3",
    "leaf": "#A3A3A3",
    "soft": "#C4C4C4",
    "background": "#F7F5EF",
    "text": "#4F5A54",
    "muted": "#6B6B6B",
}

CHART_TYPES = ("bar", "line", "pie", "scatter")
BAR_LABELS = ["A", "B", "C", "D"]
BAR_VALUES = [42, 58, 47, 66]
LINE_VALUES = [38, 52, 44, 61, 47]
PIE_VALUES = [38, 26, 21, 15]
SCATTER_X = [1, 2, 3, 4, 5, 6, 7, 8]
SCATTER_Y = [12, 18, 15, 24, 21, 29, 26, 33]


def _draw(chart_type: str, colors: dict[str, str]) -> None:
    """Draw one sample graphic on the current axes."""
    axis = plt.gca()
    if chart_type == "bar":
        # Horizontal bars: four values, forest/grey fill.
        axis.barh(BAR_LABELS, BAR_VALUES, color=colors["primary"], height=0.55)
        axis.set_xlim(0, max(BAR_VALUES) * 1.18)
        axis.invert_yaxis()
    elif chart_type == "line":
        positions = list(range(len(LINE_VALUES)))
        axis.plot(
            positions,
            LINE_VALUES,
            color=colors["primary"],
            linewidth=3,
            marker="o",
            markersize=7,
        )
        axis.fill_between(positions, LINE_VALUES, color=colors["accent"])
        axis.set_xticks(positions, [str(index + 1) for index in positions])
        axis.set_ylim(0, max(LINE_VALUES) * 1.25)
    elif chart_type == "scatter":
        axis.scatter(SCATTER_X, SCATTER_Y, s=120, color=colors["primary"])
        axis.set_xticks(SCATTER_X)
        axis.set_ylim(0, max(SCATTER_Y) * 1.2)
    else:
        axis.pie(
            PIE_VALUES,
            labels=BAR_LABELS,
            colors=[
                colors["primary"],
                colors["accent"],
                colors["leaf"],
                colors["soft"],
            ],
            wedgeprops={"linewidth": 2, "edgecolor": colors["background"]},
            textprops={"color": colors["text"], "fontsize": 14},
        )
        return
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color(colors["muted"])
    axis.tick_params(colors=colors["muted"], labelsize=12)
    axis.grid(
        axis="x" if chart_type == "bar" else "y",
        color=colors["accent"],
        linewidth=1,
    )
    axis.set_axisbelow(True)


def _save(
    chart_type: str, variant: str, colors: dict[str, str]
) -> Path:
    plt.rcParams["font.family"] = "DejaVu Sans"
    figure = plt.figure(
        figsize=FIGURE_SIZE, dpi=DPI, facecolor=colors["background"]
    )
    figure.patch.set_facecolor(colors["background"])
    # Reserved title strip: python-pptx replaces this generic label.
    figure.text(
        0.5,
        0.945,
        "Chart",
        ha="center",
        va="center",
        fontsize=20,
        fontfamily="DejaVu Sans",
        color=colors["muted"],
    )
    axis = figure.add_axes((0.11, 0.11, 0.82, 0.70))
    axis.set_facecolor(colors["background"])
    plt.sca(axis)
    _draw(chart_type, colors)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"{chart_type}_{variant}.png"
    figure.savefig(
        path,
        format="png",
        dpi=DPI,
        bbox_inches="tight",
        pad_inches=0.02,
        facecolor=colors["background"],
    )
    plt.close(figure)
    _normalize_size(path, colors["background"])
    return path


def _normalize_size(path: Path, background: str) -> None:
    """Keep the promised 800x600 canvas after the tight bounding box."""
    from PIL import Image

    with Image.open(path) as saved:
        image = saved.convert("RGB")
    if image.size == SIZE:
        image.save(path, format="PNG", dpi=(DPI, DPI))
        return
    canvas = Image.new("RGB", SIZE, background)
    offset = (
        max(0, (SIZE[0] - image.width) // 2),
        max(0, (SIZE[1] - image.height) // 2),
    )
    canvas.paste(image, offset)
    canvas.save(path, format="PNG", dpi=(DPI, DPI))


def main() -> None:
    for variant, colors in (("brand", BRAND), ("neutral", NEUTRAL)):
        for chart_type in CHART_TYPES:
            path = _save(chart_type, variant, colors)
            print(f"wrote {path.relative_to(OUTPUT_DIR.parent.parent.parent)}")


if __name__ == "__main__":
    main()

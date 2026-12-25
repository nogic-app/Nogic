"""Procedural Pillow visuals for decks when no Commons photo is available.

Second tier of the image chain (ADR-145): an abstract botanical silhouette or
a soft background panel drawn entirely from the deck's design token, so an
offline deck still carries a real visual instead of an empty slot.
"""

from __future__ import annotations

import math
import random
from typing import Any

from pillow_assets import _saved, palette_colors, pil_font

SILHOUETTE_SIZE = (1200, 800)
ABSTRACT_SIZE = (1600, 1200)
ABSTRACT_BLUR_RADIUS = 40
ABSTRACT_ALPHA = 77  # 30% of 255


def _text_center(draw: Any, text: str, y: float, width: int, font: Any, color: str) -> None:
    """Draw one horizontally centered line."""
    left, _, right, _ = draw.textbbox((0, 0), text, font=font)
    draw.text(((width - (right - left)) / 2, y), text, font=font, fill=color)


def _leaf(draw: Any, x: float, y: float, length: float, color: str) -> None:
    """Draw a small oval leaf centred on a branch point."""
    half_length = length / 2
    half_width = length * 0.22
    draw.ellipse(
        (x - half_length, y - half_width, x + half_length, y + half_width),
        fill=color,
    )


def generate_plant_silhouette(
    plant_name: str,
    design_token: dict[str, Any],
    output_dir: str,
) -> str:
    """Render a 1200x800 stylized plant silhouette with its Latin name."""
    from PIL import Image, ImageDraw

    design = design_token.get("design", design_token)
    token_colors = design.get("colors", design) if isinstance(design, dict) else {}
    bg_color = str(token_colors.get("background", "#F7F5EF"))
    primary_color = str(token_colors.get("primary", "#3E6650"))
    text_color = str(token_colors.get("text", "#1A1C1A"))
    colors = palette_colors(design_token)
    width, height = SILHOUETTE_SIZE
    image = Image.new("RGB", SILHOUETTE_SIZE, bg_color)
    draw = ImageDraw.Draw(image)
    name = str(plant_name or "").strip() or "Plant"

    ground_y = int(height * 0.80)
    draw.rectangle((0, ground_y, width, height), fill=colors["accent"])
    stem_x = width / 2
    stem_top = height * 0.20
    draw.line((stem_x, ground_y, stem_x, stem_top), fill=primary_color, width=5)

    rng = random.Random(name.casefold())
    branches = rng.randint(3, 6)
    for index in range(branches):
        ratio = (index + 1) / (branches + 1)
        branch_y = stem_top + (ground_y - stem_top) * ratio
        angle = math.radians(rng.uniform(30, 58))
        if index % 2:
            angle = math.pi - angle
        length = rng.uniform(100, 190) * (1.0 - index * 0.05)
        end_x = stem_x + math.cos(angle) * length
        end_y = branch_y - math.sin(angle) * length * 0.55
        draw.line((stem_x, branch_y, end_x, end_y), fill=primary_color, width=4)
        leaves = rng.randint(3, 5)
        for leaf_index in range(leaves):
            step = (leaf_index + 1) / (leaves + 1)
            leaf_x = stem_x + (end_x - stem_x) * step
            leaf_y = branch_y + (end_y - branch_y) * step
            _leaf(
                draw,
                leaf_x,
                leaf_y,
                rng.uniform(26, 42),
                colors["secondary"] if leaf_index % 2 else colors["primary"],
            )

    roots = rng.randint(2, 3)
    for root_index in range(roots):
        spread = (root_index - (roots - 1) / 2) * rng.uniform(28, 46)
        draw.line(
            (stem_x, ground_y, stem_x + spread, height - 62),
            fill=colors["muted"],
            width=3,
        )

    _text_center(draw, name, height - 52, width, pil_font(38, serif=True), text_color)
    return _saved(image, output_dir)


def generate_abstract_background(
    design_token: dict[str, Any],
    output_dir: str,
) -> str:
    """Render a 1600x1200 soft-focus panel from the design token palette."""
    from PIL import Image, ImageColor, ImageDraw, ImageFilter

    colors = palette_colors(design_token)
    width, height = ABSTRACT_SIZE
    design = design_token.get("design", design_token)
    seed = str(design.get("id") or "nogic") if isinstance(design, dict) else "nogic"
    rng = random.Random(seed)
    palette = (colors["secondary"], colors["accent"], colors["primary"])

    overlay = Image.new("RGBA", ABSTRACT_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for index in range(rng.randint(3, 5)):
        radius = rng.randint(260, 470)
        center_x = rng.randint(-80, width + 80)
        center_y = rng.randint(-80, height + 80)
        red, green, blue = ImageColor.getrgb(palette[index % len(palette)])
        draw.ellipse(
            (
                center_x - radius,
                center_y - radius,
                center_x + radius,
                center_y + radius,
            ),
            fill=(red, green, blue, ABSTRACT_ALPHA),
        )
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=ABSTRACT_BLUR_RADIUS))
    base = Image.new("RGB", ABSTRACT_SIZE, colors["background"])
    return _saved(Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB"), output_dir)

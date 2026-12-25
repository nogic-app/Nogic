from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
GREEN = "#3E6650"
WHITE = "#FFFFFF"


def load_font(
    size: int, bold: bool = False
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    font_name = "arialbd.ttf" if bold else "arial.ttf"
    font_path = windir / "Fonts" / font_name
    if font_path.is_file():
        return ImageFont.truetype(str(font_path), size)
    return ImageFont.load_default(size=size)


def logo_mark(size: int, color: str) -> Image.Image:
    source = Image.open(ROOT / "Nogic" / "src" / "assets" / "logo-icon.png").convert(
        "RGBA"
    )
    bounds = source.getchannel("A").getbbox()
    if bounds is None:
        raise ValueError("The Nogic logo image is empty.")
    mark = source.crop(bounds)
    tinted = Image.new("RGBA", mark.size, color)
    tinted.putalpha(mark.getchannel("A"))
    return tinted.resize((size, size), Image.Resampling.LANCZOS)


def draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    x: int,
    y: int,
    max_width: int,
    fill: str,
    spacing: int = 4,
) -> None:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    draw.multiline_text((x, y), "\n".join(lines), font=font, fill=fill, spacing=spacing)


def make_sidebar() -> Image.Image:
    image = Image.new("RGBA", (164, 314), WHITE)
    image.alpha_composite(logo_mark(30, GREEN), (14, 17))
    draw = ImageDraw.Draw(image)
    draw.text((53, 20), "Nogic", font=load_font(21, bold=True), fill=GREEN)
    draw_wrapped_text(
        draw,
        "Cite or refuse. Local-first AI for landscape architecture.",
        load_font(11),
        15,
        76,
        134,
        GREEN,
        spacing=5,
    )
    watermark = logo_mark(112, GREEN)
    alpha = watermark.getchannel("A").point(lambda value: value * 10 // 255)
    watermark.putalpha(alpha)
    image.alpha_composite(watermark, (43, 193))
    return image.convert("RGB")


def make_header() -> Image.Image:
    image = Image.new("RGBA", (150, 57), WHITE)
    image.alpha_composite(logo_mark(34, GREEN), (12, 11))
    draw = ImageDraw.Draw(image)
    draw.text((53, 15), "Nogic", font=load_font(22, bold=True), fill=GREEN)
    return image.convert("RGB")


def make_small_header() -> Image.Image:
    image = Image.new("RGBA", (55, 55), WHITE)
    image.alpha_composite(logo_mark(39, GREEN), (8, 8))
    return image.convert("RGB")


def main() -> None:
    output = ROOT / "Nogic" / "src-tauri" / "windows"
    output.mkdir(exist_ok=True)
    make_sidebar().save(output / "sidebar.bmp", format="BMP")
    make_header().save(output / "header.bmp", format="BMP")
    make_small_header().save(output / "header_small.bmp", format="BMP")
    print(f"Generated installer artwork in {output}")


if __name__ == "__main__":
    main()

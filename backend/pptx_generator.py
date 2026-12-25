"""Render template-driven landscape architecture presentations."""

from __future__ import annotations

import os
import re
import sys
import time
import uuid
import zipfile
from pathlib import Path
from typing import Any

from pptx_judge import _validate_credits
from pptx_slides import render_slide
from pptx_template_plans import order_slides
from pptx_visual_assets import chart_seconds, reset_chart_timing


def generate_pptx(
    template: dict[str, Any],
    content: dict[str, Any],
    design_token: dict[str, Any],
    output_dir: str,
    rag_context: str | None = None,
    user_name: str = "",
    current_date: str = "",
    block_sequence: list[str] | None = None,
    plant_data: list[dict[str, Any]] | None = None,
) -> str:
    """Render structured slides with the selected template and design token."""
    from pptx import Presentation
    from pptx.util import Inches

    blocks = template.get("blocks")
    slides = content.get("slides")
    if not isinstance(blocks, list) or not blocks:
        raise ValueError("The PPTX template must define one or more layout blocks.")
    if not isinstance(slides, list) or not slides:
        raise ValueError("Presentation content must include one or more slides.")
    _validate_credits(slides, rag_context, plant_data or [])
    order_slides(slides, block_sequence)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)
    reset_chart_timing()
    render_started = time.monotonic()
    for item in slides:
        if not isinstance(item, dict):
            raise TypeError("Each presentation slide must be an object.")
        render_slide(
            presentation,
            item,
            template,
            design_token,
            output_dir,
            user_name=user_name,
            current_date=current_date,
        )
    path = os.path.abspath(os.path.join(output_dir, f"{uuid.uuid4()}.pptx"))
    presentation.save(path)
    with zipfile.ZipFile(path, "r") as package:
        leaked: list[str] = []
        for name in package.namelist():
            if not name.endswith(".xml"):
                continue
            xml = package.read(name).decode("utf-8", errors="replace")
            if re.search(r"not\s+(?:provided|available)", xml, flags=re.IGNORECASE):
                leaked.append(name)
        if leaked:
            print("[PPTX] CRITICAL: placeholder leak detected", file=sys.stderr)
            for name in leaked:
                print(f"[PPTX] CRITICAL placeholder XML: {path}!/{name}", file=sys.stderr)
    render_elapsed = time.monotonic() - render_started
    chart_elapsed = chart_seconds()
    print(
        f"[PPTX] Step 3/5: Chart rendering ({chart_elapsed:.1f}s)",
        file=sys.stderr,
    )
    print(
        f"[PPTX] Step 4/5: python-pptx assembly "
        f"({max(render_elapsed - chart_elapsed, 0.0):.1f}s)",
        file=sys.stderr,
    )
    return path

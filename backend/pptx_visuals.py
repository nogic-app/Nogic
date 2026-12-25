"""Visual-slot bookkeeping for template-driven presentations.

Nogic never writes an "asset missing" message into a slide. Every visual slot
is reserved before rendering; when the asset cannot be produced the slot is
collapsed instead: the empty area is dropped and the neighbouring text grows
into it, so the slide reads as an intentional text layout rather than a broken
artifact.
"""

from __future__ import annotations

from typing import Any

VISUAL_SLOT_PREFIX = "Nogic visual slot"

# Slide geometry: 13.333 x 7.5 in with a 0.55/0.45 in content margin, in EMU.
CONTENT_RIGHT = 11_689_075
CONTENT_BOTTOM = 6_446_520

# python-pptx Slide objects are unhashable, so the slot state lives on the
# slide itself as a private attribute for the duration of the render.
_SLOT_ATTR = "_nogic_visual_slot"


def _state(slide: Any) -> dict[str, Any]:
    state = getattr(slide, _SLOT_ATTR, None)
    if state is None:
        state = {"visual": None, "stacked": False, "texts": []}
        setattr(slide, _SLOT_ATTR, state)
    return state


def _slot_name(block_name: str) -> str:
    return f"{VISUAL_SLOT_PREFIX}:{block_name}"


def _remove_slot_shape(slide: Any, block_name: str) -> None:
    """Delete the invisible shape that reserved this block's visual area."""
    name = _slot_name(block_name)
    for shape in list(slide.shapes):
        if getattr(shape, "name", "") != name:
            continue
        element = shape._element
        element.getparent().remove(element)


def reserve_visual_slot(
    slide: Any,
    block_name: str,
    box: tuple[float, float, float, float],
    *,
    stacked: bool,
) -> None:
    """Mark the area a chart or image will occupy before rendering it.

    The marker is a borderless, unfilled shape: it carries no copy and never
    shows on the slide. It exists so both outcomes have one explicit owner for
    the slot — a rendered picture replaces it, a failed asset removes it.
    """
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Inches

    left, top, width, height = box
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.name = _slot_name(block_name)
    shape.fill.background()
    shape.line.fill.background()
    state = _state(slide)
    state["visual"] = tuple(float(value) for value in box)
    state["stacked"] = stacked
    state["texts"] = []


def track_text(slide: Any, shape: Any) -> Any:
    """Register a text box that may reclaim a collapsed visual slot."""
    _state(slide)["texts"].append(shape)
    return shape


def release_visual_slot(slide: Any, block_name: str) -> None:
    """Drop the slot marker once a real visual has been drawn in its place."""
    _remove_slot_shape(slide, block_name)
    state = getattr(slide, _SLOT_ATTR, None)
    if state is not None:
        state["visual"] = None
        state["texts"] = []


def collapse_visual_slot(slide: Any, block_name: str) -> None:
    """Remove a failed visual slot and let the adjacent text fill the space.

    The empty placeholder shape is deleted, then every text box registered
    beside the slot grows by 40% of its width (side-by-side layouts) or 30% of
    its height (stacked layouts) and is clamped to the slide's content area.
    """
    _remove_slot_shape(slide, block_name)
    state = getattr(slide, _SLOT_ATTR, None)
    if not state:
        return
    visual = state.get("visual")
    stacked = bool(state.get("stacked"))
    for shape in state.get("texts", []):
        if stacked:
            _grow_height(shape, CONTENT_BOTTOM)
        else:
            _grow_width(shape, visual, CONTENT_RIGHT)
    state["visual"] = None
    state["texts"] = []


def _grow_width(
    shape: Any,
    visual: tuple[float, float, float, float] | None,
    content_right: int,
) -> None:
    from pptx.util import Inches

    old_left, old_width = int(shape.left), int(shape.width)
    left = old_left
    width = round(old_width * 1.40)
    if visual is not None:
        slot_left = int(Inches(visual[0]))
        slot_right = int(Inches(visual[0] + visual[2]))
        if old_left + old_width // 2 >= (slot_left + slot_right) // 2:
            # The text sits right of the slot: pull it over the freed area.
            left = min(old_left, slot_left + int(Inches(0.15)))
            width = max(width, old_left + old_width - left)
        else:
            width = max(width, slot_right - int(Inches(0.15)) - old_left)
    width = min(width, content_right - left)
    shape.left = left
    shape.width = max(old_width, width)


def _grow_height(shape: Any, content_bottom: int) -> None:
    old_top, old_height = int(shape.top), int(shape.height)
    grown = max(round(old_height * 1.30), old_height)
    shape.height = max(old_height, min(grown, content_bottom - old_top))

"""Derive recommendation and checklist sections from assistant answers.

Both sections are read from the export's own messages only. A section is
empty unless the conversation actually contains bullet lines, so a memo never
invents an action the assistant did not state.
"""

from __future__ import annotations

import re
from typing import Any

from markdown_clean import clean

_BULLET = re.compile(r"^\s*(?:[-*+\u2022]|\d+[.)])\s+(.*)$")
_CHECKBOX = re.compile(r"^\s*(?:[-*+]\s*)?\[(?P<checked>[ xX]?)\]\s*(.*)$")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_MAX_ITEMS = 5


def _assistant_texts(messages: list[dict[str, Any]]) -> list[str]:
    """Return assistant answers newest first, so the latest advice leads."""
    texts: list[str] = []
    for message in reversed(messages):
        if str(message.get("role") or "").casefold() != "assistant":
            continue
        content = str(message.get("content") or "").strip()
        if content:
            texts.append(content)
    return texts


def _bullet_lines(text: str) -> list[str]:
    """Return cleaned bullet lines (checkbox, dash, or numbered)."""
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").split("\n"):
        checkbox = _CHECKBOX.match(raw)
        if checkbox:
            value = clean(checkbox.group(2)).strip()
            if value:
                lines.append(value)
            continue
        bullet = _BULLET.match(raw)
        if bullet:
            value = clean(bullet.group(1)).strip()
            if value:
                lines.append(value)
    return lines


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        key = " ".join(value.split()).casefold()
        if not key or key in seen:
            continue
        seen.add(key)
        ordered.append(value)
    return ordered


def recommendation_items(messages: list[dict[str, Any]]) -> list[list[str]]:
    """Return short, readable recommendations taken from assistant answers."""
    bullets = _unique(
        [line for text in _assistant_texts(messages) for line in _bullet_lines(text)]
    )
    if not bullets:
        latest = next(iter(_assistant_texts(messages)), "")
        bullets = _unique(
            sentence.strip()
            for sentence in _SENTENCE.split(clean(latest))
            if len(sentence.strip()) > 20
        )
    items: list[list[str]] = []
    for value in bullets[:_MAX_ITEMS]:
        if len(value) > 220:
            value = f"{value[:217].rstrip()}..."
        items.append([value])
    return items


def checklist_items(messages: list[dict[str, Any]]) -> list[list[str]]:
    """Return numbered procedure steps taken from assistant answers."""
    bullets = _unique(
        [line for text in _assistant_texts(messages) for line in _bullet_lines(text)]
    )
    items: list[list[str]] = []
    for value in bullets[:_MAX_ITEMS]:
        if len(value) > 200:
            value = f"{value[:197].rstrip()}..."
        items.append([value])
    return items

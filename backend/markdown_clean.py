"""Convert assistant Markdown into export-ready formatting.

The model answers with ``**bold**``, ``*italic*``, links, lists, code spans,
tables, and horizontal rules. PDF export needs ReportLab paragraph markup,
Word export needs runs, and PPTX needs real bold/italic/hyperlink runs. The
block parsing and inline spans live here so every renderer behaves the same
and no Markdown marker ever reaches a document as literal text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from xml.sax.saxutils import escape

_ESCAPE_RE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!>~|])")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_BULLET_RE = re.compile(r"^\s*[-*+\u2022]\s+(.*)$")
_ORDERED_RE = re.compile(r"^\s*(\d+)[.)]\s+(.*)$")
_CHECKBOX_RE = re.compile(r"^\s*(?:[-*+]\s*)?\[(?P<checked>[ xX]?)\]\s*(.*)$")
_HR_RE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
_QUOTE_RE = re.compile(r"^\s*>\s?(.*)$")
_TABLE_ROW_RE = re.compile(r"^\s*\|(.+?)\|\s*$")
_TABLE_RULE_RE = re.compile(
    r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?\s*$"
)
_INLINE_RE = re.compile(
    r"(?P<link>\[(?P<label>[^\]]+)\]\((?P<url>https?://[^)\s]+)\))"
    r"|(?P<code>`(?P<code_text>[^`\n]+)`)"
    r"|(?P<bolditalic>\*\*\*(?P<bi>[^*\n]+)\*\*\*)"
    r"|(?P<bold>\*\*(?P<b>[^*\n]+)\*\*)"
    r"|(?P<bold_underscore>__(?P<bu>[^_\n]+)__)"
    r"|(?P<italic>\*(?P<i>[^*\n]+)\*)"
    r"|(?P<italic_underscore>(?<![\w])_(?P<iu>[^_\n]+)_(?![\w]))"
    r"|(?P<rule>-{3,})"
)


@dataclass(frozen=True)
class Span:
    """One inline run with the formatting a renderer needs."""

    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    href: str | None = None


def _normalize_markdown(text: str) -> str:
    """Normalize line endings and drop backslash escapes (``\\(``, ``\\*``)."""
    normalized = str(text).replace("\r\n", "\n").replace("\r", "\n")
    normalized = _ESCAPE_RE.sub(r"\1", normalized)
    normalized = re.sub(
        r"(?<=\S)[ \t]+(?=[-*+\u2022](?![-*+\u2022])\s+(?:\[[ xX]\]\s*)?\S)",
        "\n",
        normalized,
    )
    return re.sub(r"\[(\d+\.)", r"\1", normalized)


def _markdown_lines(text: str) -> list[tuple[str, bool]]:
    """Strip block syntax; return ``(line, is_heading)`` pairs.

    Horizontal rules disappear, list markers become readable bullets, table
    rows become ``cell · cell`` lines, and heading markers become the heading
    flag so each renderer can style the line itself.
    """
    lines: list[tuple[str, bool]] = []
    in_fence = False
    for raw in _normalize_markdown(text).split("\n"):
        line = raw.rstrip()
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            lines.append((line, False))
            continue
        if not stripped:
            lines.append(("", False))
            continue
        if _TABLE_RULE_RE.match(line):
            continue
        table = _TABLE_ROW_RE.match(line)
        if table:
            cells = [cell.strip() for cell in table.group(1).split("|")]
            cells = [cell for cell in cells if cell]
            if cells:
                lines.append((" \u00b7 ".join(cells), False))
            continue
        if _HR_RE.match(line):
            continue
        heading = _HEADING_RE.match(line)
        if heading:
            lines.append((heading.group(1), True))
            continue
        checkbox = _CHECKBOX_RE.match(line)
        if checkbox:
            marker = "\u2611" if checkbox.group("checked").strip() else "\u2610"
            lines.append((f"{marker} {checkbox.group(2)}", False))
            continue
        bullet = _BULLET_RE.match(line)
        if bullet:
            lines.append((f"\u2022 {bullet.group(1)}", False))
            continue
        ordered = _ORDERED_RE.match(line)
        if ordered:
            lines.append((f"{ordered.group(1)}. {ordered.group(2)}", False))
            continue
        quote = _QUOTE_RE.match(line)
        if quote:
            lines.append((quote.group(1), False))
            continue
        lines.append((line, False))
    return lines


def _plain_spans(text: str) -> list[Span]:
    """Plain text with unmatched markers removed so nothing leaks through."""
    text = text.replace("`", "")
    text = re.sub(r"\*+", "", text)
    return [Span(text)] if text else []


def inline_spans(text: str) -> list[Span]:
    """Split one line of Markdown into styled, escaped-free spans."""
    spans: list[Span] = []
    position = 0
    for match in _INLINE_RE.finditer(text):
        if match.start() > position:
            spans.extend(_plain_spans(text[position : match.start()]))
        if match.group("label") is not None:
            spans.append(Span(match.group("label"), href=match.group("url")))
        elif match.group("code_text") is not None:
            spans.append(Span(match.group("code_text"), code=True))
        elif match.group("bi") is not None:
            spans.append(Span(match.group("bi"), bold=True, italic=True))
        elif match.group("b") is not None:
            spans.append(Span(match.group("b"), bold=True))
        elif match.group("bu") is not None:
            spans.append(Span(match.group("bu"), bold=True))
        elif match.group("i") is not None:
            spans.append(Span(match.group("i"), italic=True))
        elif match.group("iu") is not None:
            spans.append(Span(match.group("iu"), italic=True))
        # A bare ``---`` run is decorative; it never reaches the output.
        position = match.end()
    if position < len(text):
        spans.extend(_plain_spans(text[position:]))
    return [span for span in spans if span.text]


def clean_blocks(text: str) -> str:
    """Apply block-level Markdown but keep inline markup for rich renderers."""
    return "\n".join(line for line, _ in _markdown_lines(text))


def _pdf_inline(text: str) -> str:
    """Convert inline spans into ReportLab paragraph markup."""
    parts: list[str] = []
    for span in inline_spans(text):
        value = escape(span.text)
        if span.href:
            href = escape(span.href, {'"': "&quot;"})
            value = f'<link href="{href}" color="#4A6B4E">{value}</link>'
        if span.code:
            value = f'<font name="Courier">{value}</font>'
        if span.italic:
            value = f"<i>{value}</i>"
        if span.bold:
            value = f"<b>{value}</b>"
        parts.append(value)
    return "".join(parts)


def clean_markdown(text: str) -> str:
    """Turn assistant Markdown into ReportLab paragraph markup.

    ``**bold**`` becomes ``<b>``, ``*italic*`` becomes ``<i>``, code spans use
    a monospace font, links stay clickable, tables flatten to readable lines,
    and horizontal rules are dropped.
    """
    blocks: list[str] = []
    for line, is_heading in _markdown_lines(text):
        safe = _pdf_inline(line)
        if line.startswith("\u2022 "):
            safe = f"&#160;&#160;{safe}"
        if is_heading and safe.strip():
            safe = f"<b>{safe}</b>"
        blocks.append(safe)
    return "<br/>".join(blocks)


def markdown_spans(text: str) -> list[Span]:
    """Split Markdown into styled spans; ``\\n`` marks a line break."""
    spans: list[Span] = []
    for position, (line, is_heading) in enumerate(_markdown_lines(text)):
        if position > 0:
            spans.append(Span("\n"))
        line_spans = inline_spans(line)
        if is_heading:
            line_spans = [
                Span(span.text, True, span.italic, span.code, span.href)
                for span in line_spans
            ]
        spans.extend(line_spans)
    return spans


def markdown_runs(text: str) -> list[tuple[str, bool, bool]]:
    """Split Markdown into ``(text, bold, italic)`` runs for simple callers."""
    return [(span.text, span.bold, span.italic) for span in markdown_spans(text)]


def clean(text: str) -> str:
    """Return plain text for renderers without rich-text runs (PPTX fallback)."""
    lines = clean_blocks(text).split("\n")
    plain = "\n".join(
        "".join(span.text for span in inline_spans(line)) for line in lines
    )
    return re.sub(r"[ \t]{2,}", " ", plain)

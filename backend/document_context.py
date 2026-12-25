"""Document identity (user name and export date) shared by every renderer.

PDF, Word, and PowerPoint covers all carry the same two lines, so the lookup
and the "Not specified" fallback live in one place instead of in each format.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from db import get_settings

UNSPECIFIED = "Not specified"


def formatted_date(now: datetime | None = None) -> str:
    """Return a locale-friendly long date such as ``November 17, 2026``."""
    current = now or datetime.now()
    return current.strftime("%B %d, %Y").replace(" 0", " ")


def document_identity(
    settings: Mapping[str, Any] | None = None,
    current_date: str | None = None,
) -> dict[str, str]:
    """Return ``{user_name, current_date}`` for document covers and headers.

    ``settings`` is accepted so callers that already loaded SQLite settings do
    not read the database twice; omitted values fall back to ``get_settings``
    and the current local date.
    """
    if settings is None:
        settings = get_settings()
    name = str(settings.get("userName") or "").strip()
    date_text = (current_date or "").strip() or formatted_date()
    return {
        "user_name": name or UNSPECIFIED,
        "current_date": date_text,
    }

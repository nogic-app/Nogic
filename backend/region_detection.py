"""Region detection from OS timezone and locale. No network; only the local tz map."""
import json
import locale
import os
import platform
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

_TZ_MAP_PATH = Path(__file__).parent / "data" / "tz_to_region.json"
_WINDOWS_TZ_MAP = {
    "Morocco Standard Time": "Africa/Casablanca",
    "Eastern Standard Time": "America/New_York",
    "Central Standard Time": "America/Chicago",
    "Mountain Standard Time": "America/Denver",
    "Pacific Standard Time": "America/Los_Angeles",
    "GMT Standard Time": "Europe/London",
    "W. Europe Standard Time": "Europe/Berlin",
    "India Standard Time": "Asia/Kolkata",
    "Tokyo Standard Time": "Asia/Tokyo",
}


@lru_cache(maxsize=1)
def _load_tz_map() -> dict[str, dict[str, str]]:
    if not _TZ_MAP_PATH.exists():
        return {}
    try:
        return json.loads(_TZ_MAP_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _get_tz_zone() -> str:
    """Returns IANA timezone name (e.g. 'Asia/Tokyo'), or ''."""
    try:
        from tzlocal import get_localzone

        localzone = get_localzone()
        return str(getattr(localzone, "key", "") or localzone)
    except Exception:
        pass

    if platform.system() == "Windows":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\TimeZoneInformation",
            ) as key:
                tz_name, _ = winreg.QueryValueEx(key, "TimeZoneKeyName")
            return _WINDOWS_TZ_MAP.get(tz_name, "")
        except Exception:
            pass
    return ""


def _get_locale_country() -> str:
    """Returns ISO 3166-1 alpha-2 country code from OS locale, or ''."""
    for env_var in ("LANGUAGE", "LC_ALL", "LC_CTYPE", "LANG"):
        value = os.environ.get(env_var, "")
        if not value:
            continue
        match = re.match(r"^[a-z]{2}[_-]([A-Z]{2})", value)
        if match:
            return match.group(1)
    try:
        lang, _enc = locale.getdefaultlocale()
        if lang and "_" in lang:
            parts = lang.split("_")
            if len(parts) >= 2 and len(parts[1]) >= 2:
                return parts[1][:2].upper()
    except Exception:
        pass
    return ""


def detect_region() -> dict[str, Any]:
    """Detect a candidate region from timezone and locale with no network calls."""
    tz = _get_tz_zone()
    tz_entry = _load_tz_map().get(tz, {}) if tz else {}
    tz_region = tz_entry.get("region", "")
    tz_city = tz_entry.get("suggested_city", "")
    loc_region = _get_locale_country()

    if tz_region and loc_region and tz_region == loc_region:
        return {
            "status": "match",
            "region": tz_region,
            "suggested_city": tz_city,
            "alternate_region": "",
            "alternate_suggested_city": "",
            "source": "timezone+locale",
        }
    if tz_region and loc_region and tz_region != loc_region:
        return {
            "status": "conflict",
            "region": tz_region,
            "suggested_city": tz_city,
            "alternate_region": loc_region,
            "alternate_suggested_city": "",
            "source": "timezone+locale",
        }
    if tz_region:
        return {
            "status": "timezone_only",
            "region": tz_region,
            "suggested_city": tz_city,
            "alternate_region": "",
            "alternate_suggested_city": "",
            "source": "timezone",
        }
    if loc_region:
        return {
            "status": "locale_only",
            "region": loc_region,
            "suggested_city": "",
            "alternate_region": "",
            "alternate_suggested_city": "",
            "source": "locale",
        }
    return {
        "status": "unknown",
        "region": "",
        "suggested_city": "",
        "alternate_region": "",
        "alternate_suggested_city": "",
        "source": "none",
    }

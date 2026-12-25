"""PFAF page parsing and moisture/shade mapping for the plant scraper.

Every mapping is explicit; anything unknown is left blank rather than guessed.
"""

import re

from bs4 import BeautifulSoup

# PFAF moisture words: dry / moist / wet.
# Any combination not listed here is left BLANK rather than guessed.
MOISTURE_MAP = {
    frozenset({"dry"}): "low",
    frozenset({"moist"}): "medium",
    frozenset({"wet"}): "high",
    frozenset({"dry", "moist"}): "low",          # tolerates dry soil -> low need
    frozenset({"moist", "wet"}): "high",
    frozenset({"dry", "moist", "wet"}): "medium",
}

# PFAF shade words: "no shade" (= full sun), "semi-shade", "full shade".
SHADE_MAP = {
    frozenset({"none"}): "full",
    frozenset({"semi"}): "partial",
    frozenset({"full"}): "shade",
    frozenset({"none", "semi"}): "full",
    frozenset({"semi", "full"}): "shade",
    frozenset({"none", "semi", "full"}): "partial",
}

COLOURS = (
    "white|cream|ivory|yellow|golden|orange|red|crimson|scarlet|pink|rose|"
    "magenta|purple|violet|mauve|lilac|lavender|blue|green|greenish|brown|"
    "maroon|silver"
)


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def split_sentences(text):
    # Split on sentence-ending punctuation followed by whitespace + capital/quote/digit.
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])", clean(text))
    return [p.strip() for p in parts if p.strip()]


def text_of_id(soup, id_fragment):
    el = soup.find(id=re.compile(id_fragment, re.IGNORECASE))
    return clean(el.get_text(" ")) if el else ""


def parse_height_m(page_text):
    """Reads 'growing to 10 m (32ft 9in)' style text. Returns metres as str or ''."""
    m = re.search(r"growing to\s+([\d]+(?:\.\d+)?)\s*(cm|m|ft)\b", page_text, re.IGNORECASE)
    if not m:
        return ""
    value, unit = float(m.group(1)), m.group(2).lower()
    if unit == "cm":
        value /= 100.0
    elif unit == "ft":
        value *= 0.3048
    return f"{value:.2f}".rstrip("0").rstrip(".")


def parse_moisture(sentences):
    """Returns (water_need, quote_sentence)."""
    for s in sentences:
        m = re.search(r"prefers?\s+(.*?)\s+soil", s, re.IGNORECASE)
        if not m:
            continue
        words = set(re.findall(r"\b(dry|moist|wet)\b", m.group(1).lower()))
        if words:
            return MOISTURE_MAP.get(frozenset(words), ""), s
    return "", ""


def parse_shade(sentences):
    """Returns (sun_exposure, quote_sentence)."""
    for s in sentences:
        low = s.lower()
        if "shade" not in low:
            continue
        found = set()
        if re.search(r"cannot grow in (the )?shade", low):
            found = {"none"}
        else:
            if re.search(r"\bno shade\b", low):
                found.add("none")
            if re.search(r"semi-?\s?shade", low):
                found.add("semi")
            if re.search(r"\bfull shade\b", low):
                found.add("full")
        if found:
            return SHADE_MAP.get(frozenset(found), ""), s
    return "", ""


def parse_flower_colour(sentences):
    """Only returns a colour if a colour word sits right next to 'flower(s)'."""
    pat_a = re.compile(rf"\b({COLOURS})\b(?:\s+\w+){{0,2}}\s+flowers?\b", re.IGNORECASE)
    pat_b = re.compile(
        rf"\bflowers?\b(?:\s+\w+){{0,3}}\s+\b({COLOURS})\b", re.IGNORECASE
    )
    for s in sentences:
        m = pat_a.search(s) or pat_b.search(s)
        if m:
            return m.group(1).lower()
    return ""


def parse_range(soup, page_text):
    val = text_of_id(soup, r"lblRange")
    if not val:
        m = re.search(
            r"\bRange\s*:?\s*(.+?)\s+(?:Habitats?|Edibility|Edible Uses|Medicinal|"
            r"Other Uses|Cultivation|Known Hazards)\b",
            page_text,
        )
        val = clean(m.group(1)) if m else ""
    return val.rstrip(". ").strip()


def parse_plant(html, requested_name, url):
    soup = BeautifulSoup(html, "html.parser")
    page_text = clean(soup.get_text(" "))
    sentences = split_sentences(page_text)

    latin = text_of_id(soup, r"lbldisplatinname") or requested_name
    common = text_of_id(soup, r"lbldisplaycommonname")

    water, water_q = parse_moisture(sentences)
    sun, sun_q = parse_shade(sentences)

    quotes = []
    for q in (sun_q, water_q):
        if q and q not in quotes:
            quotes.append(q)

    return {
        "latin_name": latin,
        "common_name_en": common,
        "water_need": water,
        "sun_exposure": sun,
        "height_m": parse_height_m(page_text),
        "flower_color": parse_flower_colour(sentences),
        "native_region": parse_range(soup, page_text),
        "source_url": url,
        "source_quote": " ".join(quotes),
    }

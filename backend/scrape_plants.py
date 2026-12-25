#!/usr/bin/env python3
"""
scrape_plants.py - build a provenance-tracked plant CSV from Plants For A Future (PFAF).

Usage:
    pip install requests beautifulsoup4

    # 1) names in a text file, one Latin name per line (blank lines and # comments ignored)
    python scrape_plants.py plant_names.txt

    # 2) names on the command line, comma-separated
    python scrape_plants.py --names "Olea europaea, Lavandula angustifolia"

    # 3) edit the NAMES list below and run with no arguments
    python scrape_plants.py

Options:
    --out plants_global.csv   output file (default: plants_global.csv)
    --delay 1.5               seconds to wait between requests (default: 1.5)

Rules this script follows:
  * Nothing is guessed. A field that cannot be parsed from the page is left blank.
  * source_url is the exact PFAF URL requested.
  * source_quote is copied verbatim from the page (the sentence(s) about light/moisture).
  * All mappings (moisture -> water_need, shade -> sun_exposure) are in
    plant_scraper_parsing.py, so you can change them if you disagree with a
    judgement call.

PFAF text is licensed CC BY 4.0, so keep the attribution (source_url) in your data.
"""

import argparse
import csv
import sys
import time
from urllib.parse import quote_plus

import requests

from plant_scraper_parsing import parse_plant

# --------------------------------------------------------------------------
# Put your 100 Latin names here if you prefer not to use a file.
# --------------------------------------------------------------------------
NAMES = [
    # "Olea europaea",
    # "Lavandula angustifolia",
]

BASE_URL = "https://pfaf.org/user/Plant.aspx?LatinName={}"
USER_AGENT = (
    "Mozilla/5.0 (compatible; plant-data-research/1.0; "
    "personal non-commercial use; polite 1.5s delay)"
)
CSV_HEADERS = [
    "latin_name",
    "common_name_en",
    "water_need",
    "sun_exposure",
    "height_m",
    "flower_color",
    "native_region",
    "source_url",
    "source_quote",
]


# --------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------
def fetch(session, url, retries=3):
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(url, timeout=30)
            if resp.status_code == 200:
                return resp.text
            print(f"  HTTP {resp.status_code} for {url}", file=sys.stderr)
            if resp.status_code in (404, 410):
                return None
        except requests.RequestException as exc:
            print(f"  request error ({exc}) for {url}", file=sys.stderr)
        time.sleep(3 * attempt)  # back off before retrying
    return None


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def load_names(args):
    names = []
    if args.names:
        names += [n.strip() for n in args.names.split(",")]
    if args.names_file:
        with open(args.names_file, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    names.append(line)
    if not names:
        names = [n for n in NAMES if n.strip()]
    # de-duplicate, keep order
    seen, unique = set(), []
    for n in names:
        if n.lower() not in seen:
            seen.add(n.lower())
            unique.append(n)
    return unique


def main():
    ap = argparse.ArgumentParser(description="Scrape PFAF into a plant CSV.")
    ap.add_argument("names_file", nargs="?", help="text file, one Latin name per line")
    ap.add_argument("--names", help="comma-separated Latin names")
    ap.add_argument("--out", default="plants_global.csv")
    ap.add_argument("--delay", type=float, default=1.5)
    args = ap.parse_args()

    names = load_names(args)
    if not names:
        ap.error("no plant names given (file, --names, or the NAMES list in the script)")

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    failed = []
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_HEADERS)
        writer.writeheader()

        for i, name in enumerate(names, 1):
            url = BASE_URL.format(quote_plus(name))
            print(f"[{i}/{len(names)}] {name}")
            html = fetch(session, url)

            if html is None:
                failed.append(name)
                writer.writerow({"latin_name": name, "source_url": url,
                                 **{h: "" for h in CSV_HEADERS[1:-2]},
                                 "source_quote": ""})
            else:
                row = parse_plant(html, name, url)
                if not any(row[k] for k in ("common_name_en", "water_need",
                                            "sun_exposure", "height_m",
                                            "native_region")):
                    print("  nothing parsed - name may not exist on PFAF "
                          "(check spelling / synonym)", file=sys.stderr)
                    failed.append(name)
                writer.writerow(row)
            fh.flush()  # keep partial results if you stop the script

            if i < len(names):
                time.sleep(args.delay)

    print(f"\nDone. Wrote {args.out}")
    if failed:
        print("Check these names (fetch failed or nothing parsed):")
        for n in failed:
            print(f"  - {n}")


if __name__ == "__main__":
    main()

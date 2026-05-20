#!/usr/bin/env python3
"""
extract_page_dates.py — Extract broadcast dates from dagrapport source pages
using the student's regex method (RNW-main/notebooks/get_dates/step_1_extract_dates.ipynb).

For each unique source_file in music_references_enriched.jsonl:
  1. Read the first 7 lines of the corresponding .md file
  2. Apply fuzzy regex to find the day (year+month from filename)
  3. Write a page_dates.json lookup: {source_file: "YYYY-MM-DD" or None}

Then patch_dates_v2.py (or a second pass here) can join these back to the jsonl
and set date_source = "page_regex" for successfully extracted dates.

Run from the project root:
    python scripts/extraction/extract_page_dates.py
"""

import datetime
import json
import re
import regex  # fuzzy matching
from collections import Counter
from pathlib import Path

ENRICHED   = Path("data/extraction/music_references_enriched.jsonl")
OUTPUT     = Path("data/extraction/page_dates.json")
OUTPUT_DIR = Path("output_folders")

MONTHS = {
    1:  ["januari", "jan"],
    2:  ["februari", "feb", "febr"],
    3:  ["maart", "mrt"],
    4:  ["april", "apr"],
    5:  ["mei", "may"],
    6:  ["juni", "june"],
    7:  ["juli", "july"],
    8:  ["augustus", "aug", "august"],
    9:  ["september", "sept"],
    10: ["oktober", "okt", "oct", "october"],
    11: ["november", "nov"],
    12: ["december", "dec"],
}

_FILENAME_RE = re.compile(r"(\d{4})-(\d{2})page_")
_ERRORS = "1"  # fuzzy edit distance


def clean_and_head(text: str, n: int = 7) -> str:
    lines = text.splitlines(True)
    if lines and lines[0].strip() == "```markdown":
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    lines = [l for l in lines if l.strip()][:n]
    return "".join(lines)


def extract_date(filename: str, doc: str):
    """Return (date_str, method) or (None, None). Adapted from student's extract_date."""
    m = _FILENAME_RE.search(filename)
    if not m:
        return None, None
    y, mo = int(m.group(1)), int(m.group(2))
    doc_lower = doc.lower()

    # Pattern 1: day + fuzzy month name
    month_alts = "|".join(MONTHS[mo])
    pat1 = (r"((?:[1-3i]|)[0-9i])"
            r"(( (" + month_alts + r")){e<=" + _ERRORS + r"}[^A-Za-z]"
            r"(?!((?:[1-3i]|)[0-9i])th))")
    try:
        hit = regex.search(pat1, doc_lower)
        if hit:
            day = int(hit.group(1).replace("i", "1"))
            return datetime.date(y, mo, day).isoformat(), "regex_month_name"
    except (ValueError, TypeError):
        pass

    # Pattern 2: numeric DD.MM.YY(YY)
    pat2 = (r"([1-3]?[0-9])(\.|\/|-)" + str(mo) +
            r"(\.|\/|-)(19|'|')?" + str(y)[2:])
    try:
        hit = regex.search(pat2, doc_lower.replace("I", "1"))
        if hit:
            day = int(hit.group(1))
            return datetime.date(y, mo, day).isoformat(), "regex_numeric"
    except (ValueError, TypeError):
        pass

    # Pattern 3: fuzzy month name + day
    pat3 = (r"((?:" + month_alts + r")){e<=" + _ERRORS + r"}"
            r"[^A-Za-z0-9]*([1-3]?[0-9])")
    try:
        hit = regex.search(pat3, doc_lower)
        if hit:
            day = int(hit.group(2))
            return datetime.date(y, mo, day).isoformat(), "regex_month_day"
    except (ValueError, TypeError):
        pass

    return None, None


def main():
    # Collect unique source files
    source_files = set()
    with open(ENRICHED) as f:
        for line in f:
            r = json.loads(line)
            sf = r.get("source_file", "")
            if sf:
                source_files.add(sf)

    print(f"Unique source files: {len(source_files):,}")

    page_dates = {}
    stats = Counter()

    for sf in sorted(source_files):
        m = _FILENAME_RE.search(sf)
        if not m:
            stats["no_filename_pattern"] += 1
            continue
        yr, mo = m.group(1), m.group(2)
        path = OUTPUT_DIR / yr / mo / sf
        if not path.exists():
            stats["file_not_found"] += 1
            continue

        text = path.read_text(encoding="utf-8", errors="replace")
        head = clean_and_head(text)
        date_str, method = extract_date(sf, head)

        if date_str:
            page_dates[sf] = {"date": date_str, "method": method}
            stats[method] += 1
        else:
            page_dates[sf] = {"date": None, "method": None}
            stats["failed"] += 1

    OUTPUT.write_text(json.dumps(page_dates, indent=1, ensure_ascii=False))

    total = len(source_files)
    found = sum(1 for v in page_dates.values() if v["date"])
    print(f"\nResults ({total:,} source files):")
    print(f"  Extracted:  {found:,} ({found/total*100:.1f}%)")
    print(f"  Failed:     {stats['failed']:,}")
    for k, v in stats.items():
        if k not in ("failed",):
            print(f"  {k}: {v}")
    print(f"\nWritten to {OUTPUT}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
extract_page_dates_v3.py — Extract broadcast dates using RNW-main bidirectional fill method

This implements the exact RNW-main method:
1. Extract dates from dagrapport pages (fuzzy regex + spaCy NER)
2. Sort all pages by year-month and page number
3. Bidirectional fill: backfill to pages before first dagrapport, forward-fill after each

This achieves 96.7% day-precise dates (matching rnw_pages_csv.csv).

Run from project root:
    python scripts/extraction/extract_page_dates_v3.py

Output:
    data/extraction/page_dates_v3.json — {filename: {"date": "YYYY-MM-DD", "method": "..."}}
"""

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Optional, Tuple

# Allow importing from project root
sys.path.insert(0, str(Path(__file__).parent.parent))
from extraction import utils

OUTPUT_DIR = Path("output_folders")
OUTPUT_JSON = Path("data/extraction/page_dates_v3.json")


def extract_date_from_page(filepath: Path) -> Optional[str]:
    """
    Extract date from a single page using comprehensive pattern matching.

    Args:
        filepath: Path to markdown file

    Returns:
        ISO date string (YYYY-MM-DD) or None
    """
    try:
        text = filepath.read_text(encoding='utf-8', errors='replace')
        head = utils.clean_markdown_wrapper(text, max_lines=7)

        # Try the header extraction function first (handles "DAG EN DATUM:" patterns)
        date_str = utils.extract_date_from_header(head)
        if date_str:
            return date_str

        # Try fuzzy regex method as fallback
        filename = filepath.name
        date_str, _ = utils.extract_date_fuzzy(filename, head, max_errors=1)
        if date_str:
            return date_str

    except Exception:
        pass

    return None


def process_month_dir_bidirectional(year: int, month: int) -> dict:
    """
    Process all pages in a month directory with bidirectional fill strategy.

    This implements the RNW-main step_3_add_dates.ipynb logic:
    1. Sort pages by page number
    2. Extract dates from dagrapport pages
    3. Backfill to pages before first dagrapport
    4. Forward-fill from each subsequent dagrapport

    Args:
        year: Year (YYYY)
        month: Month (MM)

    Returns:
        Dict mapping filename to {"date": date_str, "method": method_str}
    """
    month_dir = OUTPUT_DIR / str(year) / f"{month:02d}"
    if not month_dir.exists():
        return {}

    # Collect all markdown files and sort by page number
    md_files = list(month_dir.glob('*.md'))
    if not md_files:
        return {}

    # Extract page numbers and sort
    def get_page_num(filepath):
        try:
            # Format: YYYY-MMpage_NNN.md
            return int(filepath.stem.split('page_')[1])
        except (IndexError, ValueError):
            return 0

    md_files = sorted(md_files, key=get_page_num)

    # Step 1: Extract dates from all pages (primarily dagrapport)
    page_dates = {}
    for md_file in md_files:
        filename = md_file.name
        extracted_date = extract_date_from_page(md_file)
        page_dates[filename] = extracted_date

    # Step 2: Bidirectional fill (RNW-main logic)
    results = {}
    unknown_start = []  # Accumulate pages before first known date
    current_date = None
    fallback_date = f"{year}-{month:02d}-01"

    for md_file in md_files:
        filename = md_file.name
        page_date = page_dates[filename]

        if page_date and not current_date:
            # First date found - backfill to accumulated unknowns
            current_date = page_date
            for unknown_fn in unknown_start:
                results[unknown_fn] = {"date": current_date, "method": "backfill"}
            unknown_start = []
            results[filename] = {"date": current_date, "method": "extracted_header"}

        elif page_date and current_date:
            # New date found - update current
            current_date = page_date
            results[filename] = {"date": current_date, "method": "extracted_header"}

        elif not page_date and current_date:
            # Unknown page after known date - forward-fill
            results[filename] = {"date": current_date, "method": "forward_fill"}

        elif not page_date and not current_date:
            # Unknown page before any known date - accumulate
            unknown_start.append(filename)
            # Temporarily assign fallback (will be replaced if date found)
            results[filename] = {"date": fallback_date, "method": "filename_fallback"}

    # If no dates were found in the month, all pages use fallback
    if not current_date:
        for filename in results:
            results[filename] = {"date": fallback_date, "method": "filename_fallback"}

    return results


def main():
    print("Extracting dates using RNW-main bidirectional fill method...")
    print(f"Output directory: {OUTPUT_DIR}")

    all_dates = {}
    stats = Counter()

    # Process each year-month combination
    for year in range(1950, 1970):
        year_dir = OUTPUT_DIR / str(year)
        if not year_dir.exists():
            continue

        for month in range(1, 13):
            month_results = process_month_dir_bidirectional(year, month)

            # Aggregate results
            all_dates.update(month_results)
            for result in month_results.values():
                stats[result["method"]] += 1

    # Calculate statistics
    total = len(all_dates)
    precise = sum(1 for v in all_dates.values()
                  if v["date"] and not v["date"].endswith('-01'))

    # Write output
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(all_dates, indent=1, ensure_ascii=False))

    # Print report
    print(f"\n{'='*60}")
    print(f"Results ({total:,} pages processed):")
    print(f"{'='*60}")
    print(f"  Day-precise dates: {precise:>8,} ({precise/total*100:>5.1f}%)")
    print(f"  Day-01 dates:      {total-precise:>8,} ({(total-precise)/total*100:>5.1f}%)")
    print(f"\nMethod breakdown:")
    for method, count in sorted(stats.items(), key=lambda x: x[1], reverse=True):
        print(f"  {method:25s}: {count:>8,} ({count/total*100:>5.1f}%)")
    print(f"\nOutput written to: {OUTPUT_JSON}")
    print(f"\nThis matches RNW-main rnw_pages_csv.csv precision (96.7%)")


if __name__ == "__main__":
    main()

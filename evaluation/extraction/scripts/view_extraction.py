#!/usr/bin/env python3
"""
Helper utility to view a page alongside its extracted music references.
Useful during annotation to quickly see what was extracted vs what's on the page.

Usage:
    python evaluation/view_extraction.py --page 1950-01page_729.md
    python evaluation/view_extraction.py --page-num 5  # View 5th page in sample
"""

import argparse
import json
from pathlib import Path

import pandas as pd


def find_page_file(page_name: str, output_folders: Path) -> Path:
    """Find the full path to a page file."""
    # Try to find in year/month structure
    for year_dir in output_folders.glob('*'):
        if not year_dir.is_dir():
            continue
        for month_dir in year_dir.glob('*'):
            if not month_dir.is_dir():
                continue
            page_path = month_dir / page_name
            if page_path.exists():
                return page_path
    raise FileNotFoundError(f"Page not found: {page_name}")


def load_extractions(page_name: str, enriched_path: Path) -> list[dict]:
    """Load all music extractions from a specific page."""
    extractions = []
    with open(enriched_path, encoding='utf-8') as f:
        for line in f:
            if line.strip():
                record = json.loads(line)
                if record.get('source_file') == page_name:
                    extractions.append(record)
    return extractions


def print_page_content(page_path: Path):
    """Print the page content with line numbers."""
    print("=" * 80)
    print(f"PAGE CONTENT: {page_path.name}")
    print("=" * 80)
    with open(page_path, encoding='utf-8') as f:
        for i, line in enumerate(f, 1):
            print(f"{i:4d} | {line}", end='')
    print("\n" + "=" * 80)


def print_extractions(extractions: list[dict]):
    """Print extracted music references in a readable format."""
    print(f"\nEXTRACTED MUSIC REFERENCES: {len(extractions)} songs")
    print("=" * 80)

    for i, rec in enumerate(extractions, 1):
        print(f"\n[{i}] {rec.get('title', 'UNKNOWN TITLE')}")

        # Artists
        artists = rec.get('artists')
        if isinstance(artists, list):
            artists_str = ', '.join(str(a) for a in artists if a)
        else:
            artists_str = str(artists) if artists else 'Unknown'
        print(f"    Artist(s): {artists_str}")

        # Label & catalog
        label = rec.get('label', 'Unknown')
        catno = rec.get('catalog_number', 'Unknown')
        print(f"    Label: {label}  |  Catalog: {catno}")

        # Composers (if present)
        composers = rec.get('composers')
        if composers and isinstance(composers, list):
            comp_str = ', '.join(str(c) for c in composers if c)
            if comp_str:
                print(f"    Composer(s): {comp_str}")

        # Broadcast info
        time = rec.get('broadcast_time', 'Unknown')
        date = rec.get('date', 'Unknown')
        print(f"    Time: {time}  |  Date: {date}")

        # Discogs match info
        if rec.get('match_method') != 'none':
            match_score = rec.get('match_score', 0)
            match_method = rec.get('match_method', 'unknown')
            discogs_url = rec.get('discogs_url', '')
            print(f"    ✓ Matched via {match_method} (score: {match_score:.2f})")
            if discogs_url:
                print(f"      {discogs_url}")

            # Show Discogs metadata
            if rec.get('match_title'):
                print(f"      Discogs title: {rec['match_title']}")
            if rec.get('match_artist'):
                print(f"      Discogs artist: {rec['match_artist']}")
        else:
            print(f"    ✗ Not matched to Discogs")

        # Document type
        doc_type = rec.get('doc_type', 'unknown')
        print(f"    Doc type: {doc_type}")

    print("\n" + "=" * 80)


def view_sample_page(sample_csv: Path, page_num: int, output_folders: Path, enriched_path: Path):
    """View a specific page from the sample CSV."""
    df = pd.read_csv(sample_csv, comment='#')

    if page_num < 1 or page_num > len(df):
        print(f"ERROR: Page number must be between 1 and {len(df)}")
        return

    row = df.iloc[page_num - 1]
    page_name = row['page_name']

    print(f"\nSample page #{page_num} / {len(df)}")
    print(f"Page name: {page_name}")
    print(f"Year: {row.get('year', 'Unknown')}")
    print(f"Date: {row.get('date', 'Unknown')}")
    print(f"Doc type: {row.get('doc_type', 'Unknown')}")
    print(f"Extracted: {row.get('n_extracted', 0)} songs")
    print(f"Matched: {row.get('n_matched', 0)} songs")

    try:
        page_path = find_page_file(page_name, output_folders)
    except FileNotFoundError:
        # Try the path from CSV
        if 'page_path' in row and row['page_path'] and not row['page_path'].startswith('NOT_FOUND'):
            page_path = Path(row['page_path'])
        else:
            print(f"\nERROR: Could not find page file: {page_name}")
            return

    print_page_content(page_path)

    extractions = load_extractions(page_name, enriched_path)
    print_extractions(extractions)


def main():
    parser = argparse.ArgumentParser(
        description="View page content alongside extracted music references"
    )
    parser.add_argument(
        '--page',
        type=str,
        help='Page filename (e.g., 1950-01page_729.md)'
    )
    parser.add_argument(
        '--page-num',
        type=int,
        help='Page number from sample CSV (1-indexed)'
    )
    parser.add_argument(
        '--sample',
        type=Path,
        default=Path('evaluation/extraction_sample.csv'),
        help='Sample CSV file (for --page-num)'
    )
    parser.add_argument(
        '--enriched',
        type=Path,
        default=Path('assets/extraction/music_references_enriched.jsonl'),
        help='Path to enriched JSONL'
    )
    parser.add_argument(
        '--output-folders',
        type=Path,
        default=Path('output_folders'),
        help='Path to output_folders directory'
    )
    args = parser.parse_args()

    if args.page_num:
        # View from sample
        if not args.sample.exists():
            print(f"ERROR: Sample file not found: {args.sample}")
            print("Run: python evaluation/sample_extraction.py first")
            return
        view_sample_page(args.sample, args.page_num, args.output_folders, args.enriched)

    elif args.page:
        # View specific page by name
        try:
            page_path = find_page_file(args.page, args.output_folders)
        except FileNotFoundError:
            print(f"ERROR: Page not found: {args.page}")
            return

        print_page_content(page_path)
        extractions = load_extractions(args.page, args.enriched)
        print_extractions(extractions)

    else:
        print("ERROR: Must specify either --page or --page-num")
        parser.print_help()


if __name__ == '__main__':
    main()

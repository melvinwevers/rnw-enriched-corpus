#!/usr/bin/env python3
"""
patch_music_dates_from_csv.py — Update music_references_enriched.jsonl with dates from rnw_pages_csv.csv

The rnw_pages_csv.csv file has superior date extraction (96.7% day-precise) compared to
the current extract_page_dates.py method (82-93%). This script updates the music references
to use the better dates from the CSV file.

Run from project root:
    python scripts/extraction/patch_music_dates_from_csv.py

Input:
    data/extraction/music_references_enriched.jsonl — current music records
    rnw_pages_csv.csv — enriched page data with better dates

Output:
    data/extraction/music_references_enriched_v2.jsonl — updated music records
    (Original file is backed up)
"""

import csv
import json
import shutil
from pathlib import Path
from collections import Counter
from datetime import datetime

INPUT_JSONL = Path("data/extraction/music_references_enriched.jsonl")
CSV_FILE = Path("rnw_pages_csv.csv")
OUTPUT_JSONL = Path("data/extraction/music_references_enriched_v2.jsonl")
BACKUP_JSONL = Path("data/extraction/music_references_enriched.jsonl.backup")


def main():
    print("Patching music_references_enriched.jsonl with dates from rnw_pages_csv.csv...")
    print(f"CSV source: {CSV_FILE}")
    print(f"Input JSONL: {INPUT_JSONL}")

    # Load dates from CSV
    print("\nLoading dates from CSV...")
    csv_dates = {}
    with open(CSV_FILE, encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            csv_dates[row['filename']] = row['date']
    print(f"  Loaded {len(csv_dates):,} page dates from CSV")

    # Process music references
    print("\nPatching music references...")
    stats = Counter()
    updated_records = []

    with open(INPUT_JSONL, encoding='utf-8') as f:
        for line in f:
            record = json.loads(line)
            source_file = record.get('source_file', '')
            old_date = record.get('date', '')
            old_source = record.get('date_source', '')

            # Get date from CSV
            csv_date = csv_dates.get(source_file)

            if csv_date:
                # Update date
                old_precise = old_date and not old_date.endswith('-01')
                csv_precise = not csv_date.endswith('-01')

                if old_date != csv_date:
                    # Track type of update
                    if not old_precise and csv_precise:
                        stats['imprecise_to_precise'] += 1
                    elif old_precise and not csv_precise:
                        stats['precise_to_imprecise'] += 1
                    elif old_precise and csv_precise:
                        stats['precise_date_changed'] += 1
                    else:
                        stats['imprecise_date_changed'] += 1

                    record['date'] = csv_date
                    record['date_source'] = 'rnw_pages_csv'
                    stats['updated'] += 1
                else:
                    stats['unchanged'] += 1
            else:
                stats['no_csv_match'] += 1

            updated_records.append(record)

    # Backup original file
    if INPUT_JSONL.exists() and not BACKUP_JSONL.exists():
        print(f"\nBacking up original to: {BACKUP_JSONL}")
        shutil.copy2(INPUT_JSONL, BACKUP_JSONL)

    # Write updated records
    print(f"Writing updated records to: {OUTPUT_JSONL}")
    with open(OUTPUT_JSONL, 'w', encoding='utf-8') as f:
        for record in updated_records:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')

    # Calculate final statistics
    total = len(updated_records)
    final_precise = sum(1 for r in updated_records
                       if r.get('date') and not r['date'].endswith('-01'))

    # Print report
    print(f"\n{'='*70}")
    print(f"Patching complete!")
    print(f"{'='*70}")
    print(f"Total records:           {total:>8,}")
    print(f"Updated:                 {stats['updated']:>8,}")
    print(f"Unchanged:               {stats['unchanged']:>8,}")
    print(f"No CSV match:            {stats['no_csv_match']:>8,}")
    print(f"\nUpdate breakdown:")
    print(f"  Imprecise → Precise:   {stats['imprecise_to_precise']:>8,}")
    print(f"  Precise → Imprecise:   {stats['precise_to_imprecise']:>8,}")
    print(f"  Precise date changed:  {stats['precise_date_changed']:>8,}")
    print(f"  Imprecise date changed:{stats['imprecise_date_changed']:>8,}")
    print(f"\nFinal date precision:")
    print(f"  Day-precise dates:     {final_precise:>8,} ({final_precise/total*100:>5.1f}%)")
    print(f"  Day-01 dates:          {total-final_precise:>8,} ({(total-final_precise)/total*100:>5.1f}%)")
    print(f"\nOutput: {OUTPUT_JSONL}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Stratified sampling for selecting 400 undefined pages from OCR-extracted PDF pages.

Strategy:
- Read output_categorize.csv (produced by categorize.py) and filter to 'undefined' pages
- Cross-reference with files actually present in output_folders
- Proportional allocation by period (year-month)
- Within each period, sample evenly from early/middle/late sections
- Copy sampled markdown files and extract corresponding page images from PDFs
"""

import os
import re
import csv
import random
import json
import shutil
from pdf2image import convert_from_path


def get_undefined_pages(output_folder, csv_path):
    """Get pages classified as 'undefined', cross-referenced with existing files."""
    # Load undefined filenames from the categorization CSV
    undefined_filenames = set()
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['category'] == 'undefined':
                undefined_filenames.add(row['filename'])

    print(f"Undefined pages in CSV: {len(undefined_filenames)}")

    # Parse metadata from filenames and check files exist on disk
    pages = []
    for filename in undefined_filenames:
        filepath = os.path.join(output_folder, filename)
        if not os.path.exists(filepath):
            continue
        match = re.match(r'(\d{4})-(\d{2})page_(\d+)\.md', filename)
        if match:
            pages.append({
                'filename': filename,
                'year': int(match.group(1)),
                'month': int(match.group(2)),
                'page_num': int(match.group(3))
            })

    print(f"Undefined pages present on disk: {len(pages)}")
    return pages


def stratified_sample(pages, n_samples, seed=42):
    """
    Sample n pages with stratification:
    1. Group by year-month
    2. Allocate proportionally
    3. Within each group, sample from early/middle/late thirds
    """
    random.seed(seed)

    # Group by period
    by_period = {}
    for page in pages:
        key = (page['year'], page['month'])
        if key not in by_period:
            by_period[key] = []
        by_period[key].append(page)

    # Sort pages within each period by page number
    for period in by_period:
        by_period[period].sort(key=lambda p: p['page_num'])

    # Proportional allocation
    total_pages = len(pages)
    allocation = {}
    for period, period_pages in by_period.items():
        allocation[period] = max(1, int(n_samples * len(period_pages) / total_pages))

    # Fix rounding to match exactly n_samples
    diff = n_samples - sum(allocation.values())
    sorted_periods = sorted(
        by_period.keys(),
        key=lambda p: len(by_period[p]),
        reverse=True
    )
    for i in range(abs(diff)):
        period = sorted_periods[i % len(sorted_periods)]
        allocation[period] += (1 if diff > 0 else -1)

    # Sample from each period
    sampled = []
    for period, n in allocation.items():
        period_pages = by_period[period]

        if n >= len(period_pages):
            sampled.extend(period_pages)
            continue

        # Divide into thirds and sample proportionally
        third = len(period_pages) // 3
        early = period_pages[:third]
        middle = period_pages[third:2*third]
        late = period_pages[2*third:]

        n_early = n // 3
        n_middle = n // 3
        n_late = n - n_early - n_middle

        if early:
            sampled.extend(random.sample(early, min(n_early, len(early))))
        if middle:
            sampled.extend(random.sample(middle, min(n_middle, len(middle))))
        if late:
            sampled.extend(random.sample(late, min(n_late, len(late))))

        n_sampled = sum(1 for s in sampled if (s['year'], s['month']) == period)
        print(f"{period[0]}-{period[1]:02d}: {len(period_pages)} pages "
              f"→ {n_sampled} sampled")

    return sampled


def extract_page_images(sampled_pages, pdf_folder, output_folder):
    """Extract page images from PDFs for sampled pages."""
    print("\nExtracting page images from PDFs...")

    # Group by PDF file
    by_pdf = {}
    for page in sampled_pages:
        pdf_name = f"{page['year']}-{page['month']:02d}.pdf"
        if pdf_name not in by_pdf:
            by_pdf[pdf_name] = []
        by_pdf[pdf_name].append(page)

    total_extracted = 0
    for pdf_name, pages in sorted(by_pdf.items()):
        pdf_path = os.path.join(pdf_folder, pdf_name)
        if not os.path.exists(pdf_path):
            print(f"  Warning: {pdf_name} not found")
            continue

        # Get all page numbers we need from this PDF
        page_nums = sorted(set(p['page_num'] for p in pages))

        print(f"  {pdf_name}: extracting {len(page_nums)} pages...")

        # Convert specific pages to images
        for page_num in page_nums:
            try:
                # pdf2image uses 1-indexed pages
                images = convert_from_path(
                    pdf_path,
                    first_page=page_num,
                    last_page=page_num,
                    dpi=150
                )

                if images:
                    # Save with same naming as markdown files
                    year, month = pdf_name.replace('.pdf', '').split('-')
                    img_name = f"{year}-{month}page_{page_num}.png"
                    img_path = os.path.join(output_folder, img_name)
                    images[0].save(img_path, 'PNG')
                    total_extracted += 1

            except Exception as e:
                print(f"    Error extracting page {page_num}: {e}")

    print(f"  Total images extracted: {total_extracted}")
    return total_extracted


def copy_sampled_files(sampled_pages, source_folder, dest_folder):
    """Copy sampled markdown files to destination folder."""
    print("\nCopying sampled markdown files...")

    os.makedirs(dest_folder, exist_ok=True)
    copied = 0

    for page in sampled_pages:
        source = os.path.join(source_folder, page['filename'])
        dest = os.path.join(dest_folder, page['filename'])

        if os.path.exists(source):
            shutil.copy2(source, dest)
            copied += 1
        else:
            print(f"  Warning: {page['filename']} not found")

    print(f"  Copied {copied} markdown files")
    return copied


def main():
    base_path = "/home/melvin/projects/INF-MLLM/Infinity-Parser"
    output_folder = os.path.join(base_path, "output_folders")
    csv_path = os.path.join(base_path, "output_categorize.csv")
    pdf_folder = os.path.join(base_path, "kitlv_rnw_pdfs", "kitlv_rnw_pdfs")
    sampled_folder = os.path.join(base_path, "sampled_pages_400_undefined")

    print("Stratified Temporal Page Sampling — Undefined Pages")
    print("=" * 60)

    # Load undefined pages from categorization CSV
    pages = get_undefined_pages(output_folder, csv_path)

    # Sample 400 pages
    sampled = stratified_sample(pages, n_samples=400)
    sampled.sort(key=lambda p: (p['year'], p['month'], p['page_num']))

    print(f"\nTotal sampled: {len(sampled)} pages")

    # Save results
    output_json = os.path.join(base_path, "sampled_pages_400_undefined.json")
    output_txt = os.path.join(base_path, "sampled_pages_400_undefined.txt")

    with open(output_json, 'w') as f:
        json.dump(sampled, f, indent=2)

    with open(output_txt, 'w') as f:
        for page in sampled:
            f.write(f"{page['filename']}\n")

    print(f"\nSaved metadata to:")
    print(f"  {output_json}")
    print(f"  {output_txt}")

    # Show statistics
    print("\nSample distribution:")
    by_year = {}
    for page in sampled:
        by_year[page['year']] = by_year.get(page['year'], 0) + 1

    for year in sorted(by_year.keys()):
        print(f"  {year}: {by_year[year]} pages")

    # Create sampled pages folder
    print("\n" + "=" * 60)
    print("Creating sampled pages folder...")
    print("=" * 60)

    os.makedirs(sampled_folder, exist_ok=True)

    # Copy markdown files
    copy_sampled_files(sampled, output_folder, sampled_folder)

    # Extract page images from PDFs
    extract_page_images(sampled, pdf_folder, sampled_folder)

    print(f"\n✓ Complete! All files saved to: {sampled_folder}")


if __name__ == "__main__":
    main()

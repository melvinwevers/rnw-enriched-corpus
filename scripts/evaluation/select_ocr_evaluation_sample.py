#!/usr/bin/env python3
"""
Select 50 pages from the 400 sampled undefined pages for OCR evaluation.
Uses stratified sampling by year to ensure temporal coverage.
"""

import json
import random
from pathlib import Path
from collections import defaultdict

# Configuration
SAMPLE_JSON = "sampled_pages_400_undefined.json"
SAMPLE_DIR = Path("sampled_pages_400_undefined")
OUTPUT_JSON = "ocr_evaluation_sample_50.json"
OUTPUT_DIR = Path("ocr_evaluation_sample")
SAMPLE_SIZE = 50

def main():
    # Load the 400 sampled pages
    with open(SAMPLE_JSON) as f:
        pages = json.load(f)

    print(f"Loaded {len(pages)} pages from {SAMPLE_JSON}")

    # Group by year
    pages_by_year = defaultdict(list)
    for page in pages:
        pages_by_year[page['year']].append(page)

    # Print distribution
    print("\nDistribution by year:")
    for year in sorted(pages_by_year.keys()):
        print(f"  {year}: {len(pages_by_year[year])} pages")

    # Calculate proportional sample size per year
    year_samples = {}
    total_pages = len(pages)
    for year, year_pages in pages_by_year.items():
        proportion = len(year_pages) / total_pages
        year_samples[year] = max(1, round(proportion * SAMPLE_SIZE))

    # Adjust to exactly 50 (due to rounding)
    while sum(year_samples.values()) > SAMPLE_SIZE:
        # Remove from year with most samples
        max_year = max(year_samples.items(), key=lambda x: x[1])[0]
        year_samples[max_year] -= 1

    while sum(year_samples.values()) < SAMPLE_SIZE:
        # Add to year with most available pages relative to sample
        max_year = max(
            year_samples.items(),
            key=lambda x: len(pages_by_year[x[0]]) / (x[1] + 1)
        )[0]
        year_samples[max_year] += 1

    print(f"\nTarget sample sizes by year (total={sum(year_samples.values())}):")
    for year in sorted(year_samples.keys()):
        print(f"  {year}: {year_samples[year]} pages")

    # Sample from each year
    random.seed(42)  # For reproducibility
    selected_pages = []
    for year, n_samples in year_samples.items():
        year_pages = pages_by_year[year]
        selected = random.sample(year_pages, min(n_samples, len(year_pages)))
        selected_pages.extend(selected)

    # Sort by year and month for easier review
    selected_pages.sort(key=lambda x: (x['year'], x['month'], x['page_num']))

    print(f"\nSelected {len(selected_pages)} pages for OCR evaluation")

    # Create output directory
    OUTPUT_DIR.mkdir(exist_ok=True)

    # Copy images and create manifest
    manifest = []
    for page in selected_pages:
        filename = page['filename']
        img_filename = filename.replace('.md', '.png')

        # Paths
        src_img = SAMPLE_DIR / img_filename
        dst_img = OUTPUT_DIR / img_filename

        # Create symlinks to avoid duplication
        if src_img.exists():
            if dst_img.exists():
                dst_img.unlink()
            dst_img.symlink_to(src_img.absolute())
        else:
            print(f"Warning: Image not found: {src_img}")

        # Build manifest entry
        year = page['year']
        month = f"{page['month']:02d}"
        ocr_path = f"output_folders/{year}/{month}/{filename}"
        sampled_path = f"sampled_pages_400_undefined/{filename}"

        manifest.append({
            'filename': filename,
            'year': year,
            'month': page['month'],
            'page_num': page['page_num'],
            'image': str(OUTPUT_DIR / img_filename),
            'ocr_markdown_original': ocr_path,
            'ocr_markdown_sampled': sampled_path,
            'manual_transcription': None  # To be filled after Transkribus
        })

    # Save manifest
    with open(OUTPUT_JSON, 'w') as f:
        json.dump(manifest, f, indent=2)

    print(f"\nManifest saved to: {OUTPUT_JSON}")
    print(f"Images linked in: {OUTPUT_DIR}/")
    print(f"\nNext steps:")
    print(f"1. Import images from {OUTPUT_DIR}/ into Transkribus")
    print(f"2. Manually transcribe all 50 pages")
    print(f"3. Export transcriptions as .txt files with same base names")
    print(f"4. Run: python prepare_ocr_comparison.py")

if __name__ == '__main__':
    main()

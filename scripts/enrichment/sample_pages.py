#!/usr/bin/env python3
"""
Stratified Sampling for RNW Undefined Pages

Selects a representative sample of pages classified as 'undefined' by categorize.py.

Strategy:
- Proportional allocation by period (year-month)
- Within each period, sample evenly from early/middle/late sections
- Copies markdown files and extracts corresponding page images from PDFs

Usage:
  python scripts/enrichment/sample_pages.py --input output_categorize.csv --output sampled_pages_400/
  python scripts/enrichment/sample_pages.py --samples 200  # Custom sample size
"""

import argparse
import csv
import json
import logging
import random
import re
import shutil
import sys
from pathlib import Path
from typing import Dict, List

from pdf2image import convert_from_path
from tqdm import tqdm

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('sample_pages.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


def get_undefined_pages(
    output_folder: Path,
    csv_path: Path
) -> List[Dict]:
    """
    Get pages classified as 'undefined', cross-referenced with existing files.

    Args:
        output_folder: Directory containing markdown files
        csv_path: Path to categorization CSV from categorize.py

    Returns:
        List of page dicts with metadata
    """
    # Load undefined filenames from CSV
    undefined_filenames = set()
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['category'] == 'undefined':
                undefined_filenames.add(row['filename'])

    logger.info(f"Undefined pages in CSV: {len(undefined_filenames)}")

    # Parse metadata and verify files exist
    pages = []
    for filename in undefined_filenames:
        # Find file (could be in subdirectory)
        matches = list(output_folder.rglob(filename))
        if not matches:
            continue

        filepath = matches[0]

        # Extract year-month-page from filename
        # Pattern: {year}-{month}page_{pagenum}.md
        match = re.match(r'(\d{4})-(\d{2})page_(\d+)\.md', filename)
        if match:
            pages.append({
                'filename': filename,
                'filepath': filepath,
                'year': int(match.group(1)),
                'month': int(match.group(2)),
                'page_num': int(match.group(3))
            })

    logger.info(f"Undefined pages present on disk: {len(pages)}")
    return pages


def stratified_sample(
    pages: List[Dict],
    n_samples: int,
    seed: int = 42
) -> List[Dict]:
    """
    Sample n pages with stratification by period and temporal position.

    Strategy:
    1. Group by year-month
    2. Allocate proportionally
    3. Within each group, sample from early/middle/late thirds

    Args:
        pages: List of page dicts
        n_samples: Number of pages to sample
        seed: Random seed for reproducibility

    Returns:
        List of sampled page dicts
    """
    random.seed(seed)

    # Group by period
    by_period: Dict[tuple, List[Dict]] = {}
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
        logger.info(f"{period[0]}-{period[1]:02d}: {len(period_pages)} pages → {n_sampled} sampled")

    return sampled


def extract_page_images(
    sampled_pages: List[Dict],
    pdf_folder: Path,
    output_folder: Path,
    dpi: int = 150
) -> int:
    """
    Extract page images from PDFs for sampled pages.

    Args:
        sampled_pages: List of sampled page dicts
        pdf_folder: Directory containing source PDFs
        output_folder: Directory to save extracted images
        dpi: DPI for image extraction

    Returns:
        Number of images extracted
    """
    logger.info("Extracting page images from PDFs...")

    # Group by PDF file
    by_pdf: Dict[str, List[Dict]] = {}
    for page in sampled_pages:
        pdf_name = f"{page['year']}-{page['month']:02d}.pdf"
        if pdf_name not in by_pdf:
            by_pdf[pdf_name] = []
        by_pdf[pdf_name].append(page)

    total_extracted = 0
    for pdf_name, pages in tqdm(sorted(by_pdf.items()), desc="Extracting images"):
        pdf_path = pdf_folder / pdf_name
        if not pdf_path.exists():
            logger.warning(f"PDF not found: {pdf_name}")
            continue

        # Get all page numbers we need from this PDF
        page_nums = sorted(set(p['page_num'] for p in pages))

        # Convert specific pages to images
        for page_num in page_nums:
            try:
                # pdf2image uses 1-indexed pages
                images = convert_from_path(
                    pdf_path,
                    first_page=page_num,
                    last_page=page_num,
                    dpi=dpi
                )

                if images:
                    # Save with same naming as markdown files
                    year, month = pdf_name.replace('.pdf', '').split('-')
                    img_name = f"{year}-{month}page_{page_num}.png"
                    img_path = output_folder / img_name
                    images[0].save(img_path, 'PNG')
                    total_extracted += 1

            except Exception as e:
                logger.error(f"Error extracting page {page_num} from {pdf_name}: {e}")

    logger.info(f"Extracted {total_extracted} images")
    return total_extracted


def copy_sampled_files(
    sampled_pages: List[Dict],
    dest_folder: Path
) -> int:
    """
    Copy sampled markdown files to destination folder.

    Args:
        sampled_pages: List of sampled page dicts with 'filepath' key
        dest_folder: Destination directory

    Returns:
        Number of files copied
    """
    logger.info("Copying sampled markdown files...")

    dest_folder.mkdir(parents=True, exist_ok=True)
    copied = 0

    for page in tqdm(sampled_pages, desc="Copying files"):
        source = page['filepath']
        dest = dest_folder / page['filename']

        try:
            if source.exists():
                shutil.copy2(source, dest)
                copied += 1
            else:
                logger.warning(f"Source file not found: {page['filename']}")
        except Exception as e:
            logger.error(f"Failed to copy {page['filename']}: {e}")

    logger.info(f"Copied {copied} markdown files")
    return copied


def main():
    parser = argparse.ArgumentParser(
        description="Stratified sampling of undefined pages",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("output_categorize.csv"),
        help="Input CSV from categorize.py (default: output_categorize.csv)"
    )
    parser.add_argument(
        "--output-folder",
        type=Path,
        help="Output directory for sampled files (required)"
    )
    parser.add_argument(
        "--markdown-dir",
        type=Path,
        default=Path("output_folders"),
        help="Directory with markdown files (default: output_folders)"
    )
    parser.add_argument(
        "--pdf-dir",
        type=Path,
        default=Path("kitlv_rnw_pdfs"),
        help="Directory with PDF files (default: kitlv_rnw_pdfs)"
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=400,
        help="Number of pages to sample (default: 400)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed (default: 42)"
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=150,
        help="DPI for image extraction (default: 150)"
    )
    parser.add_argument(
        "--no-images",
        action="store_true",
        help="Skip PDF image extraction"
    )

    args = parser.parse_args()

    # Validate arguments
    if not args.output_folder:
        parser.error("--output-folder is required")

    if not args.input.exists():
        logger.error(f"Input CSV not found: {args.input}")
        sys.exit(1)

    if not args.markdown_dir.exists():
        logger.error(f"Markdown directory not found: {args.markdown_dir}")
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("Stratified Temporal Page Sampling — Undefined Pages")
    logger.info("=" * 60)

    # Load undefined pages
    pages = get_undefined_pages(args.markdown_dir, args.input)
    if not pages:
        logger.error("No undefined pages found")
        sys.exit(1)

    # Sample pages
    sampled = stratified_sample(pages, n_samples=args.samples, seed=args.seed)
    sampled.sort(key=lambda p: (p['year'], p['month'], p['page_num']))

    logger.info(f"Total sampled: {len(sampled)} pages")

    # Save metadata
    metadata_json = args.output_folder.parent / f"{args.output_folder.name}.json"
    metadata_txt = args.output_folder.parent / f"{args.output_folder.name}.txt"

    # Remove filepath (not JSON serializable) for JSON output
    sampled_for_json = [
        {k: v for k, v in page.items() if k != 'filepath'}
        for page in sampled
    ]

    metadata_json.parent.mkdir(parents=True, exist_ok=True)
    metadata_json.write_text(json.dumps(sampled_for_json, indent=2))

    with open(metadata_txt, 'w') as f:
        for page in sampled:
            f.write(f"{page['filename']}\n")

    logger.info(f"Saved metadata to:")
    logger.info(f"  {metadata_json}")
    logger.info(f"  {metadata_txt}")

    # Show statistics
    logger.info("\nSample distribution by year:")
    by_year = {}
    for page in sampled:
        by_year[page['year']] = by_year.get(page['year'], 0) + 1

    for year in sorted(by_year.keys()):
        logger.info(f"  {year}: {by_year[year]} pages")

    # Copy files and extract images
    logger.info("\n" + "=" * 60)
    logger.info("Creating sampled pages folder...")
    logger.info("=" * 60)

    copy_sampled_files(sampled, args.output_folder)

    if not args.no_images and args.pdf_dir.exists():
        extract_page_images(sampled, args.pdf_dir, args.output_folder, dpi=args.dpi)
    elif not args.no_images:
        logger.warning(f"PDF directory not found, skipping image extraction: {args.pdf_dir}")

    logger.info(f"\n✅ Complete! All files saved to: {args.output_folder}")


if __name__ == "__main__":
    main()

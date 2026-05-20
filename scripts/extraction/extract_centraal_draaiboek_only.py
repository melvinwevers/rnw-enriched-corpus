#!/usr/bin/env python3
"""
Extract music references from centraal draaiboek pages only.

This script finds centraal draaiboek files that haven't been processed yet
and extracts music references from them, appending to the existing results.

Usage:
    python extract_centraal_draaiboek_only.py [--output OUTPUT_FILE]
"""

import argparse
import asyncio
import json
import logging
from pathlib import Path
from typing import Set

# Import from the main extraction script
from extract_music_references import (
    CENTRAAL_DRAAIBOEK_RE,
    UnifiedAPIClient,
    process_file,
    MAX_CONCURRENT_REQUESTS,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


def load_processed_files(existing_jsonl: Path) -> Set[str]:
    """Load set of source files that have already been processed."""
    processed = set()
    if existing_jsonl.exists():
        logger.info(f"Loading existing results from {existing_jsonl}")
        with open(existing_jsonl, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                    if "source_file" in entry:
                        processed.add(entry["source_file"])
                except json.JSONDecodeError:
                    continue
        logger.info(f"Found {len(processed)} already-processed files")
    return processed


def find_centraal_draaiboek_files(
    input_dir: Path,
    processed_files: Set[str]
) -> list[Path]:
    """
    Find all centraal draaiboek files that haven't been processed yet.
    """
    candidates = []
    md_files = sorted(input_dir.rglob("*.md"))
    logger.info(f"Scanning {len(md_files)} markdown files for centraal draaiboek...")

    for f in md_files:
        # Skip if already processed
        if f.name in processed_files:
            continue

        try:
            content = f.read_text(encoding="utf-8", errors="replace")
            if CENTRAAL_DRAAIBOEK_RE.search(content):
                candidates.append(f)
        except Exception as e:
            logger.warning(f"Could not read {f}: {e}")

    logger.info(f"Found {len(candidates)} unprocessed centraal draaiboek files.")
    return candidates


async def main():
    parser = argparse.ArgumentParser(
        description="Extract music from centraal draaiboek pages only"
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("/home/melvin/projects/wereldomroep/output_folders"),
        help="Input directory with markdown files",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("music_references_centraal_draaiboek.jsonl"),
        help="Output JSONL file for new extractions",
    )
    parser.add_argument(
        "--existing",
        type=Path,
        default=Path("music_references_enriched.jsonl"),
        help="Existing JSONL file to check for already-processed files",
    )
    args = parser.parse_args()

    # Load already-processed files
    processed_files = load_processed_files(args.existing)

    # Find unprocessed centraal draaiboek files
    files_to_process = find_centraal_draaiboek_files(args.input, processed_files)

    if not files_to_process:
        logger.info("No new centraal draaiboek files to process!")
        return

    logger.info(f"Will extract music from {len(files_to_process)} centraal draaiboek files")
    logger.info(f"Output will be written to: {args.output}")

    # Initialize API client
    client = UnifiedAPIClient()

    # Process files with concurrency control
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    tasks = [
        process_file(f, client, args.output, semaphore)
        for f in files_to_process
    ]

    # Run all tasks
    results = await asyncio.gather(*tasks)

    # Summary
    total_extracted = sum(len(r) for r in results)
    logger.info(f"✓ Extraction complete!")
    logger.info(f"  Processed: {len(files_to_process)} files")
    logger.info(f"  Extracted: {total_extracted} music references")
    logger.info(f"  Output: {args.output}")
    logger.info(f"  You can now merge with {args.existing} if desired")


if __name__ == "__main__":
    asyncio.run(main())

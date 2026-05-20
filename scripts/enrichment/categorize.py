#!/usr/bin/env python3
"""
Document Classification and Language Detection for RNW Archive

Classifies OCR-extracted markdown files into document types using regex patterns
with fuzzy matching (Levenshtein distance). Detects language using py3langid.

Categories:
- centraal_draaiboek: Central script/schedule
- draaiboek: Program schedule
- dagrapport: Day report
- muziek_programma: Music program
- nieuws: News
- rubriek: Section/column
- undefined: No pattern match

Adapted from: https://github.com/Herbje/RNW/notebooks/categorize.ipynb

Usage:
  python scripts/enrichment/categorize.py --input output_folders/ --output output_categorize.csv
  python scripts/enrichment/categorize.py --workers 8  # Use 8 CPU cores
"""

import argparse
import csv
import logging
import sys
from pathlib import Path
from typing import List, Tuple

import multiprocess as mp
import regex
from py3langid.langid import MODEL_FILE, LanguageIdentifier
from tqdm import tqdm

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('categorize.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Regex Patterns with Fuzzy Matching (Levenshtein distance)
# ---------------------------------------------------------------------------
# Short patterns allow 2 errors, long patterns allow 3 errors
# This matches RNW-main logic exactly

ERRORS_SHORT = 2   # For short patterns (DRAAIBOEK, Rubriek, etc.)
ERRORS_LONG = 3    # For long patterns (RADIO NEDERLAND WERELDOMROEP, etc.)

# Compile patterns with error tolerance
PATTERNS = {
    'radio_start': regex.compile(
        rf"(RADIO NEDERLAND( | - |\n)WERELDOMROEP){{e<={ERRORS_LONG}}}"
    ),
    'radio': regex.compile(
        rf"(RADIO NEDERLAND( | - |\n)WERELDOMROEP){{e<={ERRORS_LONG}}}"
    ),
    'dagrapport': regex.compile(
        rf"(DAGRAPPORT((\n|\s)*)?VAN DE OMROEPER|RAPPORT((\n|\s)*)?VAN DE UITZENDING){{e<={ERRORS_LONG}}}"
    ),
    'technische_dienst': regex.compile(
        rf"(((RADIO NEDERLAND|RADIO NEDERLAND WERELDOMROEP)(\n)*)?DAGRAPPORT STUDIODIENST){{e<={ERRORS_LONG}}}"
    ),
    'centraal_draaiboek': regex.compile(
        rf"(CENTRAAL DRAAIBOEK){{e<={ERRORS_SHORT}}}"
    ),
    'draaiboek': regex.compile(
        rf"(DRAAIBOEK){{e<={ERRORS_SHORT}}}"
    ),
    'muziek_programma': regex.compile(
        rf"(MUZIEK-GRAMMOFOONPLATEN- PROGRAMMA|MUZIEKPROGRAMMA){{e<={ERRORS_LONG}}}"
    ),
    'nieuws': regex.compile(
        rf"(Nieuws in het |Indonesisch bulletin ){{e<={ERRORS_SHORT}}}",
        flags=regex.IGNORECASE
    ),
    'rubriek': regex.compile(
        rf"(Rubriek:){{e<={ERRORS_SHORT}}}",
        flags=regex.IGNORECASE
    ),
}


def clean_text(text: str) -> str:
    """
    Remove ```markdown ... ``` fence that Infinity-Parser adds.

    Args:
        text: Raw markdown text

    Returns:
        Cleaned text without markdown fences
    """
    lines = text.splitlines(True)
    if lines and lines[0] == "```markdown\n":
        lines = lines[1:]
    if lines and lines[-1] == "```":
        lines = lines[:-1]
    return "".join(lines)


def get_category(text: str) -> str:
    """
    Determine document category using regex patterns with fuzzy matching.

    Priority order (first match wins):
    1. centraal_draaiboek: Contains centraal draaiboek pattern (no radio_start required)
    2. draaiboek: Contains radio start AND draaiboek pattern
    3. dagrapport: Contains dagrapport OR technische dienst pattern
    4. muziek_programma: Contains muziek programma AND radio pattern
    5. nieuws: Contains nieuws pattern
    6. rubriek: Contains rubriek pattern
    7. undefined: No patterns matched

    Args:
        text: Document text to classify

    Returns:
        Category string
    """
    # IMPORTANT: centraal_draaiboek checked FIRST and does NOT require radio_start
    if PATTERNS['centraal_draaiboek'].search(text):
        return "centraal_draaiboek"
    elif PATTERNS['radio_start'].match(text) and PATTERNS['draaiboek'].search(text):
        return "draaiboek"
    elif PATTERNS['dagrapport'].search(text) or PATTERNS['technische_dienst'].match(text):
        return "dagrapport"
    elif PATTERNS['muziek_programma'].match(text) and PATTERNS['radio'].search(text):
        return "muziek_programma"
    elif PATTERNS['nieuws'].match(text):
        return "nieuws"
    elif PATTERNS['rubriek'].match(text):
        return "rubriek"
    else:
        return "undefined"


# ---------------------------------------------------------------------------
# Language Detection
# ---------------------------------------------------------------------------
# Worker-local language identifier (initialized per process)
_identifier_subset: LanguageIdentifier = None


def _init_worker(languages: List[str]) -> None:
    """
    Initialize language identifier in worker process.

    Args:
        languages: List of ISO 639-1 language codes to restrict detection
    """
    global _identifier_subset
    _identifier_subset = LanguageIdentifier.from_pickled_model(MODEL_FILE)
    _identifier_subset.set_languages(languages)


def get_language_subset(text: str) -> str:
    """
    Detect language using worker-local identifier.

    Args:
        text: Text to analyze

    Returns:
        ISO 639-1 language code (e.g., 'nl', 'en', 'id', 'es')
    """
    return _identifier_subset.classify(text)[0]


# ---------------------------------------------------------------------------
# File Processing
# ---------------------------------------------------------------------------

def process_file(file_path: Path) -> Tuple[str, str, str]:
    """
    Process a single markdown file: clean, classify, detect language.

    Args:
        file_path: Path to markdown file

    Returns:
        Tuple of (filename, category, language)
    """
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as fh:
            file_text = clean_text(fh.read())

        category = get_category(file_text)
        language = get_language_subset(file_text)

        return (file_path.name, category, language)
    except Exception as e:
        logger.error(f"Failed to process {file_path.name}: {e}")
        return (file_path.name, "error", "unknown")


def main():
    parser = argparse.ArgumentParser(
        description="Classify RNW documents and detect language",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("output_folders"),
        help="Input directory with markdown files (default: output_folders)"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output_categorize.csv"),
        help="Output CSV file (default: output_categorize.csv)"
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=mp.cpu_count() - 1,
        help=f"Number of worker processes (default: {mp.cpu_count() - 1})"
    )
    parser.add_argument(
        "--languages",
        nargs="+",
        default=["nl", "en", "id", "es"],
        help="Language codes for detection (default: nl en id es)"
    )

    args = parser.parse_args()

    # Validate input directory
    if not args.input.exists():
        logger.error(f"Input directory does not exist: {args.input}")
        sys.exit(1)

    # Find markdown files
    md_files = list(args.input.rglob("*.md"))
    if not md_files:
        logger.error(f"No markdown files found in {args.input}")
        sys.exit(1)

    logger.info(f"Found {len(md_files)} markdown files in {args.input}")
    logger.info(f"Using {args.workers} worker processes")
    logger.info(f"Language detection: {', '.join(args.languages)}")
    logger.info(f"Output: {args.output}")

    # Create output directory if needed
    args.output.parent.mkdir(parents=True, exist_ok=True)

    # Process files with multiprocessing
    try:
        with open(args.output, "w", newline="", encoding="utf-8") as csv_file:
            csv_writer = csv.writer(csv_file)
            csv_writer.writerow(["filename", "category", "language"])

            with mp.Pool(args.workers, initializer=_init_worker, initargs=(args.languages,)) as pool:
                for result in tqdm(
                    pool.imap_unordered(process_file, md_files, chunksize=64),
                    total=len(md_files),
                    desc="Classifying"
                ):
                    csv_writer.writerow(result)

        logger.info(f"✅ Complete! Results saved to {args.output}")

        # Show summary statistics
        import pandas as pd
        df = pd.read_csv(args.output)
        logger.info("\nCategory distribution:")
        for category, count in df['category'].value_counts().items():
            logger.info(f"  {category}: {count:,}")

    except Exception as e:
        logger.error(f"Processing failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

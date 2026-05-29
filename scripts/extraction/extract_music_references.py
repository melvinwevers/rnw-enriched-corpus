#!/usr/bin/env python3
"""
Extract music references from Radio Nederland broadcast logs.

Uses rnw_pages_csv.csv to identify pages by category (muziek_programma,
centraal_draaiboek, dagrapport) rather than scanning all 226K markdown files,
then calls the SURF LLM to extract structured music metadata.

Usage:
    python extraction/extract_music_references.py [--input OUTPUT_FOLDERS] [--csv rnw_pages_csv.csv] [--output results.jsonl]
"""

import argparse
import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Optional

import pandas as pd
import regex  # fuzzy regex — pip install regex

# Allow importing from project root
sys.path.insert(0, str(Path(__file__).parent.parent))
from extraction.unified_api_client import UnifiedAPIClient

# Import prompt modules
from extraction.prompts import muziekprogramma, dagrapport, centraal_draaiboek

# Import shared utilities
from extraction import utils

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
ERRORS_ALLOWED = 2                  # fuzzy-match tolerance for MUZIEKPROGRAMMA
MAX_CONCURRENT_REQUESTS = 2         # parallel LLM calls
REQUEST_DELAY_SECONDS = 1.0         # delay between requests (SURF rate limiting)
MAX_RETRIES = 3
MAX_TOKENS = 4096

# Fuzzy regex that matches all known variants of a music-programme section header.
# Used in extract_music_sections() to locate blocks within muziekprogramma pages.
MUZIEK_PROGRAMMA_RE = regex.compile(
    r"("
    r"MUZIEK-GRAMMOFOONPLATEN-?\s*PROGRAMMA"
    r"|MUZIEK-?PROGRAMMA"
    r"|MUZIEKPROGRAMMA"
    r"|MUZIKALE?\s+INTERMEZZO"
    r"|MANA-?SUKA"
    r"){e<=" + str(ERRORS_ALLOWED) + r"}",
    regex.IGNORECASE,
)

# Signal that a dagrapport page likely contains music (catalog numbers / W.O. codes).
# Used to skip dagrapport pages with no music after pre-filtering by category.
DAGRAPPORT_MUSIC_RE = regex.compile(
    r"W\.O\.\s*\d+|(?:HMV|Decca|Odeon|Philips|Phil\.|Columbia|Col\.|Parlophone|Parl\.|Capitol|Cap\.|"
    r"Brunswick|Mercury|Polydor|Pathé|Pathe|MGM|RCA|Victor|London|Lond\.|Oriole|Telefunken|"
    r"Continental|Coral|Fontana|Irama|Cupol)\b",
    regex.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Prompts are now imported from prompts/ subpackage
# ---------------------------------------------------------------------------






# ---------------------------------------------------------------------------
# Document parsing helpers
# ---------------------------------------------------------------------------
# Date extraction functions moved to utils.py


def extract_music_sections(text: str) -> list[str]:
    """
    Split the document into lines, locate MUZIEKPROGRAMMA headers, and
    return the surrounding block (header + continuation rows) as raw text chunks.

    Strategy: once we see a matching header row, collect subsequent 'empty-time'
    continuation rows (rows where the time column is blank or a duration) until
    we hit a row with a real time entry or a section-ending keyword.
    """
    lines = text.splitlines()
    sections: list[str] = []
    i = 0
    while i < len(lines):
        if MUZIEK_PROGRAMMA_RE.search(lines[i]):
            block = [lines[i]]
            j = i + 1
            while j < len(lines):
                line = lines[j]
                # A table row that starts a new programme slot has a real clock
                # time in the first cell: "| 14.27 |" or "| 13.00 |"
                # Continuation rows have blank or duration-only first cell.
                is_real_time_row = bool(
                    regex.search(r"^\|\s*\d{1,2}[.:]\d{2}", line)
                )
                is_section_header = bool(
                    regex.search(
                        r"^\s*(PARAAF|SAMENSTELLER|---|\|?\s*---)",
                        line,
                        regex.IGNORECASE,
                    )
                )
                if is_real_time_row or is_section_header:
                    break
                block.append(line)
                j += 1
            # Validate: only include sections that have music-related indicators
            # (catalog numbers, W.O. codes, or table structure with pipes)
            section_text = "\n".join(block)
            has_music_indicators = bool(
                regex.search(r"W\.O\.\s*\d+|(?:HMV|Decca|Odeon|Philips|Phil\.|Columbia|"
                             r"Col\.|Parlophone|Capitol|Mercury|Brunswick)\b|\|\s*\d+['\"]",
                             section_text)
            )
            # Also require it to be in table format (has pipe characters)
            has_table_structure = "|" in section_text

            if has_music_indicators or has_table_structure:
                sections.append(section_text)
            else:
                logger.debug(f"Skipping false-positive MANA SUKA match (no music indicators): {section_text[:100]}")
            i = j
        else:
            i += 1
    return sections




def extract_dagrapport_table(text: str) -> Optional[str]:
    """
    Extract the schedule table from a dagrapport page.
    Returns the full table as a text block, or None if no table found.
    The LLM receives the whole table and filters out non-music rows itself.
    """
    lines = text.splitlines()
    table_lines: list[str] = []
    in_table = False
    for line in lines:
        # Table starts at the header row with VAN | TOT | AARD
        if not in_table and regex.search(r"\|\s*VAN\s*\||\|\s*TOT\s*\|", line, regex.IGNORECASE):
            in_table = True
        if in_table:
            # Stop at PARAAF / SAMENSTELLER / signature footer lines
            if regex.search(r"^\s*(PARAAF|SAMENSTELLER)", line, regex.IGNORECASE):
                break
            table_lines.append(line)
    return "\n".join(table_lines) if table_lines else None


def extract_centraal_draaiboek_table(text: str) -> Optional[str]:
    """
    Extract the broadcast schedule table from a centraal draaiboek page.

    Table structure:
    | PLAAT-AANDUIDING | PROGRAMMA-ONDERDEEL EN/OF SPREKER | TEKST |
    (or variations like | PLAAT-AANDUIDING TUNE | ...)

    Returns the full table as a text block, or None if no table found.
    The LLM receives the whole table and filters music rows from non-music content.
    """
    lines = text.splitlines()
    table_lines: list[str] = []
    in_table = False

    for line in lines:
        # Table starts at header row with PLAAT-AANDUIDING or PROGRAMMA-ONDERDEEL
        # Allow for extra text after these keywords (e.g., "PLAAT-AANDUIDING TUNE")
        if not in_table and regex.search(
            r"\|\s*PLAAT.AANDUIDING|\|\s*PROGRAMMA.ONDERDEEL",
            line,
            regex.IGNORECASE,
        ):
            in_table = True

        if in_table:
            # Stop at footer signature lines or page breaks
            if regex.search(
                r"^\s*(PARAAF|SAMENSTELLER|HH\s+Nijland)",
                line,
                regex.IGNORECASE,
            ):
                break
            table_lines.append(line)

    return "\n".join(table_lines) if table_lines else None


def find_music_files_from_csv(
    csv_path: Path, input_dir: Path
) -> list[tuple[Path, str]]:
    """
    Use rnw_pages_csv.csv to identify pages to process.

    Returns (path, doc_type) pairs for:
      - All muziek_programma pages → doc_type 'muziekprogramma'
      - All centraal_draaiboek pages → doc_type 'centraal_draaiboek'
      - Dagrapport pages that contain music indicators → doc_type 'dagrapport'

    Dagrapport pages are still read to check for catalog numbers / W.O. codes,
    but this is ~11K files rather than all 226K.
    """
    df = pd.read_csv(csv_path, usecols=["filename", "category"])
    target = {"muziek_programma", "centraal_draaiboek", "dagrapport"}
    df = df[df["category"].isin(target)]
    logger.info(f"CSV: {len(df)} candidate pages in target categories.")

    candidates: list[tuple[Path, str]] = []
    missing = 0
    dagrapport_total = 0
    dagrapport_with_music = 0

    for _, row in df.iterrows():
        fname: str = row["filename"]
        category: str = row["category"]
        fpath = input_dir / fname[:4] / fname[5:7] / fname

        if not fpath.exists():
            missing += 1
            continue

        if category == "dagrapport":
            dagrapport_total += 1
            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except Exception as e:
                logger.warning(f"Could not read {fpath}: {e}")
                continue
            if DAGRAPPORT_MUSIC_RE.search(content):
                candidates.append((fpath, "dagrapport"))
                dagrapport_with_music += 1
        elif category == "centraal_draaiboek":
            candidates.append((fpath, "centraal_draaiboek"))
        else:  # muziek_programma
            candidates.append((fpath, "muziekprogramma"))

    if missing:
        logger.warning(f"{missing} files listed in CSV not found under {input_dir} — OCR not yet run?")
    logger.info(
        f"Found {len(candidates)} files with music content "
        f"(dagrapport: {dagrapport_with_music}/{dagrapport_total} have music indicators)."
    )
    return candidates


# ---------------------------------------------------------------------------
# LLM extraction
# ---------------------------------------------------------------------------

async def call_llm(
    client: UnifiedAPIClient,
    prompt: str,
    system_prompt: str = None,
) -> Optional[str]:
    """Call the SURF LLM with a text-only prompt and return the raw response."""
    if system_prompt is None:
        system_prompt = muziekprogramma.SYSTEM_PROMPT
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = await client.chat_completion(
                messages=messages,
                max_tokens=MAX_TOKENS,
                temperature=0.0,
            )
            return response["choices"][0]["message"]["content"].strip()
        except Exception as e:
            logger.warning(f"LLM call failed (attempt {attempt}/{MAX_RETRIES}): {e}")
            if attempt < MAX_RETRIES:
                await asyncio.sleep(2 ** attempt)
    return None


def parse_json_response(raw: str) -> Optional[list]:
    """
    Robustly parse the model's JSON response.
    Handles markdown code fences and trailing prose.
    """
    if not raw:
        return None
    # Strip markdown code fence if present
    raw = regex.sub(r"^```(?:json)?\s*", "", raw, flags=regex.MULTILINE)
    raw = regex.sub(r"```\s*$", "", raw, flags=regex.MULTILINE).strip()
    # Try direct parse
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            return [parsed]
    except json.JSONDecodeError:
        pass
    # Try to extract first JSON array via regex
    m = regex.search(r"\[[\s\S]*\]", raw)
    if m:
        try:
            parsed = json.loads(m.group(0))
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass
    logger.debug(f"Could not parse JSON from: {raw[:300]}")
    return None


# ---------------------------------------------------------------------------
# Checkpoint helpers moved to utils.py
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Main processing loop
# ---------------------------------------------------------------------------

async def process_file(
    file: Path,
    doc_type: str,
    client: UnifiedAPIClient,
    results_file: Path,
    semaphore: asyncio.Semaphore,
) -> list[dict]:
    """Process a single markdown file and return extracted music entries."""
    async with semaphore:
        content = file.read_text(encoding="utf-8", errors="replace")
        date = utils.resolve_date(utils.extract_date_from_header(content), file.name)

        if doc_type == "dagrapport":
            table = extract_dagrapport_table(content)
            if not table:
                logger.debug(f"{file.name}: dagrapport but no schedule table found.")
                return []
            date_line = f"DAG EN DATUM (parsed): {date}\n" if date else ""
            prompt = dagrapport.build_prompt(date_line + table)
            raw = await call_llm(client, prompt, system_prompt=dagrapport.SYSTEM_PROMPT)

        elif doc_type == "centraal_draaiboek":
            table = extract_centraal_draaiboek_table(content)
            if not table:
                logger.debug(f"{file.name}: centraal_draaiboek but no schedule table found.")
                return []
            date_line = f"DAG EN DATUM (parsed): {date}\n" if date else ""
            prompt = centraal_draaiboek.build_prompt(date_line + table)
            raw = await call_llm(client, prompt, system_prompt=centraal_draaiboek.SYSTEM_PROMPT)

        else:  # muziekprogramma
            sections = extract_music_sections(content)
            if not sections:
                logger.debug(f"{file.name}: regex matched but no sections extracted.")
                return []
            date_line = f"DAG EN DATUM (parsed): {date}\n" if date else ""
            combined_text = date_line + "\n\n---\n\n".join(sections)
            prompt = muziekprogramma.build_prompt(combined_text)
            raw = await call_llm(client, prompt, system_prompt=muziekprogramma.SYSTEM_PROMPT)

        await asyncio.sleep(REQUEST_DELAY_SECONDS)

        entries = parse_json_response(raw)
        if not entries:
            logger.warning(f"{file.name}: LLM returned unparseable response.")
            return []

        # Annotate with source metadata
        results = []
        for entry in entries:
            entry["source_file"] = file.name
            entry["date"] = entry.get("date") or date
            entry["doc_type"] = doc_type
            # muziekprogramma pages have no programme_section field in the schema
            if doc_type == "muziekprogramma":
                entry.setdefault("programme_section", None)
            results.append(entry)

        # Write results immediately (append to JSONL)
        with open(results_file, "a", encoding="utf-8") as fh:
            for entry in results:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

        logger.info(f"{file.name} [{doc_type}]: extracted {len(results)} music entries.")
        return results


async def run_extraction(
    input_dir: Path,
    results_file: Path,
    checkpoint_file: Path,
    provider: str,
    csv_path: Path,
) -> None:
    client = UnifiedAPIClient(provider=provider)
    logger.info(f"Using provider={client.provider}, model={client.model}")

    music_files = find_music_files_from_csv(csv_path, input_dir)
    processed = utils.load_checkpoint_set(checkpoint_file)

    # Skip already-processed files
    todo = [(f, dt) for f, dt in music_files if f.name not in processed]
    logger.info(f"{len(todo)} files to process ({len(processed)} already done).")

    if not todo:
        logger.info("Nothing to do.")
        return

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    total_entries = 0

    for file, doc_type in todo:
        entries = await process_file(file, doc_type, client, results_file, semaphore)
        total_entries += len(entries)
        processed.add(file.name)
        utils.save_checkpoint_set(checkpoint_file, processed)

    logger.info(f"Done. Total music entries extracted: {total_entries}")
    logger.info(f"Results written to: {results_file}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract music references from Radio Nederland broadcast logs."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).parent.parent / "output_folders",
        help="Directory containing the parsed markdown files (default: ../output_folders)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).parent / "music_references.jsonl",
        help="Output JSONL file for extracted music entries",
    )
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=Path(__file__).parent / "music_extraction_checkpoint.json",
        help="Checkpoint file to resume interrupted runs",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path(__file__).parent.parent.parent / "rnw_pages_csv.csv",
        help="Path to rnw_pages_csv.csv for page category lookup (default: repo root)",
    )
    parser.add_argument(
        "--provider",
        choices=["surf", "uva"],
        default="surf",
        help="LLM provider to use (default: surf)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Ignore checkpoint and reprocess all files",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if not args.input.is_dir():
        logger.error(f"Input directory not found: {args.input}")
        sys.exit(1)

    if not args.csv.exists():
        logger.error(f"CSV not found: {args.csv}. Pass --csv to specify its location.")
        sys.exit(1)

    # Ensure output directory exists
    args.output.parent.mkdir(parents=True, exist_ok=True)

    if args.reset and args.checkpoint.exists():
        args.checkpoint.unlink()
        logger.info("Checkpoint cleared.")

    asyncio.run(
        run_extraction(
            input_dir=args.input,
            results_file=args.output,
            checkpoint_file=args.checkpoint,
            provider=args.provider,
            csv_path=args.csv,
        )
    )


if __name__ == "__main__":
    main()

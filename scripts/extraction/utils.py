#!/usr/bin/env python3
"""
Shared utilities for extraction scripts.

Provides common functionality for date extraction, file handling,
and checkpoint management.
"""

import datetime
import json
import re
from pathlib import Path
from typing import Optional, Tuple

import regex  # fuzzy regex support

# ---------------------------------------------------------------------------
# Date utilities
# ---------------------------------------------------------------------------

# Dutch month names → month number (for parsing month names in text)
DUTCH_MONTHS = {
    "januari": 1, "februari": 2, "maart": 3, "april": 4,
    "mei": 5, "juni": 6, "juli": 7, "augustus": 8,
    "september": 9, "oktober": 10, "november": 11, "december": 12,
}

# Month number → list of name variants (for fuzzy matching)
MONTH_VARIANTS = {
    1:  ["januari", "jan", "january"],
    2:  ["februari", "feb", "febr", "february"],
    3:  ["maart", "mrt", "march"],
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

# Filename pattern: YYYY-MMpage_NNN.md
FILENAME_DATE_RE = re.compile(r"(\d{4})-(\d{2})page_")


def extract_date_from_header(text: str) -> Optional[str]:
    """
    Extract broadcast date from document header (OCR text).

    Looks for patterns like:
    - "DAG EN DATUM: Woensdag, 1 Maart 1950"
    - "DAG, DATUM: 3/1/65"

    Args:
        text: Document text (typically first few lines)

    Returns:
        ISO date string (YYYY-MM-DD) or None
    """
    # Pattern 1: "DAG EN DATUM: Woensdag, 1 Maart 1950"
    m = regex.search(
        r"DAG\s+EN\s+DATUM[:\s]+(?:\w+[,.]?\s*)?(\d{1,2})\s+(\w+)\s+(\d{4})",
        text,
        regex.IGNORECASE,
    )
    if m:
        day, month_str, year = m.group(1), m.group(2).lower(), m.group(3)
        month_num = DUTCH_MONTHS.get(month_str)
        if month_num:
            try:
                return f"{year}-{month_num:02d}-{int(day):02d}"
            except ValueError:
                pass

    # Pattern 2: Compact form "3/1/65" (from 1965 BUMA sheets)
    m2 = regex.search(
        r"(?:DAG,\s+DATUM[^:]*:\s*|zond\.\s+|maa?nd\.\s+|dins\.\s+|woe?n\.\s+|don\.\s+|vrij\.\s+|zat\.\s+)"
        r"(\d{1,2})/(\d{1,2})/(\d{2})",
        text,
        regex.IGNORECASE,
    )
    if m2:
        day, month, year2d = int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
        year_full = 1900 + year2d if year2d >= 50 else 2000 + year2d
        try:
            return f"{year_full}-{month:02d}-{day:02d}"
        except ValueError:
            pass

    return None


def extract_date_from_filename(filename: str) -> Tuple[Optional[int], Optional[int]]:
    """
    Extract year and month from filename pattern YYYY-MMpage_NNN.md.

    Args:
        filename: Filename to parse

    Returns:
        Tuple of (year, month) or (None, None)
    """
    m = FILENAME_DATE_RE.search(filename)
    if m:
        return int(m.group(1)), int(m.group(2))
    return None, None


def resolve_date(extracted: Optional[str], filename: str) -> Optional[str]:
    """
    Cross-check OCR-extracted date against filename year-month.

    Rules:
    - If filename has no year-month pattern, return extracted as-is
    - If no date was extracted, fall back to YYYY-MM-01 from filename
    - If extracted date's year OR month disagrees with filename,
      the filename wins: keep extracted day but correct year/month
    - If year and month match, return extracted date unchanged

    Args:
        extracted: Date extracted from OCR text (YYYY-MM-DD or None)
        filename: Source filename

    Returns:
        Resolved ISO date string (YYYY-MM-DD) or None
    """
    file_year, file_month = extract_date_from_filename(filename)

    if file_year is None or file_month is None:
        return extracted  # no filename signal — trust OCR

    if not extracted:
        # No date from OCR — use filename year+month, day unknown
        return f"{file_year}-{file_month:02d}-01"

    try:
        d = datetime.date.fromisoformat(extracted)
    except ValueError:
        return f"{file_year}-{file_month:02d}-01"

    if d.year == file_year and d.month == file_month:
        return extracted  # consistent — trust the full date

    # Year or month disagree — filename wins; preserve day if plausible
    day = d.day if 1 <= d.day <= 31 else 1
    try:
        corrected = datetime.date(file_year, file_month, day)
        return corrected.isoformat()
    except ValueError:
        # day out of range for that month (e.g. day=31 in April)
        return f"{file_year}-{file_month:02d}-01"


def extract_date_fuzzy(filename: str, text: str, max_errors: int = 1) -> Tuple[Optional[str], Optional[str]]:
    """
    Extract date using fuzzy regex matching (for extract_page_dates.py style).

    Tries three patterns in order:
    1. Day + fuzzy month name
    2. Numeric DD.MM.YY(YY)
    3. Fuzzy month name + day

    Args:
        filename: Source filename (for year/month context)
        text: Document text to search (typically first ~7 lines)
        max_errors: Maximum fuzzy edit distance (default: 1)

    Returns:
        Tuple of (date_str, method) or (None, None)
        where method is one of: regex_month_name, regex_numeric, regex_month_day
    """
    file_year, file_month = extract_date_from_filename(filename)
    if file_year is None or file_month is None:
        return None, None

    text_lower = text.lower()
    month_alts = "|".join(MONTH_VARIANTS[file_month])

    # Pattern 1: day + fuzzy month name
    pat1 = (r"((?:[1-3i]|)[0-9i])"
            r"(( (" + month_alts + r")){e<=" + str(max_errors) + r"}[^A-Za-z]"
            r"(?!((?:[1-3i]|)[0-9i])th))")
    try:
        hit = regex.search(pat1, text_lower)
        if hit:
            day = int(hit.group(1).replace("i", "1"))
            date_obj = datetime.date(file_year, file_month, day)
            return date_obj.isoformat(), "regex_month_name"
    except (ValueError, TypeError):
        pass

    # Pattern 2: numeric DD.MM.YY(YY)
    pat2 = (r"([1-3]?[0-9])(\.|\/|-)" + str(file_month) +
            r"(\.|\/|-)(19|'|')?" + str(file_year)[2:])
    try:
        hit = regex.search(pat2, text_lower.replace("I", "1"))
        if hit:
            day = int(hit.group(1))
            date_obj = datetime.date(file_year, file_month, day)
            return date_obj.isoformat(), "regex_numeric"
    except (ValueError, TypeError):
        pass

    # Pattern 3: fuzzy month name + day
    pat3 = (r"((?:" + month_alts + r")){e<=" + str(max_errors) + r"}"
            r"[^A-Za-z0-9]*([1-3]?[0-9])")
    try:
        hit = regex.search(pat3, text_lower)
        if hit:
            day = int(hit.group(2))
            date_obj = datetime.date(file_year, file_month, day)
            return date_obj.isoformat(), "regex_month_day"
    except (ValueError, TypeError):
        pass

    return None, None


# ---------------------------------------------------------------------------
# Checkpoint utilities
# ---------------------------------------------------------------------------

def load_checkpoint(checkpoint_file: Path) -> dict:
    """
    Load checkpoint state from JSON file.

    Args:
        checkpoint_file: Path to checkpoint file

    Returns:
        Checkpoint dict (empty if file doesn't exist or is invalid)
    """
    if checkpoint_file.exists():
        try:
            return json.loads(checkpoint_file.read_text())
        except Exception:
            pass
    return {}


def save_checkpoint(checkpoint_file: Path, state: dict) -> None:
    """
    Save checkpoint state to JSON file.

    Args:
        checkpoint_file: Path to checkpoint file
        state: State dict to save
    """
    checkpoint_file.parent.mkdir(parents=True, exist_ok=True)
    checkpoint_file.write_text(json.dumps(state, indent=1, ensure_ascii=False))


def load_checkpoint_set(checkpoint_file: Path) -> set:
    """
    Load checkpoint as a set of processed items (for simple checkpointing).

    Args:
        checkpoint_file: Path to checkpoint file

    Returns:
        Set of processed item keys
    """
    if checkpoint_file.exists():
        try:
            data = json.loads(checkpoint_file.read_text())
            # Handle both list format and dict with "processed" key
            if isinstance(data, list):
                return set(data)
            elif isinstance(data, dict) and "processed" in data:
                processed = data["processed"]
                if isinstance(processed, list):
                    return set(processed)
                elif isinstance(processed, dict):
                    return set(processed.keys())
        except Exception:
            pass
    return set()


def save_checkpoint_set(checkpoint_file: Path, processed: set) -> None:
    """
    Save checkpoint as a sorted list (for simple checkpointing).

    Args:
        checkpoint_file: Path to checkpoint file
        processed: Set of processed item keys
    """
    checkpoint_file.parent.mkdir(parents=True, exist_ok=True)
    checkpoint_file.write_text(json.dumps(sorted(processed)))


# ---------------------------------------------------------------------------
# File utilities
# ---------------------------------------------------------------------------

def clean_markdown_wrapper(text: str, max_lines: int = None) -> str:
    """
    Remove markdown code fence wrappers and empty lines.

    Args:
        text: Raw text content
        max_lines: Maximum number of non-empty lines to keep (None = all)

    Returns:
        Cleaned text
    """
    lines = text.splitlines(True)

    # Remove markdown code fence if present
    if lines and lines[0].strip() == "```markdown":
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]

    # Filter empty lines
    lines = [line for line in lines if line.strip()]

    # Limit to max_lines if specified
    if max_lines is not None:
        lines = lines[:max_lines]

    return "".join(lines)

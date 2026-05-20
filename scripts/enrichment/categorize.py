"""
Standalone classification script extracted from:
  /tmp/rnw_repo/notebooks/categorize.ipynb
  (GitHub: https://github.com/Herbje/RNW)

Adapted to run against:
  /home/melvin/projects/INF-MLLM/Infinity-Parser/output_folders/

Output CSV is written next to this script.

Required packages (see /tmp/rnw_repo/requirements.txt):
  pip install py3langid==0.3.0 tqdm==4.67.1 multiprocess==0.70.19 regex==2026.1.15
"""

import csv

# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------
from pathlib import Path

import multiprocess as mp
import py3langid as langid
import regex
import tqdm
from py3langid.langid import MODEL_FILE, LanguageIdentifier

# ---------------------------------------------------------------------------
# Configuration  -- change these two paths as needed
# ---------------------------------------------------------------------------
PATH_TO_DATA = Path("/home/melvin/projects/wereldomroep/output_folders")
OUTPUT_CSV = Path("/home/melvin/projects/wereldomroep/output_categorize.csv")

CPU_WORKERS = mp.cpu_count() - 1  # number of parallel worker processes

_identifier_subset = None


def _init_worker():
    """
    Initializes the language identifier with a subset of languages for faster detection.
     - Loads the full model from py3langid's pickled file (MODEL_FILE)
     - Restricts to Dutch (nl), English (en), Indonesian (id), Spanish (es)
    """
    global _identifier_subset
    _identifier_subset = LanguageIdentifier.from_pickled_model(MODEL_FILE)
    _identifier_subset.set_languages(["nl", "en", "id", "es"])


def clean_text(text: str) -> str:
    """
    Strips the ```markdown ... ``` fence that Infinity-Parser wraps pages in.
    """
    file_lines = text.splitlines(True)
    if file_lines and file_lines[0] == "```markdown\n":
        file_lines = file_lines[1:]
    if file_lines and file_lines[-1] == "```":
        file_lines = file_lines[:-1]
    return "".join(file_lines)


# ---------------------------------------------------------------------------
# Category determination  (rule-based, regex with fuzzy matching)
# Updated to match RNW-main logic exactly:
#   errors_allowed_s = 2 for short patterns (DRAAIBOEK, Rubriek, etc.)
#   errors_allowed_l = 3 for long patterns (RADIO NEDERLAND WERELDOMROEP, etc.)
# ---------------------------------------------------------------------------
errors_allowed_s = str(2)  # Short patterns
errors_allowed_l = str(3)  # Long patterns

radio_start = regex.compile(
    r"(RADIO NEDERLAND( | - |\n)WERELDOMROEP){e<=" + errors_allowed_l + "}"
)
radio = regex.compile(
    r"(RADIO NEDERLAND( | - |\n)WERELDOMROEP){e<=" + errors_allowed_l + "}"
)
dagrapport = regex.compile(
    r"(DAGRAPPORT((\n|\s)*)?VAN DE OMROEPER|RAPPORT((\n|\s)*)?VAN DE UITZENDING){e<=" + errors_allowed_l + "}"
)
technische_dienst = regex.compile(
    r"(((RADIO NEDERLAND|RADIO NEDERLAND WERELDOMROEP)(\n)*)?DAGRAPPORT STUDIODIENST){e<=" + errors_allowed_l + "}"
)
centraal_draaiboek = regex.compile(
    r"(CENTRAAL DRAAIBOEK){e<=" + errors_allowed_s + "}"
)
draaiboek = regex.compile(r"(DRAAIBOEK){e<=" + errors_allowed_s + "}")
muziek_programma = regex.compile(
    r"(MUZIEK-GRAMMOFOONPLATEN- PROGRAMMA|MUZIEKPROGRAMMA){e<=" + errors_allowed_l + "}"
)
nieuws = regex.compile(
    r"(Nieuws in het |Indonesisch bulletin ){e<=" + errors_allowed_s + "}", flags=regex.IGNORECASE
)
rubriek = regex.compile(
    r"(Rubriek:){e<=" + errors_allowed_s + "}", flags=regex.IGNORECASE
)


def get_category(text: str) -> str:
    """
    Determines the category of a given text based on regex patterns with fuzzy matching.
    Updated to match RNW-main logic exactly.

    The categories are (in priority order):
    - "centraal_draaiboek": if it contains a centraal draaiboek pattern (NO radio_start required!)
    - "draaiboek": if it contains a radio start and a draaiboek pattern
    - "dagrapport": if it contains a dagrapport pattern, or if it matches the technische dienst pattern
    - "muziek_programma": if it contains a muziek programma pattern and a radio pattern
    - "nieuws": if it contains a nieuws pattern
    - "rubriek": if it contains a rubriek pattern
    - "undefined": if it does not match any of the above patterns

    Returns the category as a string.
    """
    # IMPORTANT: centraal_draaiboek is checked FIRST and does NOT require radio_start!
    if bool(centraal_draaiboek.search(text)):
        return "centraal_draaiboek"
    elif bool(radio_start.match(text)) and bool(draaiboek.search(text)):
        return "draaiboek"
    elif bool(dagrapport.search(text)) or bool(technische_dienst.match(text)):
        return "dagrapport"
    elif bool(muziek_programma.match(text)) and bool(radio.search(text)):
        return "muziek_programma"
    elif bool(nieuws.match(text)):
        return "nieuws"
    elif bool(rubriek.match(text)):
        return "rubriek"
    else:
        return "undefined"


# ---------------------------------------------------------------------------
# Language detection
# get_language_from_all  : picks from all ~97 languages in the py3langid model
# get_language_subset    : restricts to Dutch / English / Indonesian / Spanish
# Both return ISO 639-1 codes (e.g. 'nl', 'en', 'id', 'es')
# ---------------------------------------------------------------------------
def get_language_from_all(text: str) -> str:
    """
    Detects the language of the given text using the full py3langid model.
    Returns the ISO 639-1 language code (e.g. 'nl', 'en', 'id', 'es').
    """
    return langid.classify(text)[0]


def get_language_subset(text: str) -> str:
    """
    Detects the language of the given text using a subset of languages (Dutch, English, Indonesian, Spanish) for faster detection.
    Returns the ISO 639-1 language code (e.g. 'nl', 'en', 'id', 'es').
    """
    return _identifier_subset.classify(text)[0]


def process_file(file_path: Path):
    """
    Reads the file, cleans the text, determines the category and languages, and returns the results as a tuple.
     - file_path: Path to the markdown file to process
     - Returns: (filename, category, language from full model, language from subset model)
     - The text is cleaned by removing the ```markdown ... ``` fence if present.
     - The category is determined using the get_category function with regex patterns.
     - The languages are detected using both the full py3langid model and the subset model for comparison.
     - The filename is extracted from the file path for easier identification in the output CSV.
     - Errors in reading the file are handled by replacing problematic characters with a placeholder.
     - This function is designed to be called in parallel across multiple files using multiprocessing.

    """
    with open(file_path, "r", encoding="utf-8", errors="replace") as fh:
        file_text = clean_text(fh.read())
    return (
        file_path.name,
        get_category(file_text),
        get_language_from_all(file_text),
        get_language_subset(file_text),
    )


def main():
    md_files = list(PATH_TO_DATA.rglob("*.md"))
    print(f"Found {len(md_files)} markdown files in {PATH_TO_DATA}")
    print(f"Using {CPU_WORKERS} worker processes")
    print(f"Output will be written to {OUTPUT_CSV}")

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as csv_file:
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(
            ["filename", "category", "language (all)", "language (subset)"]
        )

        with mp.Pool(CPU_WORKERS, initializer=_init_worker) as pool:
            for result in tqdm.tqdm(
                pool.imap_unordered(process_file, md_files, chunksize=64),
                total=len(md_files),
                desc="Classifying",
            ):
                csv_writer.writerow(result)

    print(f"Done. Results saved to {OUTPUT_CSV}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Extract music references from Radio Nederland broadcast logs.

Scans markdown files in output_folders/ for MUZIEKPROGRAMMA sections and
uses the SURF LLM (text-only) to extract structured music metadata.

Usage:
    python extraction/extract_music_references.py [--input OUTPUT_FOLDERS] [--output results.jsonl]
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

import regex  # fuzzy regex — pip install regex

# Allow importing from project root
sys.path.insert(0, str(Path(__file__).parent.parent))
from extraction.unified_api_client import UnifiedAPIClient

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

# Fuzzy regex that matches all known variants of a music-programme section header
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

# Regex that identifies a dagrapport / rapport van de uitzending document
DAGRAPPORT_RE = regex.compile(
    r"(RAPPORT\s+VAN\s+DE\s+UITZENDING|DAGRAPPORT\s+VAN\s+DE\s+OMROEPER){e<=2}",
    regex.IGNORECASE,
)

# Regex that identifies a centraal draaiboek broadcast script
CENTRAAL_DRAAIBOEK_RE = regex.compile(
    r"(CENTRAAL\s+DRAAIBOEK){e<=2}",
    regex.IGNORECASE,
)

# Signal that a dagrapport page likely contains music (catalog numbers / W.O. codes)
DAGRAPPORT_MUSIC_RE = regex.compile(
    r"W\.O\.\s*\d+|(?:HMV|Decca|Odeon|Philips|Phil\.|Columbia|Col\.|Parlophone|Parl\.|Capitol|Cap\.|"
    r"Brunswick|Mercury|Polydor|Pathé|Pathe|MGM|RCA|Victor|London|Lond\.|Oriole|Telefunken|"
    r"Continental|Coral|Fontana|Irama|Cupol)\b",
    regex.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Few-shot prompt
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """\
You are a structured data extractor for historical Dutch radio broadcast logs.
Your task is to extract music references from a broadcast log snippet and return
a JSON array of music entries. Only output valid JSON — no markdown, no prose.

Each entry must follow this schema (use null for unknown fields):
{
  "title": "<SONG TITLE in caps as written>",
  "composers": ["<composer name>"] or null,
  "artists": ["<performer / orchestra name>"],
  "label": "<record label, e.g. HMV, Odeon, Philips, Decca>",
  "catalog_number": "<label catalog number, e.g. OF 5251 or Phil 422 124 PE>",
  "wo_number": "<internal W.O. / archive number, e.g. W.O.7223 or No: 10269>",
  "broadcast_time": "<HH:MM as found in the log, or null>"
}

Rules:
- One object per song/track. If a block has a title + numbered sub-tracks, emit
  one object per sub-track.
- The title field must capture the full title (including subtitles in parentheses).
- If a field is genuinely absent, set it to null.
- Do NOT invent data.
- If the snippet contains NO music references (e.g., only prose text mentioning
  a program name), return an empty JSON array: []
"""

# Three few-shot examples drawn from real log formats
FEW_SHOT_EXAMPLES = [
    {
        "input": """\
DAG EN DATUM: Woensdag, 1 Maart 1950
| 14.27 | Kamaroedin | MUZIEK-PROGRAMMA |
|  |  | VALSE INGENIA |
|  |  | J.Elders |
|  |  | Orkest olv. G.van Helvoirt |
|  |  | E.O. 1403 |
|  |  | RED SAILS IN THE SUNSET |
|  |  | J.Kennedy |
|  |  | Orkest olv. G.Helvoirt |
|  |  | E.O. 1403 |
""",
        "output": json.dumps([
            {
                "title": "VALSE INGENIA",
                "composers": ["J.Elders"],
                "artists": ["Orkest olv. G.van Helvoirt"],
                "label": "E.O.",
                "catalog_number": "E.O. 1403",
                "wo_number": None,
                "broadcast_time": "14:27",
            },
            {
                "title": "RED SAILS IN THE SUNSET",
                "composers": ["J.Kennedy"],
                "artists": ["Orkest olv. G.Helvoirt"],
                "label": "E.O.",
                "catalog_number": "E.O. 1403",
                "wo_number": None,
                "broadcast_time": "14:27",
            },
        ], indent=2),
    },
    {
        "input": """\
DAG EN DATUM: Maandag 1 september 1958
| 13,39'30" | Harm. | MUZIEKPROGRAMMA. Pia Beck Trio. |
| 3'08" |  | 1. Get Happy(Arlen/Koehler) | W.O.7223 Phil422 121PE |
| 2'44" |  | 2. Congratulations to someone(Alfred/Frisch) | W.O.7458 Phil 422 124 PE |
| 3'31" |  | 3. A tisket a tasket(Feldman/Fitzgerald) | W.O.7458 Phil 422 124 PE |
""",
        "output": json.dumps([
            {
                "title": "GET HAPPY",
                "composers": ["Arlen", "Koehler"],
                "artists": ["Pia Beck Trio"],
                "label": "Philips",
                "catalog_number": "Phil422 121PE",
                "wo_number": "W.O.7223",
                "broadcast_time": "13:39",
            },
            {
                "title": "CONGRATULATIONS TO SOMEONE",
                "composers": ["Alfred", "Frisch"],
                "artists": ["Pia Beck Trio"],
                "label": "Philips",
                "catalog_number": "Phil 422 124 PE",
                "wo_number": "W.O.7458",
                "broadcast_time": "13:39",
            },
            {
                "title": "A TISKET A TASKET",
                "composers": ["Feldman", "Fitzgerald"],
                "artists": ["Pia Beck Trio"],
                "label": "Philips",
                "catalog_number": "Phil 422 124 PE",
                "wo_number": "W.O.7458",
                "broadcast_time": "13:39",
            },
        ], indent=2),
    },
    {
        "input": """\
DAG EN DATUM: Zaterdag 1 November 1958
| 13.21. | Pasarib. | M A N A - S U K A . |
|  | 0'30" | Tune Anchors aweigh(Zimmerman/Savino. Phil Green en zijn orkest | W.O.4083 Odeon. 279.574. |
|  | 2'36" | 2.Wilde Rozen(Kears/Haag/Erich) Max v.Praag+Accordeola olv.J.Gorissen) | W.O. 7978 Lond.RE-D.1063. |
|  | 2'40" | 3.WE WILL MAKE LOVE(Hulme) Russ Hamilton+ork.olv.Johnny Gregory | U 45-3042. Oriole 45-1359. |
""",
        "output": json.dumps([
            {
                "title": "ANCHORS AWEIGH",
                "composers": ["Zimmerman", "Savino"],
                "artists": ["Phil Green en zijn orkest"],
                "label": "Odeon",
                "catalog_number": "Odeon 279.574",
                "wo_number": "W.O.4083",
                "broadcast_time": "13:21",
                "duration": "0'30\"",
            },
            {
                "title": "WILDE ROZEN",
                "composers": ["Kears", "Haag", "Erich"],
                "artists": ["Max v.Praag", "Accordeola olv.J.Gorissen"],
                "label": "London",
                "catalog_number": "Lond.RE-D.1063",
                "wo_number": "W.O.7978",
                "broadcast_time": "13:21",
                "duration": "2'36\"",
            },
            {
                "title": "WE WILL MAKE LOVE",
                "composers": ["Hulme"],
                "artists": ["Russ Hamilton", "ork.olv.Johnny Gregory"],
                "label": "Oriole",
                "catalog_number": "Oriole 45-1359",
                "wo_number": "U 45-3042",
                "broadcast_time": "13:21",
                "duration": "2'40\"",
            },
        ], indent=2),
    },
]


def build_prompt(log_text: str) -> str:
    """Build a few-shot extraction prompt from the log snippet."""
    parts = []
    for ex in FEW_SHOT_EXAMPLES:
        parts.append(f"LOG SNIPPET:\n{ex['input']}\nEXTRACTED JSON:\n{ex['output']}\n")
    parts.append(f"LOG SNIPPET:\n{log_text}\nEXTRACTED JSON:")
    return "\n---\n".join(parts)


# ---------------------------------------------------------------------------
# Dagrapport prompt — different document structure, music is inline in a
# schedule table mixed with non-music rows (news, speeches, etc.)
# ---------------------------------------------------------------------------
DAGRAPPORT_SYSTEM_PROMPT = """\
You are a structured data extractor for historical Dutch radio broadcast logs.
You will receive a full broadcast schedule table (DAGRAPPORT or RAPPORT VAN DE UITZENDING).
Music references appear inline in the AARD VAN HET PROGRAMMA or AANTEKENINGEN columns,
mixed with non-music rows like news bulletins, speeches, and station IDs.

Extract ONLY rows that contain music: songs, instrumental pieces, record plays.
Ignore rows that are purely speech, news, station IDs, or technical notes unless
they also reference a record/catalog number.

Return a JSON array. Each entry must follow this schema (use null for unknown fields):
{
  "title": "<SONG TITLE in caps as written>",
  "composers": ["<composer name>"] or null,
  "artists": ["<performer / orchestra name>"],
  "label": "<record label, e.g. HMV, Odeon, Philips, Decca>",
  "catalog_number": "<label catalog number, e.g. HMV B.9714 or Decca M 32407>",
  "wo_number": "<internal W.O. / archive number, e.g. W.O.5555 or No: 10269>",
  "broadcast_time": "<HH:MM as found in the log, or null>",
  "programme_section": "<section name from the log, e.g. MUZIKAAL INTERMEZZO, NIEUWS VAN DE PLATENMARKT, MUZIKAAL PROGRAMMA>"
}

Rules:
- One object per song/track.
- The title field must capture the full title (including subtitles in parentheses).
- programme_section is the Dutch section label on the same row or the nearest preceding
  row that names the programme block (e.g. "MUZIKAAL INTERMEZZO", "NIEUWS VAN DE PLATENMARKT").
  Use null if no section label is visible.
- If a field is genuinely absent, set it to null.
- Do NOT invent data.
- If the table contains NO music references, return an empty JSON array: []
Only output valid JSON — no markdown, no prose.
"""

DAGRAPPORT_FEW_SHOT_EXAMPLES = [
    {
        "input": """\
DAG EN DATUM: Woensdag 1 Oktober 1958
| VAN | TOT | OMR. | AARD VAN HET PROGRAMMA | AANTEKENINGEN |
| 13.00 | Usman | NIEUWSBULLETIN. |  |
| 13.09'30" | Usman | MUZIKALE INTERMEZZO. |  |
|  | 2'43" | None but the weary heart (P.Tchaikovsky) Cosmopolitainork. olv. Jos Cleber. | W.O.5555 Phil.P 10055R |
| 13.12 | Tich | BUITENLANDS OVERZICHT. Tekst van B.Fris. |  |
| 13.23'15" | Usman | MUZIKALE INTERMEZZO. |  |
|  | 3'02" | Gold en Violins. (Twomey/Wise/Weisman) Cosmopolitainork. olv. Jos Cleber. | W.O.5555 Phil.P 10055R. |
| 13.37. | Pasariboe | NIEUWS VAN DE PLATENMARKT. |  |
|  | 1'57" | 1. Choo buy song. (Roberts) The Tannar Sisters+ritm. begel. | U 43382 HMV B 10390 |
|  | 2'20" | 2. Look at the stars (Gathers) The Bobbettes | Lond.L664. |
""",
        "output": json.dumps([
            {
                "title": "NONE BUT THE WEARY HEART",
                "composers": ["P.Tchaikovsky"],
                "artists": ["Cosmopolitainork. olv. Jos Cleber"],
                "label": "Philips",
                "catalog_number": "Phil.P 10055R",
                "wo_number": "W.O.5555",
                "broadcast_time": "13:09",
                "programme_section": "MUZIKALE INTERMEZZO",
            },
            {
                "title": "GOLD EN VIOLINS",
                "composers": ["Twomey", "Wise", "Weisman"],
                "artists": ["Cosmopolitainork. olv. Jos Cleber"],
                "label": "Philips",
                "catalog_number": "Phil.P 10055R",
                "wo_number": "W.O.5555",
                "broadcast_time": "13:23",
                "programme_section": "MUZIKALE INTERMEZZO",
            },
            {
                "title": "CHOO BUY SONG",
                "composers": ["Roberts"],
                "artists": ["The Tannar Sisters"],
                "label": "HMV",
                "catalog_number": "HMV B 10390",
                "wo_number": "U 43382",
                "broadcast_time": "13:37",
                "programme_section": "NIEUWS VAN DE PLATENMARKT",
            },
            {
                "title": "LOOK AT THE STARS",
                "composers": ["Gathers"],
                "artists": ["The Bobbettes"],
                "label": "London",
                "catalog_number": "Lond.L664",
                "wo_number": None,
                "broadcast_time": "13:37",
                "programme_section": "NIEUWS VAN DE PLATENMARKT",
            },
        ], indent=2),
    },
    {
        "input": """\
DAG EN DATUM: Woensdag, 4 Januari 1950
| VAN | TOT | OMR. | AARD VAN HET PROGRAMMA | AANTEKENINGEN |
| 14.00 | Sjamsul | Opening, Programma-melding |  | Begin-tune |
| 14.02 | Dadang | NIEUWS |  |  |
| 14.09½ | Sjamsul | Muzikaal intermezzo | PUT'EM IN A BOX... (Styne Cahn) Danny Kaye and The Andrews Sisters. | DECCA L 4837, M 32648 (Disc. No 21246) |
| 14.11½ | Pasariboe | WIST U DAT.....? | HILLBILLY CITY (West-Benedict-Sanders) Ernie Benedict and his Range Riders | CONTINENTAL C 8034-b (uc 3747). (Disc. No 21336) |
| 14.28½ | Pasariboe | MUZIKAAL PROGRAMMA | SUNRISE SERENAD (F.Carle); Bob Laine (piano) | CUPOL, 797, 4019 (Disc. No 20057) |
|  |  |  | FAR AWAY PLACES (Whitney-Kramer) Dinah Shore (zang) | COLUMBIA D.B. 2494 (Disc. No 20728) |
""",
        "output": json.dumps([
            {
                "title": "PUT'EM IN A BOX",
                "composers": ["Styne", "Cahn"],
                "artists": ["Danny Kaye", "The Andrews Sisters"],
                "label": "Decca",
                "catalog_number": "DECCA M 32648",
                "wo_number": "Disc. No 21246",
                "broadcast_time": "14:09",
                "programme_section": "Muzikaal intermezzo",
            },
            {
                "title": "HILLBILLY CITY",
                "composers": ["West", "Benedict", "Sanders"],
                "artists": ["Ernie Benedict and his Range Riders"],
                "label": "Continental",
                "catalog_number": "CONTINENTAL C 8034-b",
                "wo_number": "Disc. No 21336",
                "broadcast_time": "14:11",
                "programme_section": "WIST U DAT",
            },
            {
                "title": "SUNRISE SERENAD",
                "composers": ["F.Carle"],
                "artists": ["Bob Laine"],
                "label": "Cupol",
                "catalog_number": "CUPOL 797, 4019",
                "wo_number": "Disc. No 20057",
                "broadcast_time": "14:28",
                "programme_section": "MUZIKAAL PROGRAMMA",
            },
            {
                "title": "FAR AWAY PLACES",
                "composers": ["Whitney", "Kramer"],
                "artists": ["Dinah Shore"],
                "label": "Columbia",
                "catalog_number": "COLUMBIA D.B. 2494",
                "wo_number": "Disc. No 20728",
                "broadcast_time": "14:28",
                "programme_section": "MUZIKAAL PROGRAMMA",
            },
        ], indent=2),
    },
]


def build_dagrapport_prompt(log_text: str) -> str:
    """Build a few-shot extraction prompt for dagrapport pages."""
    parts = []
    for ex in DAGRAPPORT_FEW_SHOT_EXAMPLES:
        parts.append(f"LOG SNIPPET:\n{ex['input']}\nEXTRACTED JSON:\n{ex['output']}\n")
    parts.append(f"LOG SNIPPET:\n{log_text}\nEXTRACTED JSON:")
    return "\n---\n".join(parts)


# ---------------------------------------------------------------------------
# Centraal draaiboek prompt — broadcast rundown with music cues in table
# ---------------------------------------------------------------------------
CENTRAAL_DRAAIBOEK_SYSTEM_PROMPT = """\
You are a structured data extractor for historical Dutch radio broadcast logs.
You will receive a centraal draaiboek (broadcast rundown script) table with columns:
- PLAAT-AANDUIDING: record catalog numbers (e.g., "4650 kant 1", "5183 kant 1 & 2")
- PROGRAMMA-ONDERDEEL EN/OF SPREKER: program section or speaker name
- TEKST: contains song titles, artists, composers, or other content

Music references are embedded in the broadcast schedule alongside announcements,
news segments, and other non-music content. Extract ONLY rows that contain music:
songs, instrumental pieces, or record plays.

Ignore rows that are purely:
- Announcements (e.g., "announcement of the program")
- News bulletins (e.g., "NEWS")
- Station calls or back announcements
- Tune indicators without actual song information

Return a JSON array. Each entry must follow this schema (use null for unknown fields):
{
  "title": "<SONG TITLE in caps as written>",
  "composers": ["<composer name>"] or null,
  "artists": ["<performer / orchestra name>"],
  "label": "<record label, extracted from catalog number format>",
  "catalog_number": "<catalog number from PLAAT-AANDUIDING column>",
  "wo_number": "<W.O. or archive number if present>",
  "broadcast_time": null,
  "programme_section": "<value from PROGRAMMA-ONDERDEEL column>"
}

Rules:
- One object per song/track.
- Extract title and artist from the TEKST column (format: "TITLE - Artist")
- Extract catalog_number from PLAAT-AANDUIDING (e.g., "4650 kant 1" or "H (aank. 5183 kant 1 & 2)")
- Infer label from catalog patterns (e.g., numbers suggest archive system; "HMV", "Philips" may appear)
- If a field is genuinely absent, set it to null.
- Do NOT invent data.
- If the table contains NO music references, return an empty JSON array: []

Only output valid JSON — no markdown, no prose.
"""

CENTRAAL_DRAAIBOEK_FEW_SHOT_EXAMPLES = [
    {
        "input": """\
CENTRAAL DRAAIBOEK
ARABIC PROGRAM WEDNES 8 JUNE 19 55.
| PLAAT-AANDUIDING TUNE | PROGRAMMA-ONDERDEEL EN/OF SPREKER | TEKST |
| TUNE | KOP. OMAR ALY OPENING. |  |
| eo | 58.485 kant 1 a | STAART TUNE,announcement of the program ( Youssef ) station call,announcement : |
| | OMAR ALY | INTERNATIONAL NEWS. |
| eo | 58.485 kant 1 b & 2a | back announcement,station call,mx actuality : Holland Hostess (Tawfiq ) |
| H ( aank. | 4650 kant 1 1 w e g ) | ANWAR EL-MEDINAT - 'Attiyah Shararah |
| eo | 58.485 kant 2 b | announcement : |
| onmiddellijk aansluiten |  | LATOULLI OUL OULLEK - Abdel Wahhab Agumi |
| H | 4301 kant 2 |  |
| eo | 58.485 kant 2 c | back announcement,station call,announcement : |
| eo | 57.132 kant 1 - 3 | TOOLS FOR INDUSTRY ( Kummel ) Omar Aly. |
| H ( aank. | 4648 kant 1 & 2 1 w e g ) | WAHID ITHNAYN - Shadiyak |
| H ( aank. | 2497 kant 2 w e g ) | YAHUN 'ALEIK - Fari' el-Atrash |
| eo | 58.485 kant 2 f | back announcement,station call,close down,tune |
""",
        "output": json.dumps([
            {
                "title": "ANWAR EL-MEDINAT",
                "composers": None,
                "artists": ["'Attiyah Shararah"],
                "label": None,
                "catalog_number": "4650 kant 1",
                "wo_number": None,
                "broadcast_time": None,
                "programme_section": None,
            },
            {
                "title": "LATOULLI OUL OULLEK",
                "composers": None,
                "artists": ["Abdel Wahhab Agumi"],
                "label": None,
                "catalog_number": "4301 kant 2",
                "wo_number": None,
                "broadcast_time": None,
                "programme_section": None,
            },
            {
                "title": "WAHID ITHNAYN",
                "composers": None,
                "artists": ["Shadiyak"],
                "label": None,
                "catalog_number": "4648 kant 1 & 2",
                "wo_number": None,
                "broadcast_time": None,
                "programme_section": None,
            },
            {
                "title": "YAHUN 'ALEIK",
                "composers": None,
                "artists": ["Fari' el-Atrash"],
                "label": None,
                "catalog_number": "2497 kant 2",
                "wo_number": None,
                "broadcast_time": None,
                "programme_section": None,
            },
        ], indent=2),
    },
    {
        "input": """\
CENTRAAL DRAAIBOEK
ARABIC PROGRAM DAG TUES 19 14 JUNE 55.
| PLAAT-AANDUIDING TUNE | PROGRAMMA-ONDERDEEL EN/OF SPREKER | TEKST |
| TUNE | KOP. TAWFIQ OPENING. | STAART TUNE ,announcement of the program ( Hashem ) station call,announcement : NEWS . |
| eo | 58.671 kant 1 a | back announcement,station call,announcement : |
| | TAWFIQ | |
| eo | 58.671 kant 1 b | |
| H ( aank. | 5038 kant 1 & 2 1 weg ) | BASSAT LI FI AWWAL YAWM ± Muhamme² Fawzi |
| eo | 58.671 kant 1 c | back announcement,station call,announcement : |
| eo | 58.669 kant 1 - 4 | YOUTHPROGRAM (containing : The Jeep an' the two Montfoort Boys. an unlucky scorer in the footballgames last Sun'ay. Police in the E 55 ( &heir ability in han'ling Motor-cycles ( Reportage Hr, Hashem ) Music : 'Faria el-Atmash i Raqsat Kahramana 3'. Woo² and its Uses - Dr. Van Rijsinge the program is presented by Hashem. |
| eo | 58.671 kant 1 a | back announcement,station call,announcement : |
| H ( aank. | 5133 kant 1 & 2 1 weg ) | WADDI EL-AMAL - tagrid el-Saghira |
| eo | 58.671 kant 1 e | back announcement,station call,close down,tune. |
""",
        "output": json.dumps([
            {
                "title": "BASSAT LI FI AWWAL YAWM",
                "composers": None,
                "artists": ["Muhamme² Fawzi"],
                "label": None,
                "catalog_number": "5038 kant 1 & 2",
                "wo_number": None,
                "broadcast_time": None,
                "programme_section": None,
            },
            {
                "title": "WADDI EL-AMAL",
                "composers": None,
                "artists": ["tagrid el-Saghira"],
                "label": None,
                "catalog_number": "5133 kant 1 & 2",
                "wo_number": None,
                "broadcast_time": None,
                "programme_section": None,
            },
        ], indent=2),
    },
]


def build_centraal_draaiboek_prompt(log_text: str) -> str:
    """Build a few-shot extraction prompt for centraal draaiboek pages."""
    parts = []
    for ex in CENTRAAL_DRAAIBOEK_FEW_SHOT_EXAMPLES:
        parts.append(f"LOG SNIPPET:\n{ex['input']}\nEXTRACTED JSON:\n{ex['output']}\n")
    parts.append(f"LOG SNIPPET:\n{log_text}\nEXTRACTED JSON:")
    return "\n---\n".join(parts)


# ---------------------------------------------------------------------------
# Document parsing helpers
# ---------------------------------------------------------------------------

def extract_date(text: str) -> Optional[str]:
    """
    Try to extract the broadcast date from the document header.
    Returns ISO date string (YYYY-MM-DD) or None.
    """
    # Dutch month names → month numbers
    DUTCH_MONTHS = {
        "januari": 1, "februari": 2, "maart": 3, "april": 4,
        "mei": 5, "juni": 6, "juli": 7, "augustus": 8,
        "september": 9, "oktober": 10, "november": 11, "december": 12,
    }
    # Pattern: "DAG EN DATUM: Woensdag, 1 Maart 1950"
    m = regex.search(
        r"DAG\s+EN\s+DATUM[:\s]+(?:\w+[,.]?\s*)?(\d{1,2})\s+(\w+)\s+(\d{4})",
        text,
        regex.IGNORECASE,
    )
    if m:
        day, month_str, year = m.group(1), m.group(2).lower(), m.group(3)
        month_num = DUTCH_MONTHS.get(month_str)
        if month_num:
            return f"{year}-{month_num:02d}-{int(day):02d}"
    # Compact form: "3/1/65" from the 1965 BUMA sheets
    m2 = regex.search(
        r"(?:DAG,\s+DATUM[^:]*:\s*|zond\.\s+|maa?nd\.\s+|dins\.\s+|woe?n\.\s+|don\.\s+|vrij\.\s+|zat\.\s+)"
        r"(\d{1,2})/(\d{1,2})/(\d{2})",
        text,
        regex.IGNORECASE,
    )
    if m2:
        day, month, year2d = int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
        year_full = 1900 + year2d if year2d >= 50 else 2000 + year2d
        return f"{year_full}-{month:02d}-{day:02d}"
    return None


_FILENAME_DATE_RE = regex.compile(r"(\d{4})-(\d{2})page_")


def resolve_date(extracted: Optional[str], filename: str) -> Optional[str]:
    """
    Cross-check the OCR-extracted date against the year-month encoded in the
    filename (pattern: YYYY-MMpage_NNN.md).

    Rules:
    - If the filename has no year-month pattern, return extracted as-is.
    - If no date was extracted, fall back to YYYY-MM-01 from the filename.
    - If the extracted date's year OR month disagrees with the filename,
      the filename wins: keep the extracted day but correct year and month,
      or fall back to YYYY-MM-01 if no day is available.
    - If year and month match, return the extracted date unchanged.
    """
    m = _FILENAME_DATE_RE.search(filename)
    if not m:
        return extracted  # no filename signal — trust OCR

    file_year, file_month = int(m.group(1)), int(m.group(2))

    if not extracted:
        # No date from OCR — use filename year+month, day unknown
        return f"{file_year}-{file_month:02d}-01"

    try:
        import datetime
        d = datetime.date.fromisoformat(extracted)
    except ValueError:
        return f"{file_year}-{file_month:02d}-01"

    if d.year == file_year and d.month == file_month:
        return extracted  # consistent — trust the full date

    # Year or month disagree — filename wins; preserve day if it looks plausible
    day = d.day if 1 <= d.day <= 31 else 1
    try:
        corrected = datetime.date(file_year, file_month, day)
        return corrected.isoformat()
    except ValueError:
        # day out of range for that month (e.g. day=31 in April)
        return f"{file_year}-{file_month:02d}-01"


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


def detect_doc_type(text: str) -> str:
    """
    Return 'dagrapport', 'centraal_draaiboek', or 'muziekprogramma'.
    """
    if DAGRAPPORT_RE.search(text):
        return "dagrapport"
    elif CENTRAAL_DRAAIBOEK_RE.search(text):
        return "centraal_draaiboek"
    return "muziekprogramma"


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


def find_music_files(input_dir: Path) -> list[Path]:
    """
    Return all markdown files that likely contain music references.
    Covers:
      - Dedicated muziekprogramma pages (MUZIEKPROGRAMMA header present)
      - Dagrapport pages (DAGRAPPORT / RAPPORT VAN DE UITZENDING) with music
      - Centraal draaiboek pages (CENTRAAL DRAAIBOEK) with music
    """
    candidates = []
    md_files = sorted(input_dir.rglob("*.md"))
    logger.info(f"Scanning {len(md_files)} markdown files for music content …")
    for f in md_files:
        try:
            content = f.read_text(encoding="utf-8", errors="replace")
            is_muziek = MUZIEK_PROGRAMMA_RE.search(content)
            is_dagrapport_with_music = (
                DAGRAPPORT_RE.search(content) and DAGRAPPORT_MUSIC_RE.search(content)
            )
            is_centraal_draaiboek = CENTRAAL_DRAAIBOEK_RE.search(content)

            if is_muziek or is_dagrapport_with_music or is_centraal_draaiboek:
                candidates.append(f)
        except Exception as e:
            logger.warning(f"Could not read {f}: {e}")
    logger.info(f"Found {len(candidates)} files with music content.")
    return candidates


# ---------------------------------------------------------------------------
# LLM extraction
# ---------------------------------------------------------------------------

async def call_llm(
    client: UnifiedAPIClient,
    prompt: str,
    system_prompt: str = SYSTEM_PROMPT,
) -> Optional[str]:
    """Call the SURF LLM with a text-only prompt and return the raw response."""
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
# Checkpoint helpers
# ---------------------------------------------------------------------------

def load_checkpoint(checkpoint_file: Path) -> set[str]:
    if checkpoint_file.exists():
        try:
            return set(json.loads(checkpoint_file.read_text()))
        except Exception:
            pass
    return set()


def save_checkpoint(checkpoint_file: Path, processed: set[str]) -> None:
    checkpoint_file.write_text(json.dumps(sorted(processed)))


# ---------------------------------------------------------------------------
# Main processing loop
# ---------------------------------------------------------------------------

async def process_file(
    file: Path,
    client: UnifiedAPIClient,
    results_file: Path,
    semaphore: asyncio.Semaphore,
) -> list[dict]:
    """Process a single markdown file and return extracted music entries."""
    async with semaphore:
        content = file.read_text(encoding="utf-8", errors="replace")
        date = resolve_date(extract_date(content), file.name)
        doc_type = detect_doc_type(content)

        if doc_type == "dagrapport":
            table = extract_dagrapport_table(content)
            if not table:
                logger.debug(f"{file.name}: dagrapport but no schedule table found.")
                return []
            date_line = f"DAG EN DATUM (parsed): {date}\n" if date else ""
            prompt = build_dagrapport_prompt(date_line + table)
            raw = await call_llm(client, prompt, system_prompt=DAGRAPPORT_SYSTEM_PROMPT)

        elif doc_type == "centraal_draaiboek":
            table = extract_centraal_draaiboek_table(content)
            if not table:
                logger.debug(f"{file.name}: centraal_draaiboek but no schedule table found.")
                return []
            date_line = f"DAG EN DATUM (parsed): {date}\n" if date else ""
            prompt = build_centraal_draaiboek_prompt(date_line + table)
            raw = await call_llm(client, prompt, system_prompt=CENTRAAL_DRAAIBOEK_SYSTEM_PROMPT)

        else:  # muziekprogramma
            sections = extract_music_sections(content)
            if not sections:
                logger.debug(f"{file.name}: regex matched but no sections extracted.")
                return []
            date_line = f"DAG EN DATUM (parsed): {date}\n" if date else ""
            combined_text = date_line + "\n\n---\n\n".join(sections)
            prompt = build_prompt(combined_text)
            raw = await call_llm(client, prompt)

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
) -> None:
    client = UnifiedAPIClient(provider=provider)
    logger.info(f"Using provider={client.provider}, model={client.model}")

    music_files = find_music_files(input_dir)
    processed = load_checkpoint(checkpoint_file)

    # Skip already-processed files
    todo = [f for f in music_files if f.name not in processed]
    logger.info(f"{len(todo)} files to process ({len(processed)} already done).")

    if not todo:
        logger.info("Nothing to do.")
        return

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    total_entries = 0

    for file in todo:
        entries = await process_file(file, client, results_file, semaphore)
        total_entries += len(entries)
        processed.add(file.name)
        save_checkpoint(checkpoint_file, processed)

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
        )
    )


if __name__ == "__main__":
    main()

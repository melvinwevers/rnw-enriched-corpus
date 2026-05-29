#!/usr/bin/env python3
"""
Prompts and few-shot examples for extracting music references from
DAGRAPPORT / RAPPORT VAN DE UITZENDING broadcast schedule tables.

Used for daily broadcast reports where music appears inline with
news, speeches, and other non-music content.
"""

import json

SYSTEM_PROMPT = """\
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

FEW_SHOT_EXAMPLES = [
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


def build_prompt(log_text: str) -> str:
    """Build a few-shot extraction prompt for dagrapport pages."""
    parts = []
    for ex in FEW_SHOT_EXAMPLES:
        parts.append(f"LOG SNIPPET:\n{ex['input']}\nEXTRACTED JSON:\n{ex['output']}\n")
    parts.append(f"LOG SNIPPET:\n{log_text}\nEXTRACTED JSON:")
    return "\n---\n".join(parts)

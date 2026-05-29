#!/usr/bin/env python3
"""
Prompts and few-shot examples for extracting music references from
CENTRAAL DRAAIBOEK broadcast rundown scripts.

Used for centraal draaiboek pages with PLAAT-AANDUIDING / PROGRAMMA-ONDERDEEL
table structure.
"""

import json

SYSTEM_PROMPT = """\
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

FEW_SHOT_EXAMPLES = [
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


def build_prompt(log_text: str) -> str:
    """Build a few-shot extraction prompt for centraal draaiboek pages."""
    parts = []
    for ex in FEW_SHOT_EXAMPLES:
        parts.append(f"LOG SNIPPET:\n{ex['input']}\nEXTRACTED JSON:\n{ex['output']}\n")
    parts.append(f"LOG SNIPPET:\n{log_text}\nEXTRACTED JSON:")
    return "\n---\n".join(parts)

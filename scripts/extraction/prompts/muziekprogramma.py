#!/usr/bin/env python3
"""
Prompts and few-shot examples for extracting music references from
MUZIEKPROGRAMMA sections in Radio Nederland broadcast logs.

Used for dedicated music programme pages with structured table format.
"""

import json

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

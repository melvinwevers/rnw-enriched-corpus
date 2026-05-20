#!/usr/bin/env python3
"""
Enrich extracted music references with Discogs metadata.

Reads music_references.jsonl, queries the Discogs search API for each entry,
scores candidates with rapidfuzz, and writes an enriched JSONL alongside the original.

Matching strategy per entry:
  1. If label is RNW-internal (Eigen Opname etc.) → skip to title+artist search
  2. If catalog number present → search by catno + normalized label
  3. Fallback → search by title + first artist
  4. Score all candidates, accept best if score >= threshold

Usage:
    python extraction/discogs_enrichment.py \\
        --input  extraction/music_references.jsonl \\
        --output extraction/music_references_enriched.jsonl \\
        --token  $DISCOGS_TOKEN
"""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import re
import random
import sys
import time
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv
from rapidfuzz import fuzz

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
DISCOGS_SEARCH_URL = "https://api.discogs.com/database/search"
USER_AGENT = "RNW-MusicEnricher/1.0 +https://github.com/INF-MLLM"

RATE_LIMIT_RPS = 0.9         # global requests per second (54 req/min, safely under 60/min)
MAX_CONCURRENT = 2           # 2 concurrent workers sharing the global rate limiter
MAX_RETRIES = 3
MAX_RESULTS = 5              # candidates to score per search

# Score thresholds
CATNO_THRESHOLD = 0.40       # catno match is strong evidence; title may include B-side ("X / Y")
TITLE_ARTIST_THRESHOLD = 0.65

CHECKPOINT_SAVE_EVERY = 100  # save checkpoint after N processed entries

# ---------------------------------------------------------------------------
# Label normalization
# ---------------------------------------------------------------------------
LABEL_NORM: dict[str, str] = {
    # Columbia variants
    "col": "Columbia", "col.": "Columbia", "col db": "Columbia",
    "col. d.b.": "Columbia", "col. db": "Columbia", "col d.b.": "Columbia",
    "col db": "Columbia", "col.db": "Columbia",
    # Philips variants
    "phil.": "Philips", "phil": "Philips", "phil.b": "Philips",
    # Parlophone variants
    "parl": "Parlophone", "parl.": "Parlophone",
    # Capitol variants
    "cap": "Capitol", "cap.": "Capitol",
    # HMV variants
    "h.m.v.": "HMV", "hmv": "HMV",
    # Telefunken variants
    "tel": "Telefunken", "telef": "Telefunken", "telef.": "Telefunken", "telefunken": "Telefunken",
    # Mercury variants
    "merc.": "Mercury", "merc": "Mercury",
    # Brunswick variants
    "brunsw.": "Brunswick", "brunsw": "Brunswick",
    # MGM variants
    "m.g.m.": "MGM",
    # RCA variants
    "r.c.a.": "RCA", "rca": "RCA", "rca-victor": "RCA Victor", "rca victor": "RCA Victor",
    # Fontana variants
    "font": "Fontana",
    # Victor variants
    "victor": "Victor",
    # Baidaphon/Baidophon variants (Arabic label, inconsistent spelling)
    "baidophon": "Baidaphon",
    "baidaphon": "Baidaphon",
    # Case-only normalization for common labels
    "decca": "Decca",
    "odeon": "Odeon",
    "columbia": "Columbia",
    "philips": "Philips",
    "parlophone": "Parlophone",
    "capitol": "Capitol",
    "mercury": "Mercury",
    "brunswick": "Brunswick",
    "polydor": "Polydor",
    "pathé": "Pathe", "pathe": "Pathe",
}

# Labels that are internal RNW recordings — not on commercial releases in Discogs
INTERNAL_LABELS: set[str] = {
    "e.o.", "eo", "e.o", "e.0.",           # Eigen Opname
    "ulp", "nru", "omr", "sam", "cid",     # Internal codes
    "irama", "tono",                         # Indonesian/Dutch internal
    "unie", "unie l.p.",
    "rad.ned.", "radioned.", "radioned",
    "nz",
    "band", "lp", "l.p.", "pl",
    "g", "m", "u", "u.",                    # Single-letter codes — likely internal
}


def normalize_label(raw: Optional[str]) -> Optional[str]:
    """Return canonical label name, or None if internal/unknown."""
    if not raw:
        return None
    if isinstance(raw, list):
        raw = raw[0] if raw else None
    if not raw:  # Check again after extracting from list
        return None
    if raw.lower() == "null":
        return None
    key = raw.strip().lower()
    if key in INTERNAL_LABELS:
        return None  # Signal: internal label
    return LABEL_NORM.get(key, raw.strip())


def is_internal_label(raw: Optional[str]) -> bool:
    """Return True if the label is an RNW-internal recording."""
    if not raw:
        return False
    if isinstance(raw, list):
        raw = raw[0] if raw else ""
    if not raw:  # Check again after extracting from list
        return False
    return raw.strip().lower() in INTERNAL_LABELS


def normalize_catno(catno: Optional[str], label: Optional[str]) -> Optional[str]:
    """
    Strip redundant label prefix from catalog number and clean up noise.

    Examples:
      "Odeon 279.574"  label="Odeon"  → "279.574"
      "HMV B.9714"     label="HMV"    → "B.9714"
      "E.O. No: 7226"  label="E.O."   → None  (internal)
      "Phil 422 124 PE"               → "422 124 PE"  (label stripped)
      "Telef.: 261"                   → "261"  (label prefix with colon stripped)
    """
    if not catno:
        return None
    if isinstance(catno, list):
        catno = catno[0] if catno else None
    if not catno:  # Check again after extracting from list
        return None
    if catno.lower() == "null":
        return None

    s = catno.strip()

    # Remove internal-only prefixes
    s = re.sub(r"^E\.O\.?\s*", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"^No\s*[:.]?\s*", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"^nr\s*\.?\s*", "", s, flags=re.IGNORECASE).strip()

    # NEW: Strip any label-like prefix more aggressively (catches "Telef.:", "Victor:", etc.)
    # Pattern: <letters with optional dots/spaces> followed by : or space before digits
    s = re.sub(r'^[A-Za-z][A-Za-z\s\.]*[:\.]\s*', '', s).strip()

    # Strip leading label name if it matches (case-insensitive prefix match)
    if label:
        # Handle label as list (similar to catno handling above)
        if isinstance(label, list):
            label = label[0] if label else None
        if not label:
            return s
        label_variants = [label.strip()]
        # Also try the normalized form
        norm = normalize_label(label)
        if norm:
            label_variants.append(norm)
        # Also try all known abbreviation variants from LABEL_NORM that map to the same canonical
        if norm:
            label_variants += [k for k, v in LABEL_NORM.items() if v == norm]
        label_variants = list(dict.fromkeys(label_variants))  # deduplicate, preserve order
        for lv in label_variants:
            # Escape for regex, allow optional dots between chars (H.M.V. → HMV)
            pattern = re.escape(lv).replace(r"\ ", r"\s*").replace(r"\.", r"\.?\s*")
            s = re.sub(r"^" + pattern + r"\s*[.:\-]?\s*", "", s, flags=re.IGNORECASE).strip()

    # NEW: Strip side/track indicators (very common in Dutch archives)
    # Examples:
    #   "E.O. 35.712 kant 6 t/m 12" → "E.O. 35.712"
    #   "M 692 k. 3b t/m 5b" → "M 692"
    #   "SK 3799/3800" → "SK 3799"
    #   "30.345...kant 1/2" → "30.345"

    # Remove ellipsis often found before kant indicators (do this FIRST)
    s = re.sub(r'\.{2,}', '', s).strip()

    # Remove "kant" (Dutch: side) and everything after
    s = re.sub(r'\s+kant\b.*$', '', s, flags=re.IGNORECASE).strip()
    # Remove "k." (abbreviated kant) and everything after
    s = re.sub(r'\s+k\.\s*\d+.*$', '', s, flags=re.IGNORECASE).strip()
    # Remove "kt" or "kt." (abbreviated kant) and everything after
    s = re.sub(r'\s+kt\.?\s+.*$', '', s, flags=re.IGNORECASE).strip()
    # Remove "t/m" (Dutch: through) and everything after
    s = re.sub(r'\s+t/m\b.*$', '', s, flags=re.IGNORECASE).strip()

    # For multi-disc patterns, keep only first number
    # Pattern: ends with "number/number" (e.g., "3799/3800", "763/2")
    # BUT: avoid matching fractions like "33 1/3" (both parts must be >= 2 digits OR first part >= 2 digits)
    if re.search(r'\d{2,}/\d+$', s):
        # Split on slash and keep first part
        s = s.rsplit('/', 1)[0].strip()

    # Clean up trailing slashes or "/ No:" patterns
    s = re.sub(r'/\s*.*$', '', s).strip()

    # Strip any leading slash (from aggressive label stripping like "M/33298" → "/33298")
    s = s.lstrip('/')

    # Strip trailing punctuation
    s = s.rstrip(".,: \t")

    return s if s else None


def strip_catno_side(catno: str) -> Optional[str]:
    """Strip trailing side letter (A/B) from catalog number, e.g. '03814 A' → '03814'."""
    stripped = re.sub(r"\s+[AB]$", "", catno.strip(), flags=re.IGNORECASE).strip()
    return stripped if stripped != catno.strip() else None


def catno_variants(catno: str) -> list[str]:
    """Return unique variants of a catalog number to try against Discogs.

    Discogs is inconsistent about spaces vs hyphens in catnos
    (e.g. 'M 32407' vs 'M-32407'). Also handles internal number spacing
    (e.g. 'B 099984' vs 'B 099 984').
    """
    variants = [catno]
    # space → hyphen: "M 32407" → "M-32407"
    with_hyphen = re.sub(r"\s+", "-", catno)
    if with_hyphen != catno:
        variants.append(with_hyphen)
    # hyphen → space: "M-32407" → "M 32407"
    with_space = re.sub(r"-", " ", catno)
    if with_space != catno:
        variants.append(with_space)

    # NEW: Add spaces within long number sequences (6+ digits)
    # Example: "B 099984" → "B 099 984", "099984-1" → "099 984-1"
    # Pattern: look for sequences of 6+ consecutive digits and try splitting every 3 digits
    def add_internal_spaces(s: str) -> str:
        """Add space every 3 digits in long number sequences."""
        # Find 6+ digit sequences and split them: 099984 → 099 984
        return re.sub(r'(\d{3})(\d{3,})', r'\1 \2', s)

    with_internal_space = add_internal_spaces(catno)
    if with_internal_space != catno and with_internal_space not in variants:
        variants.append(with_internal_space)

    return list(dict.fromkeys(variants))  # deduplicate, preserve order


# ---------------------------------------------------------------------------
# Candidate scoring
# ---------------------------------------------------------------------------
def _to_str(v) -> str:
    if isinstance(v, list):
        return " ".join(str(x) for x in v if x)
    return str(v) if v else ""


# Patterns that introduce orchestra/accompaniment info — strip from artist before scoring.
# Note: bare "and" / "&" are intentionally excluded here to avoid cutting compound names
# like "Spike Jones and his City Slickers" at the wrong word boundary.
_ARTIST_NOISE = re.compile(
    r"\s+(with|met|and his|and her|en zijn|en haar|olv\.?|o\.l\.v\.?|zang:|feat\.?|"
    r"vocals?,?|orch\.?|orchestra).*$",
    re.IGNORECASE,
)

# Comma-separated role/instrument annotation e.g. "Ella Fitzgerald, vocal"
_ARTIST_ROLE_SUFFIX = re.compile(r",\s*\w+\.?\s*$", re.IGNORECASE)


def _clean_artist(raw: str) -> str:
    """Strip orchestration/accompaniment suffixes for better fuzzy matching.
    Returns empty string if the raw value is a role annotation, not a real name."""
    if not raw or raw == "None":
        return ""

    # NEW: Treat "SAM" as placeholder (Dutch: "Samenstelling" = compilation)
    # These entries should use title-only matching instead
    if raw.strip().upper() == "SAM":
        return ""

    # Strip role prefix e.g. "Piano: Cor van Zantwijk" -> "Cor van Zantwijk"
    s = re.sub(r"^[A-Za-z]+\s*:\s*", "", raw.strip())
    s = _ARTIST_NOISE.sub("", s).strip()
    # Strip comma-separated role suffix e.g. "Ella Fitzgerald, vocal"
    s = _ARTIST_ROLE_SUFFIX.sub("", s).strip()
    # Strip parenthetical instrument/role annotations e.g. "Pierre Palla (orgel)"
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s).strip()
    # Strip hyphenated or space-separated single-word role suffix
    s = re.sub(r"[-\s](Tenor|Soprano|Sopraan|Alt|Altist|Bass|Baritone|Bariton|Vocal|Guitar|Piano|Orgel|Fluit|Viool|Flute)$", "", s, flags=re.IGNORECASE).strip()
    return s


# Arabic/transliteration name variants (for non-Western artists)
ARTIST_VARIANTS = {
    # Egyptian/Arabic artists (map to Discogs spellings)
    "layla murad": ["Leila Mourad", "Leïla Mourad"],
    "laila murad": ["Leila Mourad", "Leïla Mourad"],
    "muhammed abdel-wahhab": ["Mohammed Abdel Wahab", "Mohamed Abdel Wahab"],
    "muh.abdel-wahhab": ["Mohammed Abdel Wahab"],
    "muh. abdel-wahhab": ["Mohammed Abdel Wahab"],
    "abdel-halim hafiz": ["Abdel Halim Hafez", "Abdelhalim Hafez"],
    "ragaa abduh": ["Ragaa Abdo"],
    "abd el wahab": ["Mohammed Abdel Wahab", "Mohamed Abdel Wahab"],
}

def get_artist_variants(artist: str) -> list[str]:
    """Return transliteration variants for an artist name."""
    key = artist.lower().strip()
    variants = ARTIST_VARIANTS.get(key, [])
    # Always include original
    return [artist] + variants

# Titles that are OCR artifacts or placeholders — skip Discogs lookup entirely
_GARBAGE_TITLE = re.compile(r"^GRAM\s+|X{4,}", re.IGNORECASE)


def normalize_arabic_title(title: str) -> str:
    """
    Simplify Arabic transliterations for better matching.

    Examples:
      "YA MA ARAQQ AL-NASIM" → "MA ARAQ NASIM"
      "EL HOBB GAMIL" → "HOBB GAMIL"
    """
    if not title:
        return ""

    s = title.upper().strip()

    # Remove common Arabic prefixes that vary in transliteration
    s = re.sub(r'^YA\s+', '', s)  # يا
    s = re.sub(r'^WA\s+', '', s)  # و
    s = re.sub(r'\bAL[-\s]', ' ', s)  # ال
    s = re.sub(r'\bEL[-\s]', ' ', s)  # ال

    # Normalize double consonants (transliteration inconsistency)
    s = s.replace('QQ', 'Q').replace('KK', 'K').replace('TT', 'T')
    s = s.replace('DD', 'D').replace('SS', 'S')

    # Remove hyphens (often inconsistent)
    s = s.replace('-', ' ')

    # Collapse multiple spaces
    s = re.sub(r'\s+', ' ', s).strip()

    return s


def get_first_catno(catno: str) -> Optional[str]:
    """
    Extract first catalog number from comma/ampersand/space separated list.

    Examples:
      "B 099984, B 099988" → "B 099984"
      "100179-1, 100181-2" → "100179-1"
      "B 099984-1 099988-2" → "B 099984-1"
    """
    if not catno:
        return None

    s = catno.strip()

    # Split on comma or ampersand
    parts = re.split(r'[,&]\s*', s)
    if len(parts) > 1:
        return parts[0].strip()

    # Split on pattern: number-number SPACE number-number
    # Example: "B 099984-1 099988-2" → ["B 099984-1", "099988-2"]
    match = re.match(r'([A-Z]?\s*\d+[-\s\d]*?)(\s+\d+[-\s\d]+)', s)
    if match:
        return match.group(1).strip()

    # Split on double spaces
    parts = re.split(r'\s{2,}', s)
    if len(parts) > 1:
        return parts[0].strip()

    return catno


def get_distinctive_word(title: str) -> Optional[str]:
    """
    Extract most distinctive word from title (longest, not common).

    Examples:
      "YA MA ARAQQ AL-NASIM" → "ARAQQ"
      "EL HOBB GAMIL" → "GAMIL"
    """
    if not title:
        return None

    words = title.upper().split()

    # Common Arabic words to filter out
    common = {
        'YA', 'MA', 'AL', 'EL', 'WA', 'MIN', 'FI', 'LA', 'LI',
        'THE', 'A', 'AN', 'AND', 'OR', 'OF', 'IN', 'ON', 'AT'
    }

    # Get words that are distinctive (not common, length > 3)
    distinctive = [w for w in words if w not in common and len(w) > 3]

    if distinctive:
        # Return longest word
        return max(distinctive, key=len)

    return None


def is_truly_classical(entry: dict) -> bool:
    """
    Detect actual classical music (orchestral/chamber/opera), not pop songs with songwriters.

    Returns True if entry has:
    - Orchestra/ensemble in artist name, OR
    - Classical genre keywords in title

    Note: Excludes pop songs that have "composers" field (songwriters).
    """
    artists = ' '.join(str(a) for a in (entry.get('artists') or []) if a).lower()
    title = (entry.get('title') or '').lower()

    # Orchestral/classical performer keywords
    orchestral = any(kw in artists for kw in [
        'orkest', 'orchestra', 'philharmonic', 'philharmonie', 'symphony',
        'concertgebouw', 'ensemble', 'quartet', 'kwartet', 'quintet', 'kwintet',
        'chamber', 'kamer', 'choir', 'koor', 'chorus'
    ])

    # Classical genre keywords in title
    classical_title = any(kw in title for kw in [
        'symphony', 'symphonie', 'concerto', 'konsert', 'sonata', 'sonate',
        'quartet', 'kwartet', 'quintet', 'overture', 'ouverture',
        'prelude', 'prélude', 'fugue', 'fuga', 'suite', 'nocturne',
        'rhapsody', 'rapsodie', 'etude', 'étude', 'variations', 'variaties'
    ])

    return orchestral or classical_title


def score_candidate(entry: dict, candidate: dict) -> float:
    """
    Score a Discogs search result against our entry.
    Returns 0.0–1.0 weighted average of title and artist similarity.

    NEW: If catalog numbers match, returns minimum 0.50 to ensure catno matches pass threshold,
    even when titles are in different scripts (e.g., Arabic vs Latin transliteration).
    """
    our_title = _to_str(entry.get("title")).upper().strip()
    raw_artists = entry.get("artists") or []
    # Use only the first artist, cleaned of accompaniment noise
    first_artist = raw_artists[0] if raw_artists else _to_str(entry.get("artists"))
    our_artist = _clean_artist(first_artist or "").upper().strip()

    # Discogs returns 'title' as "Artist - Title" in search results
    disc_combined = candidate.get("title", "")
    # Split on " - " to get artist and title parts
    if " - " in disc_combined:
        disc_artist_part, disc_title_part = disc_combined.split(" - ", 1)
    else:
        disc_artist_part = ""
        disc_title_part = disc_combined

    disc_title = disc_title_part.upper().strip()
    disc_artist = disc_artist_part.upper().strip()

    title_score = fuzz.token_sort_ratio(our_title, disc_title) / 100.0
    if our_artist and disc_artist:
        artist_score = fuzz.token_sort_ratio(our_artist, disc_artist) / 100.0
        base_score = 0.6 * title_score + 0.4 * artist_score
    else:
        base_score = title_score

    # NEW: Boost score if catalog numbers match (handles different scripts)
    our_catno = entry.get("catalog_number", "")
    disc_catno = candidate.get("catno", "")
    if our_catno and disc_catno:
        # Normalize both catalog numbers for comparison
        our_norm = normalize_catno(our_catno, entry.get("label"))
        disc_norm_str = disc_catno if isinstance(disc_catno, str) else str(disc_catno)

        # Check if any variant of our catalog matches the Discogs catno
        if our_norm:
            # Get first catno if multi-part
            our_first = get_first_catno(our_norm)
            if our_first:
                # Check all variants
                for variant in catno_variants(our_first):
                    # Normalize spaces and hyphens for comparison
                    variant_normalized = re.sub(r'[\s-]+', '', variant).upper()
                    disc_normalized = re.sub(r'[\s-]+', '', disc_norm_str).upper()

                    if variant_normalized in disc_normalized or disc_normalized in variant_normalized:
                        # Catalog numbers match! Ensure minimum score of 0.50
                        return max(base_score, 0.50)

    return base_score


# ---------------------------------------------------------------------------
# Entry fingerprint for checkpointing
# ---------------------------------------------------------------------------
def entry_key(entry: dict) -> str:
    raw = f"{entry.get('source_file', '')}|{entry.get('title', '')}|{entry.get('catalog_number', '')}"
    return hashlib.md5(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Checkpoint helpers
# ---------------------------------------------------------------------------
def load_checkpoint(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text())
        except Exception:
            pass
    return {"processed": {}, "count": 0}


def save_checkpoint(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state))


# ---------------------------------------------------------------------------
# Shared token-bucket rate limiter
# ---------------------------------------------------------------------------
class RateLimiter:
    """Allow at most `rate` requests per second across all concurrent callers."""

    def __init__(self, rate: float):
        self._interval = 1.0 / rate
        self._lock = asyncio.Lock()
        self._next_allowed: float = 0.0

    async def acquire(self) -> None:
        async with self._lock:
            now = asyncio.get_event_loop().time()
            wait = self._next_allowed - now
            if wait > 0:
                await asyncio.sleep(wait)
            self._next_allowed = asyncio.get_event_loop().time() + self._interval


# ---------------------------------------------------------------------------
# Discogs API client
# ---------------------------------------------------------------------------
class DiscogsClient:
    def __init__(self, token: str, rate_limiter: RateLimiter):
        self.headers = {
            "Authorization": f"Discogs token={token}",
            "User-Agent": USER_AGENT,
        }
        self._rate_limiter = rate_limiter
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        self._client = httpx.AsyncClient(headers=self.headers, timeout=15.0)
        return self

    async def __aexit__(self, *_):
        if self._client:
            await self._client.aclose()

    async def search(self, params: dict) -> list[dict]:
        """Call /database/search and return list of result dicts."""
        # Only add type=release if not doing general 'q' query (which should search all types)
        if "q" not in params:
            params = {**params, "type": "release", "per_page": MAX_RESULTS, "page": 1}
        else:
            params = {**params, "per_page": MAX_RESULTS, "page": 1}
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                await self._rate_limiter.acquire()
                resp = await self._client.get(DISCOGS_SEARCH_URL, params=params)
                if resp.status_code == 429:
                    wait = 2 ** attempt + random.uniform(0, 1)
                    logger.warning(f"Rate limited, sleeping {wait:.1f}s")
                    await asyncio.sleep(wait)
                    continue
                resp.raise_for_status()
                data = resp.json()
                return data.get("results", [])
            except httpx.HTTPStatusError as e:
                logger.warning(f"HTTP error {e.response.status_code} (attempt {attempt})")
                if attempt < MAX_RETRIES:
                    await asyncio.sleep(2 ** attempt)
            except Exception as e:
                logger.warning(f"Request failed (attempt {attempt}): {e}")
                if attempt < MAX_RETRIES:
                    await asyncio.sleep(2 ** attempt)
        return []


# ---------------------------------------------------------------------------
# Per-entry enrichment logic
# ---------------------------------------------------------------------------
async def enrich_entry(
    entry: dict,
    client: DiscogsClient,
    semaphore: asyncio.Semaphore,
) -> dict:
    """Return the entry dict augmented with discogs_* fields."""
    async with semaphore:
        result = await _do_enrich(entry, client)
    return result


async def _do_enrich(entry: dict, client: DiscogsClient) -> dict:
    # Skip garbage/placeholder titles immediately
    raw_title = _to_str(entry.get("title")).strip()
    if _GARBAGE_TITLE.search(raw_title):
        return {**entry, **_empty_discogs_fields("none")}

    raw_label = entry.get("label")
    raw_catno = entry.get("catalog_number")
    internal = is_internal_label(raw_label)
    norm_label = normalize_label(raw_label)
    norm_catno = normalize_catno(raw_catno, raw_label)

    candidates = []
    method = "none"

    async def _search_catno_with_label(catno: str, label: Optional[str]) -> list[dict]:
        """Try all space/hyphen variants of a catno, with label only."""
        for variant in catno_variants(catno):
            params: dict = {"catno": variant}
            if label:
                params["label"] = label
            results = await client.search(params)
            if results:
                return results
        return []

    async def _search_catno_no_label(catno: str) -> list[dict]:
        """Try all space/hyphen variants of a catno, without label."""
        for variant in catno_variants(catno):
            results = await client.search({"catno": variant})
            if results:
                return results
        return []

    def _best_score(results: list[dict]) -> float:
        if not results:
            return 0.0
        return max(score_candidate(entry, c) for c in results)

    # --- Path 1: catalog number + label (all space/hyphen variants) ---
    if not internal and norm_catno:
        results = await _search_catno_with_label(norm_catno, norm_label)
        if results and _best_score(results) >= CATNO_THRESHOLD:
            candidates = results
            method = "catno"

    # --- Path 1b: catno-only, no label ---
    if not candidates and not internal and norm_catno:
        results = await _search_catno_no_label(norm_catno)
        if results and _best_score(results) >= CATNO_THRESHOLD:
            candidates = results
            method = "catno"

    # --- Path 1c: strip trailing side letter, then retry with and without label ---
    if not candidates and not internal and norm_catno:
        base_catno = strip_catno_side(norm_catno)
        if base_catno:
            results = await _search_catno_with_label(base_catno, norm_label)
            if not results:
                results = await _search_catno_no_label(base_catno)
            if results and _best_score(results) >= CATNO_THRESHOLD:
                candidates = results
                method = "catno"

    # --- Path 1d: matrix/wo_number as catno (e.g. wo_number "No: 18384" → "18384") ---
    if not candidates and not internal:
        raw_wo = entry.get("wo_number")
        if raw_wo:
            wo_norm = re.sub(r"^No\s*[:.]?\s*", "", str(raw_wo).strip(), flags=re.IGNORECASE).strip()
            wo_norm = wo_norm.rstrip(".,: \t")
            if wo_norm:
                results = await client.search({"catno": wo_norm})
                if results and _best_score(results) >= CATNO_THRESHOLD:
                    candidates = results
                    method = "catno"

    # --- Path 1f: First catno only (for multi-part catalog numbers) ---
    if not candidates and not internal and norm_catno:
        first_catno = get_first_catno(norm_catno)
        if first_catno and first_catno != norm_catno:
            # Try with label
            results = await _search_catno_with_label(first_catno, norm_label)
            if not results:
                # Try without label
                results = await _search_catno_no_label(first_catno)
            if results and _best_score(results) >= CATNO_THRESHOLD:
                candidates = results
                method = "catno"

    # --- Path 1e: Classical music - search by composer + title ---
    if not candidates and is_truly_classical(entry):
        composers = entry.get("composers") or []
        if composers and raw_title:
            # Try first composer + title
            composer = str(composers[0]).strip() if composers[0] else ""
            if composer:
                results = await client.search({"artist": composer, "title": raw_title})
                # Lower threshold for classical (0.60 vs 0.65) due to structural differences
                if results and _best_score(results) >= 0.60:
                    candidates = results
                    method = "composer_title"

    # --- Path 2: title + cleaned artist search (try all artists + variants) ---
    if not candidates:
        artists = entry.get("artists") or []
        # Try each artist until we get results
        for artist_raw in artists:
            if not artist_raw:
                continue
            artist = _clean_artist(artist_raw)
            if not artist:
                continue
            if raw_title:
                # Try original + transliteration variants (for Arabic names etc.)
                artist_spellings = get_artist_variants(artist)
                for artist_spelling in artist_spellings:
                    params = {"title": raw_title, "artist": artist_spelling}
                    results = await client.search(params)
                    if results:
                        candidates = results
                        method = "title_artist"
                        break  # Stop at first match

                # If still no results, try with just last name (helps with transliteration issues)
                if not candidates and " " in artist:
                    last_name = artist.split()[-1]  # Get last word (surname)
                    if len(last_name) > 3:  # Only if surname is substantial
                        params = {"title": raw_title, "artist": last_name}
                        results = await client.search(params)
                        if results:
                            candidates = results
                            method = "title_artist"

                if candidates:
                    break  # Stop trying other artists

    # --- Path 2b: title-only fallback if artist search returned nothing ---
    if not candidates:
        artists = entry.get("artists") or []
        # Check if we had ANY artist (even if it cleaned to empty, like "SAM")
        had_raw_artist = any(a for a in artists if a)
        had_usable_artist = any(_clean_artist(a) for a in artists if a)

        # Run title-only if:
        # 1. We had a raw artist that cleaned to empty (like "SAM"), OR
        # 2. We had a usable artist but searches failed
        if raw_title and (had_raw_artist or had_usable_artist):
            results = await client.search({"title": raw_title})
            if results:
                candidates = results
                method = "title_only"

    # --- Path 2c: General query search (like web interface - broader matching) ---
    if not candidates:
        artists = entry.get("artists") or []
        for artist_raw in artists:
            if not artist_raw:
                continue
            artist = _clean_artist(artist_raw)
            if not artist:
                continue
            # Use general 'q' parameter (like web search box) - finds masters, compilations, variants
            artist_spellings = get_artist_variants(artist)
            for artist_spelling in artist_spellings:
                # Combine title + artist in general query (more flexible than structured search)
                if raw_title:
                    query = f'{raw_title} {artist_spelling}'
                else:
                    query = artist_spelling
                results = await client.search({"q": query})
                if results:
                    candidates = results
                    method = "general_query"
                    break
            if candidates:
                break

    # --- Path 2d: Simplified Arabic title (for transliteration variants) ---
    if not candidates and raw_title:
        simplified = normalize_arabic_title(raw_title)
        if simplified and simplified != raw_title.upper():
            artists = entry.get("artists") or []
            for artist_raw in artists:
                if not artist_raw:
                    continue
                artist = _clean_artist(artist_raw)
                if not artist:
                    continue
                artist_spellings = get_artist_variants(artist)
                for artist_spelling in artist_spellings:
                    # Try simplified title with artist
                    params = {"title": simplified, "artist": artist_spelling}
                    results = await client.search(params)
                    if results:
                        candidates = results
                        method = "simplified_title"
                        break
                if candidates:
                    break

    # --- Path 2e: Keyword-only search (most distinctive word) ---
    if not candidates and raw_title:
        keyword = get_distinctive_word(raw_title)
        if keyword and len(keyword) > 4:  # Only if keyword is substantial
            artists = entry.get("artists") or []
            for artist_raw in artists:
                if not artist_raw:
                    continue
                artist = _clean_artist(artist_raw)
                if not artist:
                    continue
                artist_spellings = get_artist_variants(artist)
                for artist_spelling in artist_spellings:
                    # Search with just keyword + artist
                    query = f'{keyword} {artist_spelling}'
                    results = await client.search({"q": query})
                    if results:
                        candidates = results
                        method = "keyword"
                        break
                if candidates:
                    break

    if not candidates:
        return {**entry, **_empty_discogs_fields("none")}

    # Score all candidates and pick best
    if method == "catno":
        threshold = CATNO_THRESHOLD
    elif method == "composer_title":
        threshold = 0.60  # Lower for classical (structural differences in Discogs)
    elif method == "simplified_title":
        threshold = 0.55  # Lower for simplified Arabic (more fuzzy)
    elif method == "keyword":
        threshold = 0.50  # Much lower for keyword-only (very fuzzy)
    elif method == "general_query":
        threshold = 0.60  # Lower for general query (broader search, more false positives)
    elif method == "title_only":
        threshold = TITLE_ARTIST_THRESHOLD + 0.10  # stricter: no artist to anchor the match
    elif internal:
        threshold = 0.55  # Lower for internal labels (E.O., NZ, etc.)
    else:
        threshold = TITLE_ARTIST_THRESHOLD
    scored = [(score_candidate(entry, c), c) for c in candidates]
    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best = scored[0]

    if best_score < threshold:
        return {**entry, **_empty_discogs_fields("none")}

    # Extract Discogs fields from best match
    enriched = _extract_discogs_fields(best, method, best_score)
    return {**entry, **enriched}


def _empty_discogs_fields(method: str) -> dict:
    return {
        "discogs_release_id": None,
        "discogs_master_id": None,
        "discogs_url": None,
        "discogs_genres": None,
        "discogs_styles": None,
        "discogs_country": None,
        "discogs_year": None,
        "match_method": method,
        "match_score": 0.0,
        "match_title": None,
        "match_artist": None,
    }


def _extract_discogs_fields(candidate: dict, method: str, score: float) -> dict:
    release_id = candidate.get("id")
    master_id = candidate.get("master_id")
    uri = candidate.get("uri", "")
    url = f"https://www.discogs.com{uri}" if uri else None

    # "title" in search results is "Artist - Title"
    combined = candidate.get("title", "")
    if " - " in combined:
        match_artist, match_title = combined.split(" - ", 1)
    else:
        match_artist, match_title = "", combined

    return {
        "discogs_release_id": release_id,
        "discogs_master_id": master_id,
        "discogs_url": url,
        "discogs_genres": candidate.get("genre") or None,
        "discogs_styles": candidate.get("style") or None,
        "discogs_country": candidate.get("country") or None,
        "discogs_year": candidate.get("year") or None,
        "match_method": method,
        "match_score": round(score, 4),
        "match_title": match_title.strip() or None,
        "match_artist": match_artist.strip() or None,
    }


# ---------------------------------------------------------------------------
# Main processing loop
# ---------------------------------------------------------------------------
async def run_enrichment(
    input_file: Path,
    output_file: Path,
    checkpoint_file: Path,
    token: str,
    retry_unmatched: bool = False,
) -> None:
    # Load entries — prefer the enriched output if it exists (resume case),
    # so already-enriched entries retain their discogs fields on restart.
    source_file = output_file if output_file.exists() else input_file
    entries = []
    with open(source_file, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    logger.info(f"Loaded {len(entries)} entries from {source_file}")

    # Load checkpoint
    state = load_checkpoint(checkpoint_file)
    processed_keys: dict = state.get("processed", {})

    # Figure out which entries to process:
    # - always include entries not yet in checkpoint
    # - if --retry-unmatched: also include entries that previously got match_method=="none"
    def _should_process(i: int, e: dict) -> bool:
        key = entry_key(e)
        if key not in processed_keys:
            return True
        if retry_unmatched and e.get("match_method", "none") == "none":
            return True
        return False

    todo_indices = [i for i, e in enumerate(entries) if _should_process(i, e)]
    skipped = len(entries) - len(todo_indices)
    logger.info(f"{len(todo_indices)} entries to process ({skipped} skipped — already matched or not retrying)")

    if not todo_indices:
        logger.info("Nothing to do.")
        return

    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    done_count = 0
    already_done = len(processed_keys)

    def flush_output() -> None:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        matched = sum(1 for e in entries if e.get("match_method", "none") != "none")
        with open(output_file, "w", encoding="utf-8") as f:
            for entry in entries:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        processed_so_far = already_done + done_count
        logger.info(
            f"Output written: matched {matched}/{processed_so_far} processed entries "
            f"({matched/processed_so_far*100:.1f}% of processed, {len(entries)} total)"
        )
        logger.info(f"Enriched output written to: {output_file}")

    BATCH_SIZE = MAX_CONCURRENT * 4  # process in batches to keep progress + checkpoints
    rate_limiter = RateLimiter(RATE_LIMIT_RPS)

    try:
        async with DiscogsClient(token, rate_limiter) as client:

            async def process_one(i: int) -> None:
                nonlocal done_count
                entry = entries[i]
                key = entry_key(entry)
                enriched = await enrich_entry(entry, client, semaphore)
                entries[i] = enriched
                processed_keys[key] = True
                done_count += 1

                if done_count % 10 == 0:
                    matched_so_far = sum(
                        1 for idx in todo_indices[:done_count]
                        if entries[idx].get("match_method", "none") != "none"
                    )
                    logger.info(
                        f"Progress: {done_count}/{len(todo_indices)} "
                        f"(match rate: {matched_so_far}/{done_count} so far)"
                    )

                if done_count % CHECKPOINT_SAVE_EVERY == 0:
                    state["processed"] = processed_keys
                    state["count"] = len(processed_keys)
                    save_checkpoint(checkpoint_file, state)
                    logger.info("Checkpoint saved.")

            for batch_start in range(0, len(todo_indices), BATCH_SIZE):
                batch = todo_indices[batch_start : batch_start + BATCH_SIZE]
                results = await asyncio.gather(*[process_one(i) for i in batch], return_exceptions=True)
                for r in results:
                    if isinstance(r, Exception):
                        logger.warning(f"Entry failed: {r}")

    except (KeyboardInterrupt, asyncio.CancelledError):
        logger.warning(f"Interrupted after {done_count}/{len(todo_indices)} entries — saving partial output.")
    finally:
        # Always save checkpoint and flush output, even on interrupt
        state["processed"] = processed_keys
        state["count"] = len(processed_keys)
        save_checkpoint(checkpoint_file, state)
        flush_output()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    load_dotenv(Path(__file__).parent.parent / ".env")

    parser = argparse.ArgumentParser(
        description="Enrich music references with Discogs metadata."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).parent / "music_references.jsonl",
        help="Input JSONL file (default: extraction/music_references.jsonl)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).parent / "music_references_enriched.jsonl",
        help="Output enriched JSONL file",
    )
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=Path(__file__).parent / "discogs_enrichment_checkpoint.json",
        help="Checkpoint file for resuming interrupted runs",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("DISCOGS_TOKEN"),
        help="Discogs API token (or set DISCOGS_TOKEN in .env)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Ignore checkpoint and reprocess all entries",
    )
    parser.add_argument(
        "--retry-unmatched",
        action="store_true",
        help="Retry entries that previously got no match (match_method=none), skip already matched",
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

    if not args.token:
        logger.error("No Discogs token provided. Use --token or set DISCOGS_TOKEN in .env")
        sys.exit(1)

    if not args.input.exists():
        logger.error(f"Input file not found: {args.input}")
        sys.exit(1)

    if args.reset and args.checkpoint.exists():
        args.checkpoint.unlink()
        logger.info("Checkpoint cleared.")

    asyncio.run(
        run_enrichment(
            input_file=args.input,
            output_file=args.output,
            checkpoint_file=args.checkpoint,
            token=args.token,
            retry_unmatched=args.retry_unmatched,
        )
    )


if __name__ == "__main__":
    main()

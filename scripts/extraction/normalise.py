#!/usr/bin/env python3
"""
normalise.py — Artist name and song title normalisation pipeline
for the NIROM/RRI Indonesian Radio Archive (1950–1966).

Outputs four CSV files in the same directory:
  artist_canonical.csv  — raw_artist → canonical_artist lookup
  artist_stats.csv      — per-canonical-artist statistics
  title_canonical.csv   — raw_title → canonical_title lookup
  title_stats.csv       — per-canonical-title statistics

Run from project root:
  python scripts/extraction/normalise.py
"""

import json
import re
import os
import ast
from pathlib import Path
from collections import Counter

import pandas as pd
from rapidfuzz import fuzz

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
HERE = Path(__file__).parent
DATA = HERE / "music_references_enriched.jsonl"
OUT_ARTIST_CANONICAL = HERE / "artist_canonical.csv"
OUT_ARTIST_STATS = HERE / "artist_stats.csv"
OUT_TITLE_CANONICAL = HERE / "title_canonical.csv"
OUT_TITLE_STATS = HERE / "title_stats.csv"

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------

def load_data(path: Path) -> pd.DataFrame:
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    df = pd.DataFrame(records)

    # Parse dates; filter to 1950–1966
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df[df["date"].between("1950-01-01", "1966-12-31")].copy()
    df["year"] = df["date"].dt.year

    # Normalise list columns
    for col in ("artists", "discogs_genres", "discogs_styles"):
        if col in df.columns:
            df[col] = df[col].apply(_ensure_list)

    return df


def _ensure_list(val):
    if isinstance(val, list):
        return val
    if isinstance(val, str):
        try:
            parsed = ast.literal_eval(val)
            if isinstance(parsed, list):
                return parsed
        except Exception:
            pass
        return [val] if val.strip() else []
    return []


# ---------------------------------------------------------------------------
# Stage 1 — regex normalisation for artist names
# ---------------------------------------------------------------------------

# Role/instrument prefixes to strip (only when NOT followed by a preposition)
_ROLE_PREFIX = re.compile(
    r'^(zang|piano|orgel|voc\.?|vocal|tenor|sopr\.?|begeleiding|gitaar|accordeon)'
    r'[\s:\.]+(?!van |de |den )',
    re.IGNORECASE,
)

# Ensemble/group prefixes to strip
_ENS_PREFIX = re.compile(
    r'^(kwartet|kwint[ae]t|quintet|orkest|orkes|ensemble|trio|duo|koor|sextet|octet'
    r'|ballroomorkest|dansorkest|krontjong[- ]orkest|krontjong[- ]ensemble|ork\.?)\s+',
    re.IGNORECASE,
)

# "en zijn …" / "e.z." suffixes
_EZ_SUFFIX = re.compile(
    r'\s+(e\.z\.|en zijn|a\.h\.|en haar|en het|en z\'n|e\.z)\b.*',
    re.IGNORECASE,
)

# "met ork" / "o.l.v" suffixes (improved: handles +ork., ork., begel., etc.)
_MET_SUFFIX = re.compile(
    r'\s+(\+\s*ork\.?|met\s+ork\.?|met\s+het|met\s+crk\.?|met\s+zijn|met\s+haar'
    r'|olv\.?|o\.l\.v\.?|dkk\.?|\bmet\s+begel\.?|begel\.?|\+begel\.?).*',
    re.IGNORECASE,
)

# Orchestra/accompaniment patterns (catch +ork., & ork., etc.)
_ORK_PATTERN = re.compile(
    r'\s*[+&\-]\s*ork\.?(?:\s+|\.)',
    re.IGNORECASE,
)

# Trailing instrument label (not in parentheses)
_INSTR_TRAIL = re.compile(
    r',?\s*(piano|orgel|gitaar|accordeon|drums|zang|viool|klarinet)\.?$',
    re.IGNORECASE,
)

# Instrument in parentheses
_INSTR_PAREN = re.compile(
    r'\s*\((zang|piano|orgel|voc|tenor|sopr|begeleiding|gitaar)\)',
    re.IGNORECASE,
)

# "v." → "van "
_V_DOT = re.compile(r'\bv\.\s*', re.IGNORECASE)

# Trailing punctuation / whitespace artefacts
_TRAIL_PUNCT = re.compile(r'[\s,\.\+]+$')


def normalise_artist(s: str) -> str:
    s = s.strip()
    s = _ROLE_PREFIX.sub("", s)
    s = _ENS_PREFIX.sub("", s)
    s = _EZ_SUFFIX.sub("", s)
    s = _MET_SUFFIX.sub("", s)
    s = _ORK_PATTERN.sub("", s)  # New: catch +ork., & ork. patterns
    s = _INSTR_TRAIL.sub("", s)
    s = _INSTR_PAREN.sub("", s)
    s = _V_DOT.sub("van ", s)
    s = _TRAIL_PUNCT.sub("", s)
    return s.strip()


def normalize_separators(s: str) -> str:
    """Normalize separators (+, -, en, and) to consistent form (&)."""
    # Normalize " en " / " and " → " & "
    s = re.sub(r'\s+(?:en|and)\s+', ' & ', s, flags=re.IGNORECASE)
    # Normalize +, - between capital letters (artist names) → " & "
    s = re.sub(r'\s*[+\-]\s*(?=[A-Z])', ' & ', s)
    # Clean up multiple spaces and trailing punctuation
    s = re.sub(r'\s+', ' ', s).strip()
    s = re.sub(r'[\s,\.\+]+$', '', s).strip()
    return s


# ---------------------------------------------------------------------------
# Stage 2 — initial expansion (e.g. "S.Pasariboe" → "Sam Pasariboe")
# ---------------------------------------------------------------------------

def expand_initials(s: str, pool: dict) -> str:
    """
    pool: {full_name: frequency}
    If s matches "X.Surname", try to find a full name in pool whose first
    letter matches X and whose surname matches.
    """
    m = re.match(r'^([A-Z])\.\s*(.+)', s)
    if not m:
        return s
    initial, rest = m.group(1), m.group(2).strip()
    candidates = [
        n for n in pool
        if rest.lower() in n.lower() and n[0].upper() == initial
    ]
    if not candidates:
        return s
    return max(candidates, key=lambda x: pool.get(x, 0))


# ---------------------------------------------------------------------------
# Stage 3 — fuzzy clustering
# ---------------------------------------------------------------------------

def fuzzy_cluster(names: list, threshold: int = 85) -> dict:
    """
    Greedy single-linkage clustering by token_sort_ratio.
    Returns {raw_name: canonical_name} where canonical = most frequent variant.
    """
    freq = Counter(names)
    # Sort by frequency descending so high-freq names become centroids first
    unique = sorted(freq.keys(), key=lambda x: -freq[x])
    centroid = {}  # name → centroid

    for name in unique:
        if name in centroid:
            continue
        # New centroid
        centroid[name] = name
        for other in unique:
            if other in centroid:
                continue
            if fuzz.token_sort_ratio(name, other) >= threshold:
                centroid[other] = name

    return centroid


# ---------------------------------------------------------------------------
# Artist pipeline
# ---------------------------------------------------------------------------

def build_artist_tables(df: pd.DataFrame):
    # Explode artists list
    df_ex = df[["artists", "year", "match_method"]].copy()
    df_ex["artists_flat"] = df_ex["artists"].apply(
        lambda a: a if isinstance(a, list) and a else (
            [str(a)] if (not isinstance(a, list) and pd.notna(a)) else []
        )
    )
    df_ex = df_ex.explode("artists_flat").dropna(subset=["artists_flat"])
    df_ex = df_ex[df_ex["artists_flat"].str.strip() != ""]

    # Stage 1: regex
    df_ex["norm1"] = df_ex["artists_flat"].apply(normalise_artist)

    # Stage 2: initial expansion — build pool from Stage 1 full names
    pool = Counter(df_ex["norm1"].tolist())
    df_ex["norm2"] = df_ex["norm1"].apply(lambda s: expand_initials(s, pool))

    # Stage 3: fuzzy cluster
    print("  Fuzzy clustering artists (this may take a minute)…")
    name_list = df_ex["norm2"].tolist()
    centroid_map = fuzzy_cluster(name_list, threshold=85)
    df_ex["canonical_artist"] = df_ex["norm2"].map(centroid_map).fillna(df_ex["norm2"])

    # Stage 4: normalize separators (+ / - / en → &)
    print("  Normalizing separators (+, -, en → &)…")
    df_ex["canonical_artist"] = df_ex["canonical_artist"].apply(normalize_separators)

    # Build lookup table: raw → canonical
    artist_canonical = (
        df_ex[["artists_flat", "canonical_artist"]]
        .drop_duplicates()
        .rename(columns={"artists_flat": "raw_artist"})
        .sort_values("raw_artist")
    )

    # Build stats table
    artist_stats = (
        df_ex.groupby("canonical_artist")
        .agg(
            appearances=("canonical_artist", "count"),
            first_year=("year", "min"),
            last_year=("year", "max"),
            matched_pct=(
                "match_method",
                lambda x: round(100 * (x != "none").sum() / len(x), 1),
            ),
        )
        .reset_index()
        .sort_values("appearances", ascending=False)
    )

    return artist_canonical, artist_stats


# ---------------------------------------------------------------------------
# Title normalisation
# ---------------------------------------------------------------------------

_PAREN_TRAIL = re.compile(r'\s*\([^)]{1,30}\)\s*$')
_HYPHEN = re.compile(r'[\-\–\—]')
_QUOTES = re.compile(r'[\'\"]+')
_PUNCT = re.compile(r'[,\!\?\.]+ ')
_MULTI_SPACE = re.compile(r'\s+')
_ARTICLE = re.compile(
    r'^(THE |DE |HET |EEN |A |AN |LE |LA |LES |IL |EL |DER |DIE |DAS )'
)


def normalise_title(s: str) -> str:
    s = str(s).strip().upper()
    s = _PAREN_TRAIL.sub("", s)
    s = _HYPHEN.sub(" ", s)
    s = _QUOTES.sub("", s)
    s = _PUNCT.sub(" ", s)
    s = _MULTI_SPACE.sub(" ", s)
    s = _ARTICLE.sub("", s)
    return s.strip()


# ---------------------------------------------------------------------------
# Title pipeline
# ---------------------------------------------------------------------------

def build_title_tables(df: pd.DataFrame):
    df_t = df[["title", "year", "match_method"]].copy()
    df_t = df_t.dropna(subset=["title"])
    df_t = df_t[df_t["title"].str.strip() != ""]

    # Stage 1: normalise
    df_t["norm_title"] = df_t["title"].apply(normalise_title)

    # Stage 2: fuzzy cluster
    print("  Fuzzy clustering titles (this may take a few minutes)…")
    title_list = df_t["norm_title"].tolist()
    centroid_map = fuzzy_cluster(title_list, threshold=90)
    df_t["canonical_title"] = df_t["norm_title"].map(centroid_map).fillna(df_t["norm_title"])

    # Build lookup table
    title_canonical = (
        df_t[["title", "canonical_title"]]
        .drop_duplicates()
        .rename(columns={"title": "raw_title"})
        .sort_values("raw_title")
    )

    # Build stats table
    title_stats = (
        df_t.groupby("canonical_title")
        .agg(
            appearances=("canonical_title", "count"),
            first_year=("year", "min"),
            last_year=("year", "max"),
            matched_pct=(
                "match_method",
                lambda x: round(100 * (x != "none").sum() / len(x), 1),
            ),
        )
        .reset_index()
        .sort_values("appearances", ascending=False)
    )

    return title_canonical, title_stats


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print(f"Loading data from {DATA} …")
    df = load_data(DATA)
    print(f"  {len(df):,} records after 1950–1966 filter")

    print("\n── Artist normalisation ──")
    artist_canonical, artist_stats = build_artist_tables(df)
    artist_canonical.to_csv(OUT_ARTIST_CANONICAL, index=False)
    artist_stats.to_csv(OUT_ARTIST_STATS, index=False)
    print(f"  {len(artist_canonical):,} raw → {artist_stats['canonical_artist'].nunique():,} canonical artists")
    print(f"  Saved: {OUT_ARTIST_CANONICAL}")
    print(f"  Saved: {OUT_ARTIST_STATS}")

    print("\n── Title normalisation ──")
    title_canonical, title_stats = build_title_tables(df)
    title_canonical.to_csv(OUT_TITLE_CANONICAL, index=False)
    title_stats.to_csv(OUT_TITLE_STATS, index=False)
    print(f"  {len(title_canonical):,} raw → {title_stats['canonical_title'].nunique():,} canonical titles")
    print(f"  Saved: {OUT_TITLE_CANONICAL}")
    print(f"  Saved: {OUT_TITLE_STATS}")

    print("\nDone.")


if __name__ == "__main__":
    main()

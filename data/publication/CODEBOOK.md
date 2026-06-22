# Data Dictionary / Codebook

## Dataset 1: Page Corpus (`rnw_pages_enriched`)

### Identifier Fields

| Field | Type | Description | Example | Missing Values |
|-------|------|-------------|---------|----------------|
| `page_id` | string | Unique page identifier | `"1955-02-page_781"` | 0% |
| `filename` | string | Original markdown filename | `"1955-02page_781.md"` | 0% |

### Temporal Fields

| Field | Type | Description | Example | Missing Values |
|-------|------|-------------|---------|----------------|
| `year` | int16 | Year of document (1950–1969) | `1955` | ~5% |
| `month` | int8 | Month (1-12) | `2` | ~10% |
| `page_number` | int32 | Page number within PDF | `781` | ~5% |
| `broadcast_date` | date | Extracted broadcast date | `"1955-02-15"` | ~30% |

**Notes:**
- `broadcast_date` extracted via regex + ML from document content
- Missing dates may indicate non-broadcast documents (correspondence, admin)

### Classification Fields

| Field | Type | Description | Values | Missing Values |
|-------|------|-------------|--------|----------------|
| `category` | category | Document type | See below | <1% |
| `service` | category | Broadcast service | `"indonesian"`, `"english"`, etc. | ~20% |

**Document Categories:**
1. `draaiboek` — Broadcast scripts with timing, segments, music cues
2. `muziekprogramma` — Music programs with track listings
3. `nieuwsberichten` — News bulletins and stories
4. `persberichten` — Press releases and announcements
5. `programma-overzicht` — Program schedules and overviews
6. `transcripties` — Transcriptions of broadcasts or speeches
7. `correspondentie` — Internal/external correspondence
8. `undefined` — Unclassified or mixed documents

### Language Fields

| Field | Type | Description | Example | Missing Values |
|-------|------|-------------|---------|----------------|
| `language_primary` | category | Primary language (subset) | `"nl"`, `"en"`, `"id"`, `"es"` | <1% |
| `language_all` | string | All detected languages | `"nl"`, `"ms+id"`, `"en+nl"` | <1% |
| `language_dist_weighted` | json | Weighted line-level distribution | `"{\"nl\": 1500, \"en\": 200}"` | ~5% |
| `language_dist_fraction` | json | Fractional distribution | `"{\"nl\": 0.88, \"en\": 0.12}"` | ~5% |

**Language Codes:**
- `nl` — Dutch
- `en` — English
- `id` — Indonesian (modern orthography)
- `ms` — Malay (colonial orthography)
- `es` — Spanish
- `pt` — Portuguese
- `de` — German
- `fr` — French

**Notes:**
- `language_all` uses `+` to separate multiple detected languages
- `language_dist_*` computed at line level with weighted scoring
- Distinction between `id` (Indonesian) and `ms` (Malay) reflects orthographic changes

### Content Fields

| Field | Type | Description | Example | Missing Values |
|-------|------|-------------|---------|----------------|
| `text` | string | Full OCR-extracted text | `"WERELDOMROEP\n\nNIEUWS..."` | ~2% |
| `text_length` | int32 | Character count | `2847` | 0% |

**Notes:**
- Text extracted via Infinity-Parser-7B (Qwen2.5-VL) at 200 DPI
- Markdown formatting preserved (headers, lists, emphasis)
- Average CER ~8%, varies by document condition and language
- Missing text indicates file read errors or empty pages

---

## Dataset 2: Music References (`rnw_music_references`)

### Music Metadata

| Field | Type | Description | Example | Missing Values |
|-------|------|-------------|---------|----------------|
| `title` | string | Track title | `"AL MA'ADI"` | <1% |
| `composers` | string/array | Composer names | `["Dvořák", "Brahms"]` | ~60% |
| `artists` | array | Performing artists | `["Orchestre Mohd. Abd-el-Wahab"]` | ~15% |
| `label` | string | Record label | `"Cairophon"` | ~40% |
| `catalog_number` | string | Label catalog number | `"BDA 160"` | ~50% |
| `wo_number` | string | RNW internal number | `"WO 12345"` | ~80% |

**Notes:**
- Extracted from MUZIEKPROGRAMMA sections via LLM
- `composers` may be null for popular/folk music
- `catalog_number` is key field for Discogs matching

### Broadcast Context

| Field | Type | Description | Example | Missing Values |
|-------|------|-------------|---------|----------------|
| `broadcast_time` | string | Scheduled time | `"17:12"` | ~20% |
| `date` | date | Broadcast date (1950–1969) | `"1950-01-19"` | ~10% |
| `source_file` | string | Source page filename | `"1950-01page_729.md"` | 0% |

**Notes:**
- `source_file` links to page corpus (`filename` field)
- `broadcast_time` in HH:MM format (24-hour)
- `date` extracted from source document

### Discogs Enrichment

| Field | Type | Description | Example | Missing Values |
|-------|------|-------------|---------|----------------|
| `discogs_release_id` | int64 | Discogs release ID | `12190883` | ~50% |
| `discogs_master_id` | int64 | Discogs master release ID | `518753` | ~50% |
| `discogs_url` | string | Discogs release URL | `"https://www.discogs.com/..."` | ~50% |
| `discogs_genres` | array | Primary genres | `["Rock", "Pop"]` | ~50% |
| `discogs_styles` | array | Detailed styles | `["Pop Rock", "Soul", "Bubblegum"]` | ~50% |
| `discogs_country` | string | Release country (ISO 2-letter) | `"US"`, `"NL"`, `"GB"` | ~50% |
| `discogs_year` | int16 | Release year | `1970` | ~50% |

**Notes:**
- ~50% of tracks matched to Discogs (varies by catalog number availability)
- `discogs_genres` are broad categories (Rock, Jazz, Electronic, etc.)
- `discogs_styles` are granular subcategories
- `discogs_year` is release year, may differ from broadcast date

### Matching Metadata

| Field | Type | Description | Values | Missing Values |
|-------|------|-------------|--------|----------------|
| `match_method` | category | Matching strategy | `"catno"`, `"artist_title"`, `"manual"` | ~50% |
| `match_score` | float | Confidence score (0-1) | `0.85` | ~50% |
| `match_title` | string | Matched Discogs title | `"Love Equals Love"` | ~50% |
| `match_artist` | string | Matched Discogs artist | `"Ohio Express"` | ~50% |

**Match Methods:**
- `catno` — Exact catalog number match (highest confidence)
- `artist_title` — Fuzzy match on artist + title (variable confidence)
- `manual` — Human-verified match
- `null` — No match found

**Match Score Interpretation:**
- `0.9-1.0` — Very high confidence (exact matches)
- `0.7-0.9` — High confidence (strong fuzzy match)
- `0.5-0.7` — Medium confidence (partial match, verify manually)
- `0.0-0.5` — Low confidence (weak match, likely incorrect)

---

## Data Quality Indicators

### OCR Quality
- **Character Error Rate (CER):** ~8% average
- **Variation by year:** 1950s (~10%), 1960s (~6%)
- **Variation by language:** Dutch/English (~6%), Indonesian/Spanish (~10%)

### Classification Accuracy
- **Category assignment:** ~85% accurate (from manual review sample)
- **Most accurate:** draaiboek, muziekprogramma, programma-overzicht
- **Least accurate:** undefined category (heterogeneous)

### Language Detection
- **Page-level accuracy:** ~92%
- **Line-level accuracy:** ~88%
- **Challenges:** Mixed-language pages, colonial orthography

### Music Matching
- **Overall match rate:** ~50%
- **Match rate by method:**
  - Catalog number: ~70% success rate, ~95% accuracy
  - Artist-title: ~40% success rate, ~75% accuracy
- **Best coverage:** 1960s popular music
- **Worst coverage:** 1950s regional/traditional music

---

## Data Types

### Parquet Schema

**Page Corpus:**
```
page_id:                 string
filename:                string
year:                    int16 (nullable)
month:                   int8 (nullable)
page_number:             int32 (nullable)
broadcast_date:          date (nullable)
category:                category
language_primary:        category
language_all:            string
language_dist_weighted:  string (JSON)
language_dist_fraction:  string (JSON)
service:                 category (nullable)
text:                    string (nullable)
text_length:             int32
```

**Music References:**
```
title:                   string
composers:               string (nullable)
artists:                 string (nullable, JSON array)
label:                   string (nullable)
catalog_number:          string (nullable)
wo_number:               string (nullable)
broadcast_time:          string (nullable)
date:                    date (nullable)
source_file:             string
discogs_release_id:      int64 (nullable)
discogs_master_id:       int64 (nullable)
discogs_url:             string (nullable)
discogs_genres:          string (nullable, JSON array)
discogs_styles:          string (nullable, JSON array)
discogs_country:         string (nullable)
discogs_year:            int16 (nullable)
match_method:            category (nullable)
match_score:             float (nullable)
match_title:             string (nullable)
match_artist:            string (nullable)
```

---

## Usage Notes

### Handling Missing Values
- Use `.notna()` / `.dropna()` in pandas
- Use `IS NOT NULL` in SQL
- Missing values are intentional (e.g., no date extracted)

### Parsing JSON Fields
```python
import json
import pandas as pd

# Parse language distribution
df['lang_dist'] = df['language_dist_fraction'].apply(json.loads)

# Parse Discogs genres
df['genres_list'] = df['discogs_genres'].apply(json.loads)
```

### Joining Datasets
```python
# Join music references to page corpus
merged = df_music.merge(
    df_pages,
    left_on='source_file',
    right_on='filename',
    how='left'
)
```

### Memory Management
- Parquet supports column selection: `pd.read_parquet(path, columns=['year', 'text'])`
- Use chunking for very large operations
- Consider DuckDB for out-of-core processing

---

**Last updated:** 2026-05-19

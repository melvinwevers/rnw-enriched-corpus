# Assets Folder Functions Reference

**Location:** `assets/extraction/` (symlink to `/home/melvin/projects/INF-MLLM/Infinity-Parser/assets/extraction/`)

This document describes all Python scripts and their functions in the assets/extraction folder, organized by functionality.

---

## 1. Music Reference Extraction

### `extract_music_references.py` ✅ Production-ready
**Purpose:** Extract structured music metadata from broadcast logs using LLM

**Key Functions:**
- `find_music_files(input_dir)` — Scan markdown files for music content (MUZIEKPROGRAMMA or DAGRAPPORT with catalog numbers)
- `extract_music_sections(text)` — Split document into music program blocks
- `extract_dagrapport_table(text)` — Extract schedule table from dagrapport pages
- `detect_doc_type(text)` — Classify as 'dagrapport' or 'muziekprogramma'
- `extract_date(text)` — Parse broadcast date from document header (Dutch month names)
- `resolve_date(extracted, filename)` — Cross-check OCR date against filename year-month pattern
- `call_llm(client, prompt, system_prompt)` — Async LLM call with retry logic
- `parse_json_response(raw)` — Robust JSON parser (handles markdown code fences)
- `process_file(file, client, results_file, semaphore)` — Process single markdown file
- `run_extraction(input_dir, results_file, checkpoint_file, provider)` — Main async pipeline

**Input:** `output_folders/` (226K markdown files)
**Output:** `music_references_enriched.jsonl` (~72K entries)
**Runtime:** ~7 hours for 50K pages
**Features:**
- Fuzzy regex matching (2 Levenshtein edit distance for section headers)
- Two-prompt strategy: separate prompts for muziekprogramma vs. dagrapport
- Few-shot learning (3 examples per document type)
- Async processing: 2 concurrent requests, 1s delay
- Checkpoint/resume support
- Extracts: title, composers, artists, label, catalog_number, wo_number, broadcast_time, programme_section

---

## 2. Discogs Metadata Enrichment

### `discogs_enrichment.py` ✅ Production-ready
**Purpose:** Match extracted music references to Discogs releases

**Key Functions:**
- `normalize_label(raw)` — Canonical label names (e.g., "Col." → "Columbia", detect internal labels like "E.O.")
- `is_internal_label(raw)` — Check if label is RNW-internal (Eigen Opname, etc.)
- `normalize_catno(catno, label)` — Strip redundant label prefixes from catalog numbers
- `strip_catno_side(catno)` — Remove trailing side letter (A/B) for broader matching
- `catno_variants(catno)` — Generate space/hyphen variants ("M 32407" vs. "M-32407")
- `score_candidate(entry, candidate)` — Fuzzy matching score (0.0–1.0) using rapidfuzz
- `enrich_entry(entry, client, semaphore)` — Main enrichment logic per entry
- `run_enrichment(input_file, output_file, checkpoint_file, token, retry_unmatched)` — Async pipeline

**Matching Strategy (cascading fallback):**
1. **Catalog number + label** (all space/hyphen variants)
2. **Catalog number only** (no label)
3. **Catalog number without side letter** (strip A/B)
4. **WO number as catalog number** (matrix number fallback)
5. **Title + cleaned artist** (strip accompaniment suffixes)
6. **Title only** (if artist search failed)

**Thresholds:**
- Catalog match: 0.40 (strong evidence, title may include B-side)
- Title+artist: 0.65
- Title only: 0.75 (stricter, no artist anchor)

**Input:** `music_references.jsonl`
**Output:** `music_references_enriched.jsonl` (adds 12 discogs_* fields)
**Rate limits:** 54 req/min (Discogs API), 2 concurrent workers
**Features:**
- Checkpoint/resume support
- Retry unmatched entries (`--retry-unmatched`)
- Label normalization (47 variants → 17 canonical)
- Internal label detection (skips E.O., ULP, NRU, etc.)
- Artist cleaning (strips "olv.", "en zijn orkest", instruments)

**Added Fields:**
- `discogs_release_id`, `discogs_master_id`, `discogs_url`
- `discogs_genres`, `discogs_styles`, `discogs_country`, `discogs_year`
- `match_method` (catno, title_artist, title_only, none)
- `match_score` (0.0–1.0)
- `match_title`, `match_artist` (what Discogs returned)

---

## 3. Data Normalization

### `normalise.py` ✅ Production-ready
**Purpose:** Normalize artist names and song titles for analysis

**Key Functions:**

#### Artist Normalization
- `normalise_artist(s)` — Regex-based cleaning (strip roles, instruments, accompaniment)
- `expand_initials(s, pool)` — Expand "S.Pasariboe" → "Sam Pasariboe" using frequency pool
- `fuzzy_cluster(names, threshold=85)` — Single-linkage clustering by token_sort_ratio
- `build_artist_tables(df)` — Full pipeline: regex → expansion → fuzzy → canonical

**3-Stage Pipeline:**
1. **Regex normalization** — Strip role prefixes (zang, piano, orgel), accompaniment suffixes (en zijn orkest, olv., met ork), instruments
2. **Initial expansion** — Match "X.Surname" to full names in corpus
3. **Fuzzy clustering** — Group similar variants (threshold=85%, token_sort_ratio)

#### Title Normalization
- `normalise_title(s)` — Uppercase, strip parentheses, remove articles (THE, DE, HET, etc.)
- `fuzzy_cluster(titles, threshold=90)` — Stricter threshold for titles
- `build_title_tables(df)` — Normalize → fuzzy → canonical

**Input:** `music_references_enriched.jsonl`
**Output:**
- `artist_canonical.csv` — raw_artist → canonical_artist lookup
- `artist_stats.csv` — per-artist statistics (appearances, first_year, last_year, matched_pct)
- `title_canonical.csv` — raw_title → canonical_title lookup
- `title_stats.csv` — per-title statistics

**Features:**
- Filters to 1950–1966 period
- Explodes artist lists (one row per artist)
- Frequency-weighted clustering (high-frequency names become centroids)
- Handles Dutch-specific patterns (v. → van, e.z. → en zijn)

---

## 4. Date Extraction

### `extract_page_dates.py` ✅ Production-ready
**Purpose:** Extract broadcast dates from dagrapport source pages using regex

**Key Functions:**
- `clean_and_head(text, n=7)` — Strip markdown fences, return first 7 lines
- `extract_date(filename, doc)` — Apply 3 fuzzy regex patterns to extract day
  - Pattern 1: day + fuzzy month name (e.g., "3 maart")
  - Pattern 2: numeric DD.MM.YY (e.g., "03.03.65")
  - Pattern 3: month name + day (e.g., "maart 3")

**Input:** `music_references_enriched.jsonl` (for source_file list)
**Output:** `page_dates.json` — `{source_file: {date: "YYYY-MM-DD", method: "regex_month_name"}}`
**Strategy:**
- Year and month from filename pattern (`YYYY-MMpage_NNN.md`)
- Day from OCR text (first 7 lines) using fuzzy regex (1 edit distance)
- Handles OCR errors (I → 1, ligatures)

### `apply_page_dates.py`
**Purpose:** Patch music_references_enriched.jsonl with extracted dates

**Note:** Dates are already in `rnw_pages_csv.csv` from RNW-main pipeline (more accurate, includes ML verification).

---

## 5. Utility Scripts

### `unified_api_client.py` ✅ Production-ready
**Purpose:** Unified interface for SURF Willma and UVA LLM APIs

**Key Functions:**
- `UnifiedAPIClient.__init__(provider, api_key, model)` — Initialize client (auto-detects from .env)
- `chat_completion(messages, max_tokens, temperature)` — Async chat completion (works with both providers)
- `extract_from_image(image, prompt)` — Vision-language extraction (base64 encoded)
- `get_model_info()` — Get current provider/model info

**Supported Providers:**
- **SURF:** Willma API (Qwen 2.5 VL 32B Instruct AWQ)
- **UVA:** Azure proxy (gpt-4o-mini)

**Features:**
- Auto-selects provider from `DEFAULT_PROVIDER` env var
- Auto-loads API keys from `SURF_API_KEY` / `UVA_API_KEY`
- Normalizes responses to common format
- Supports both text and vision-language models

### `rematch_unmatched.py`
**Purpose:** Re-run Discogs matching on previously unmatched entries (used for iterative refinement)

### `batch_extract_street_enhanced.py`
**Purpose:** Street name extraction from documents (unrelated to music data)

---

## 6. Generated Data Files

The scripts produce these data files:

### Music Extraction
- `music_references_enriched.jsonl` (48MB) — ~72K music references with Discogs metadata
- `music_extraction_checkpoint.json` — Resume state

### Discogs Enrichment
- `discogs_enrichment_checkpoint.json` (3MB) — Processed entry fingerprints
- `discogs_enrichment.log` (37MB) — Full enrichment log

### Normalization
- `artist_canonical.csv` (896KB) — Raw → canonical artist lookup
- `artist_stats.csv` (462KB) — Per-artist statistics
- `title_canonical.csv` (605KB) — Raw → canonical title lookup
- `title_stats.csv` (485KB) — Per-title statistics

### Dates
- `page_dates.json` (1.2MB) — Source file → date lookup

### Classification/Analysis (from notebooks)
- `indonesian_classification.csv` (3.1MB) — Indonesian language classification
- `repertoire_classification.csv` (944KB) — Repertoire origin classification
- `title_languages.csv` (1MB) — Title language detection

### Figures (outputs from analysis notebooks)
- `cultural_evolution_figure.png`, `discogs_bias_figure.png`, `survival_analysis.png`
- Corpus characterization figures: `corpus_*.png` (8 figures)
- Bayesian analysis figures: `bayesian_*.png`, `changepoint_*.png`, `dirichlet_*.png`

---

## Typical Workflow

```bash
# 1. Extract music references with LLM
python assets/extraction/extract_music_references.py \\
    --input output_folders/ \\
    --output assets/extraction/music_references.jsonl \\
    --provider surf

# 2. Enrich with Discogs metadata
python assets/extraction/discogs_enrichment.py \\
    --input assets/extraction/music_references.jsonl \\
    --output assets/extraction/music_references_enriched.jsonl \\
    --token $DISCOGS_TOKEN

# 3. Normalize artist names and titles
python assets/extraction/normalise.py
# Outputs: artist_canonical.csv, artist_stats.csv, title_canonical.csv, title_stats.csv

# 4. Optional: Extract page dates (for cross-validation)
python assets/extraction/extract_page_dates.py
# Output: page_dates.json

# 5. Analysis (use notebooks/enrichment/analysis_enriched.ipynb)
```

---

## Key Dependencies

- **LLM extraction:** `regex` (fuzzy matching), `asyncio`, `unified_api_client`
- **Discogs enrichment:** `httpx`, `rapidfuzz`, `discogs_client` (via API)
- **Normalization:** `pandas`, `rapidfuzz`, `ast` (for list parsing)
- **Date extraction:** `regex`, `datetime`
- **API client:** `openai` (AsyncOpenAI for UVA), `requests` (for SURF), `python-dotenv`

---

## Performance Characteristics

| Script | Runtime | Input Size | Output Size | Bottleneck |
|--------|---------|------------|-------------|------------|
| `extract_music_references.py` | ~7 hours | 226K pages → 50K matches | 72K entries | LLM API (1s delay) |
| `discogs_enrichment.py` | ~12 hours | 72K entries | 72K enriched | Discogs API (54 req/min) |
| `normalise.py` | ~5 minutes | 72K entries | 4 CSV files | CPU (fuzzy clustering) |
| `extract_page_dates.py` | ~2 minutes | 50K source files | 1 JSON file | Disk I/O |

---

## Presentation Notes

For your presentation, emphasize:

1. **LLM Extraction** ([extract_music_references.py](assets/extraction/extract_music_references.py)):
   - Two-prompt strategy (muziekprogramma vs. dagrapport)
   - Fuzzy regex for robustness (handles OCR errors)
   - Few-shot learning with 3 examples per type
   - Extracts 9 structured fields per song

2. **Discogs Matching** ([discogs_enrichment.py](assets/extraction/discogs_enrichment.py)):
   - 6-stage cascading fallback strategy
   - Label normalization (47 variants → 17 canonical)
   - Fuzzy scoring with adaptive thresholds
   - ~60% match rate (varies by era: 1950s lower, 1960s higher)

3. **Data Normalization** ([normalise.py](assets/extraction/normalise.py)):
   - 3-stage artist pipeline (regex → expansion → fuzzy)
   - Reduces ~15K raw artists → ~8K canonical
   - Reduces ~20K raw titles → ~12K canonical
   - Enables temporal analysis (song lifespan, turnover)

4. **Date Extraction** ([extract_page_dates.py](assets/extraction/extract_page_dates.py)):
   - Cross-validation with RNW-main pipeline
   - Fuzzy regex handles OCR errors
   - ~85% success rate

---

**Status:** All production scripts are tested and documented. Ready for presentation.

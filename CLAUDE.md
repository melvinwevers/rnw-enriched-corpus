# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **data enrichment pipeline** for historical radio broadcast archives from **Radio Nederland Wereldomroep (RNW)** (1950–1966). The pipeline extracts PDF documents, classifies them by type, enriches them with metadata (dates, Discogs matching, text metrics), and prepares data for cultural analysis.

**Repository focus:** Data enrichment and description only. Analysis pipelines are in separate repositories.

## Related Repositories

- **[rnw-radio-flow](../rnw-radio-flow/)** — Event-flow analysis pipeline (embedding-based novelty detection)
- **[RNW-main](https://github.com/...)** (archived) — Student project that inspired ML classification and date extraction

## Enrichment Pipeline

Run in sequence:

```bash
# 1. OCR: Convert PDFs to Markdown (GPU required, uses Infinity-Parser-7B / Qwen2.5-VL)
bash scripts/ocr/process_pdfs.sh
# or directly:
python scripts/ocr/run_parser_simple.py --input kitlv_rnw_pdfs/ --output output_folders/

# 2. Classify documents and detect language
python scripts/enrichment/categorize.py
# Output: output_categorize.csv (8 document types + language)

# 3. (Optional) ML classification of undefined pages
python scripts/enrichment/ml_classify.py --all
# Output: output_classification.csv (ML-classified pages)

# 4. Extract music references with Discogs enrichment
python scripts/extraction/extract_music_references.py
# Output: data/extraction/music_references_enriched.jsonl

# 5. Analysis notebooks
jupyter notebook notebooks/
```

## Data Flow

```
kitlv_rnw_pdfs/                    → raw source PDFs (1950–1966)
    ↓ run_parser_simple.py
output_folders/                    → 226K markdown files (one per page)
    ↓ categorize.py
output_categorize.csv              → 8 document types + language
    ↓ ml_classify.py (optional)
output_classification.csv          → ML-classified undefined pages
    ↓ extract_music_references.py
data/extraction/music_references_enriched.jsonl → Music metadata + Discogs enrichment
```

## Directory Structure

```
wereldomroep/
├── scripts/
│   ├── ocr/              # OCR pipeline
│   ├── enrichment/       # Data enrichment (categorization, sampling)
│   ├── extraction/       # Music reference extraction
│   ├── publication/      # Dataset release scripts
│   └── utils/            # Utility scripts
├── data/
│   ├── extraction/       # Extracted music references and enrichment data
│   └── publication/      # Dataset release files (examples, codebook)
├── notebooks/
│   ├── enrichment/       # Discogs enrichment analysis
│   ├── analysis/         # Cultural evolution, Bayesian models
│   └── corpus/           # Corpus characterization
├── evaluation/           # Evaluation suites
│   ├── ocr/              # OCR quality evaluation (scripts, samples, results)
│   └── extraction/       # Music extraction evaluation
├── figures/              # Publication figures
├── RNW-main/             # Student project (git submodule)
└── archive/              # Archived samples
```

## Key Scripts

### OCR Pipeline (`scripts/ocr/`)
- **`run_parser_simple.py`** ✅ — Convert PDF → Markdown via Infinity-Parser-7B (Qwen2.5-VL, 200 DPI)
- **`process_pdfs.sh`** ✅ — Wrapper with resume logic (skips processed PDFs)

### Enrichment (`scripts/enrichment/`)
- **`categorize.py`** ✅ — Rule-based classification into 8 document types + language detection (nl/en/id/es)
  - Fuzzy regex (1 Levenshtein edit distance)
  - Uses `py3langid` with multiprocessing
  - Output: `output_categorize.csv`
- **`ml_classify.py`** ✅ — ML classification of undefined pages (2-stage: ComplementNB + LogisticRegression)
  - 96.2% accuracy on test set
  - Classifies into: draaiboek, nieuws, rubriek
  - Output: `output_classification.csv`
- **`sample_pages.py`** ✅ — Stratified sampling of "undefined" pages for manual review

### Music Extraction (`scripts/extraction/`)
- **`extract_music_references.py`** ✅ — Extract music references with LLM
  - Scans for MUZIEKPROGRAMMA sections
  - Extracts title, composers, artists, label, catalog numbers
  - Output: `data/extraction/music_references_enriched.jsonl` (original, deprecated)
- **`patch_music_dates_from_csv.py`** ✅ — Patch music records with rnw_pages_csv.csv dates
  - Updates music references from 87% → 96.7% date precision
  - Output: `data/extraction/music_references_enriched_v2.jsonl` ⭐ **Use this**
- **`discogs_enrichment.py`** ✅ — Discogs API matching and enrichment
- **`normalise.py`** ✅ — Artist name and title normalization
- **`extract_page_dates_v3.py`** ✅ — Bidirectional fill date extraction (94.8% precision, fallback)
- **`extract_centraal_draaiboek_only.py`** — Extract only from Centraal Draaiboek pages

### OCR Evaluation (`evaluation/ocr/scripts/`)
- **`evaluate_transcriptions.py`** ✅ — Compute OCR error rates (WER, CER)
- **`select_ocr_evaluation_sample.py`** ✅ — Sample pages for OCR evaluation
- **`prepare_ocr_comparison.py`** ✅ — Generate side-by-side comparisons

### Music Extraction Evaluation (`evaluation/extraction/scripts/`)
- **`sample_extraction.py`** ✅ — Stratified sampling for extraction quality evaluation
- **`sample_matching.py`** ✅ — Stratified sampling for Discogs matching evaluation
- **`calculate_metrics.py`** ✅ — Compute evaluation metrics from annotations

### Utilities (`scripts/utils/`)
- **`patch_cultural_evolution.py`** — Inject cultural evolution cells into notebooks
- **`install_deps.sh`** — Dependency installer

## Data Files

### Source Data
- **`kitlv_rnw_pdfs/`** — Raw PDF scans (gitignored, large)
- **`output_folders/`** — OCR output: 226K markdown files (gitignored, ~9GB)

### Enriched Data
- **`output_categorize.csv`** (8.5MB) — Basic enrichment: document type + language
- **`rnw_pages_csv.csv`** (65MB) — ⭐ **AUTHORITATIVE SOURCE for dates** (96.7% day-precise)
  - Generated by RNW-main 3-step pipeline (extract → verify → bidirectional fill)
  - Includes manual corrections by student researcher
  - Broadcast dates: 218,968 day-precise / 226,359 total pages
  - Line-level weighted language distributions
  - **Always use this file for date information** (see docs/DATE_EXTRACTION_METHODS.md)

### Samples
- **`sampled_pages_400_undefined/`** — 400 "undefined" pages for manual review
- **`archive/`** — Old samples (archived, not in active use)

### Evaluation
- **`evaluation/ocr/`** — OCR quality evaluation against gold standard
  - `results.json` — Error rates (WER, CER)
  - `sample/` — 50 sampled pages (symlinks)
  - `comparison/` — OCR vs manual transcriptions
  - `goldstandard/` — Gold standard transcriptions
- **`evaluation/extraction/`** — Music extraction quality evaluation
  - `extraction_sample_annotated.csv` — Annotated extraction quality
  - Annotation guides and interactive tools

## Analysis Notebooks

**Note:** These may be moved to a separate `rnw-analysis` repository in the future.

- **`analysis_enriched.ipynb`** — Discogs metadata matching, genre/style/geographic analysis
- **`cultural_evolution.ipynb`** — 5 cultural metrics: adoption speed, Shannon entropy, song lifespan, turnover, style succession
- **`bayesian_analysis.ipynb`** — Probabilistic modeling
- **`corpus_characterisation.ipynb`** — OCR quality, page type distributions, temporal coverage

## Environment

API keys are stored in `.env`:
- `OPENAI_API_KEY`
- `DISCOGS_TOKEN`
- `SURF_API_KEY` / `UVA_API_KEY` (Dutch research library services)
- `DEFAULT_PROVIDER` — set to `"surf"` or `"uva"`

Key dependencies: `py3langid`, `tqdm`, `multiprocess`, `regex`, `pandas`, `numpy`, `scipy`, `pdf2image`, `transformers`, `torch`, `discogs-client`, `sklearn`, `spacy`

## Date Extraction — Important Notes

**RNW-main Method (96.7% precision):**
- The `rnw_pages_csv.csv` file contains dates from a 3-step pipeline:
  1. **Extract:** Fuzzy regex (1 edit distance) + spaCy NER (`nl_core_news_md`) on dagrapport pages (first 7 lines) → per-page JSON files in `results/dagrapport/YYYY/MM/`. Manual edits to JSON files are preserved across re-runs.
  2. **Verify:** Monotonicity check (dates must be non-decreasing across pages sorted by page number within each month) + coverage check (lists calendar days with no dagrapport in 1950–1966). Flags 173 out-of-order dates and 53 missing days (0.86%). Student manually corrects the JSON files.
  3. **Backfill:** Assigns dagrapport dates to surrounding pages. Pages before the first dagrapport in a month are backfilled with that dagrapport's date.
- GitHub: https://github.com/Herbje/RNW.git (notebooks/get_dates/)

**Our Replication:**
- `extract_page_dates_v3.py` achieves 94.8% (step 1 + step 3, missing manual fixes)
- Always prefer `rnw_pages_csv.csv` as authoritative source

See [docs/DATE_EXTRACTION_METHODS.md](docs/DATE_EXTRACTION_METHODS.md) for full comparison.

## Current Status (2026-05-22)

- ✅ **Phase 1-2 Complete:** Cleaned up old files, moved radio_flow to separate repository
- ✅ **OCR Pipeline:** Production-ready
- ✅ **Basic Enrichment:** `categorize.py` production-ready
- ✅ **Date Extraction:** RNW-main method documented, music references patched to 96.7%
- ✅ **ML Classification:** Extracted from RNW-main
- 🔄 **TODO:** Extract text quality metrics from RNW-main
- 🔄 **TODO:** Extract Discogs enrichment logic from notebooks

See [RESTRUCTURING_PLAN.md](RESTRUCTURING_PLAN.md) for detailed roadmap.

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **data enrichment pipeline** for historical radio broadcast archives from **Radio Nederland Wereldomroep (RNW)** (1950–1966). The pipeline extracts PDF documents, classifies them by type, enriches them with metadata (dates, Discogs matching, text metrics), and prepares data for cultural analysis.

**Repository focus:** Data enrichment and description only. Analysis pipelines are in separate repositories.

## Related Repositories

- **[RNW-main](RNW-main/)** (git submodule) — Student project with ML classification, date extraction, linguistic analysis
- **[rnw-radio-flow](../rnw-radio-flow/)** — Event-flow analysis pipeline (embedding-based novelty detection)

## Enrichment Pipeline

Run in sequence:

```bash
# 1. OCR: Convert PDFs to Markdown (GPU required, uses Infinity-Parser-7B / Qwen2.5-VL)
bash process_pdfs.sh
# or directly:
python run_parser_simple.py --input kitlv_rnw_pdfs/ --output output_folders/

# 2. Classify documents and detect language
python categorize.py
# Output: output_categorize.csv (8 document types + language)

# 3. [TODO] Extract broadcast dates from dagrapport pages
# python scripts/enrichment/extract_dates.py
# Output: Adds 'broadcast_date' column to output_categorize.csv

# 4. [TODO] ML classification with confidence scores
# python scripts/enrichment/ml_classify.py
# Output: Adds ML predictions + confidence scores to output_categorize.csv

# 5. [TODO] Discogs enrichment (match songs to Discogs database)
# python scripts/enrichment/discogs_enrichment.py
# Output: data/enriched/discogs_matches.csv

# 6. Validation notebooks
jupyter notebook
```

## Data Flow

```
kitlv_rnw_pdfs/                → raw source PDFs (1950–1966)
    ↓ run_parser_simple.py
output_folders/                → 226K markdown files (one per page)
    ↓ categorize.py
output_categorize.csv          → 8 document types + language
    ↓ extract_dates.py [TODO]
    ↓ ml_classify.py [TODO]
data/enriched/full_enriched.csv → All enrichments combined [TODO]
    ↓ discogs_enrichment.py [TODO]
data/enriched/discogs_matches.csv → Discogs metadata [TODO]
```

## Key Scripts

### OCR Pipeline
- **`run_parser_simple.py`** — Convert PDF → Markdown via Infinity-Parser-7B (Qwen2.5-VL, 200 DPI)
- **`process_pdfs.sh`** — Wrapper with resume logic (skips processed PDFs)

### Enrichment Scripts
- **`categorize.py`** ✅ — Rule-based classification into 8 document types + language detection (nl/en/id/es)
  - Fuzzy regex (1 Levenshtein edit distance)
  - Uses `py3langid` with multiprocessing
  - Output: `output_categorize.csv`

- **`extract_dates.py`** [TODO] — Extract broadcast dates from dagrapport pages
  - 3 regex methods + spaCy NER fallback
  - Based on RNW-main's date extraction logic

- **`ml_classify.py`** [TODO] — ML classification with confidence scores
  - Stage 1: TF-IDF + Complement Naive Bayes (93.7% accuracy)
  - Stage 2: Logistic Regression (text + layout features, 96.2% accuracy)
  - Extracts page dimensions, RGB colors from PDFs
  - Based on RNW-main's classification pipeline

- **`discogs_enrichment.py`** [TODO] — Match songs to Discogs database
  - Genre, style, geographic origin mapping
  - Release year extraction
  - Based on `analysis_enriched.ipynb` logic

### Evaluation
- **`evaluate_transcriptions.py`** — Compute OCR error rates (WER, CER)
- **`select_ocr_evaluation_sample.py`** — Sample pages for OCR evaluation
- **`prepare_ocr_comparison.py`** — Generate side-by-side comparisons

### Sampling
- **`sample_pages.py`** — Stratified sampling of "undefined" pages for manual review

## Data Files

### Source Data
- **`kitlv_rnw_pdfs/`** — Raw PDF scans (gitignored, large)
- **`output_folders/`** — OCR output: 226K markdown files (gitignored, ~9GB)

### Enriched Data
- **`output_categorize.csv`** (8.5MB) — Basic enrichment: document type + language
- **`rnw_pages_csv.csv`** (65MB) — **Already includes dates!** Output from RNW-main full pipeline with:
  - Broadcast dates extracted
  - Line-level weighted language distributions
  - More detailed than `output_categorize.csv`

### Samples
- **`sampled_pages_400_undefined/`** — 400 "undefined" pages for manual review
- **`archive/`** — Old samples (archived, not in active use)

### Evaluation
- **`evaluation/`** — OCR quality evaluation against gold standard
- **`ocr_evaluation_results.json`** — Error rates (WER, CER)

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

## Current Status (2026-05-11)

- ✅ **Phase 1-2 Complete:** Cleaned up old files, moved radio_flow to separate repository
- ✅ **OCR Pipeline:** Production-ready
- ✅ **Basic Enrichment:** `categorize.py` production-ready
- 🔄 **TODO:** Extract ML classification from RNW-main
- 🔄 **TODO:** Extract text quality metrics from RNW-main
- 🔄 **TODO:** Extract Discogs enrichment logic from notebooks
- 🔄 **TODO:** Restructure directory layout for enrichment focus

See [RESTRUCTURING_PLAN.md](RESTRUCTURING_PLAN.md) for detailed roadmap.

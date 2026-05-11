# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a research data analysis project processing historical radio broadcast archives from **Radio Nederland Wereldomroep (RNW)** (1950–1966). The pipeline extracts PDF documents, classifies them by type, and analyzes cultural evolution in music programming.

## Pipeline Execution

Run in sequence:

```bash
# 1. OCR: Convert PDFs to Markdown (GPU required, uses Infinity-Parser-7B / Qwen2.5-VL)
bash process_pdfs.sh
# or directly:
python run_parser_simple.py --input kitlv_rnw_pdfs/kitlv_rnw_pdfs/ --output output_folders/

# 2. Classify documents and detect language
python categorize.py
# Output: output_categorize.csv

# 3. Sample "undefined" pages for manual review
python sample_pages.py
# Output: sampled_pages_400_undefined/ + sampled_pages_400_undefined.json

# 4. Open analysis notebooks
jupyter notebook
```

## Architecture & Data Flow

```
kitlv_rnw_pdfs/           → raw source PDFs (1950–1966 broadcast archives)
run_parser_simple.py       → OCR via Infinity-Parser-7B (Qwen2.5-VL, 200 DPI)
output_folders/            → per-PDF Markdown files, one per page
categorize.py              → fuzzy regex + language detection → output_categorize.csv
sample_pages.py            → stratified sampling of "undefined" pages → sampled_pages_400_undefined/
*.ipynb                    → analysis notebooks (Discogs enrichment, cultural evolution, Bayesian)
```

## Key Modules

**`categorize.py`**
- Classifies each Markdown page into: `avond_draaiboek`, `draaiboek`, `dagrapport`, `technische_dienst`, `muziek_programma`, `nieuws`, `rubriek`, `undefined`
- Strips Markdown fences before pattern matching
- Fuzzy regex with 1 Levenshtein edit distance tolerance
- Language detection in nl/en/id/es using `py3langid`; uses parallel processing via `multiprocess`

**`run_parser_simple.py`**
- Converts PDF pages to images (200 DPI via `pdf2image`), sends to local Qwen2.5-VL model
- Outputs one `.md` file per page, organized by PDF name in `output_folders/`
- `process_pdfs.sh` wraps this with resume logic (skips already-processed PDFs)

**`sample_pages.py`**
- Proportional + stratified sampling of "undefined" pages across year-month periods
- Extracts page images at 150 DPI for manual review

**Analysis Notebooks**
- `analysis_enriched.ipynb` — Discogs metadata matching, genre/style/geographic analysis
- `cultural_evolution.ipynb` — adoption speed, Shannon entropy (playlist diversity), song lifespan, repertoire turnover, style succession (Rock & Roll vs. Swing)
- `bayesian_analysis.ipynb` — probabilistic modeling

## Environment

API keys are stored in `.env`:
- `OPENAI_API_KEY`
- `DISCOGS_TOKEN`
- `SURF_API_KEY` / `UVA_API_KEY` (Dutch research library services)
- `DEFAULT_PROVIDER` — set to `"surf"` or `"uva"`

No `requirements.txt` exists; key dependencies: `py3langid`, `tqdm`, `multiprocess`, `regex`, `pandas`, `numpy`, `scipy`, `pdf2image`, `transformers`, `torch`, `discogs-client`.

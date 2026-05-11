# Repository Overview & Organization Plan

## Current Status
This repository combines data enrichment pipelines, analysis notebooks, and multiple experimental approaches for analyzing Radio Nederland Wereldomroep (RNW) broadcast archives (1950-1966).

---

## Directory & File Structure

### 📁 Core Data Folders

| Folder | Size | Purpose | Status |
|--------|------|---------|--------|
| `kitlv_rnw_pdfs/` | Large | Raw PDF scans from KITLV archive | **Keep** - Source data |
| `output_folders/` | ~9GB | OCR output: 226K markdown files organized by date | **Keep** - Primary dataset |
| `output_categorize.csv` | 8.5MB | Page-level classification + language detection | **Keep** - Core enrichment |
| `rnw_pages_csv.csv` | 65MB | Flattened page data (source unclear) | **Review** - May be redundant |

### 📁 Student Project (RNW-main)

**Source:** [Herbje/RNW on GitHub](https://github.com/Herbje/RNW)
**Status:** Git submodule (as of 2026-05-11)

The student project provides:
- **Categorization:** Rule-based document classification (draaiboek, dagrapport, etc.)
- **Date extraction:** Extracts broadcast dates from dagrapport pages
- **Language analysis:** Multi-language detection (nl/en/id/es)
- **Basic statistics:** Type-token ratio, word frequency

**Structure:**
```
RNW-main/
├── notebooks/
│   ├── categorize.ipynb          → Classify pages (adapted → categorize.py)
│   ├── classify/                 → ML classification (step 1-2)
│   ├── get_dates/                → Date extraction (step 1-3)
│   └── analyze/                  → Language plots, TTR, word frequency
├── requirements.txt              → py3langid, tqdm, multiprocess, regex
└── README.md
```

**Integration status:**
- ✅ `categorize.py` — Standalone extraction from RNW-main's categorize.ipynb
- ❌ ML classification — Not integrated
- ❌ Date extraction — Not integrated
- ❌ Analysis notebooks — Not integrated

### 📁 Radio Flow Pipeline

**Location:** `radio_flow/`
**Purpose:** Embedding-based event-flow analysis (Wevers et al. 2021 methodology)

**Status:** Infrastructure complete, implementations TODO

Planned pipeline:
```
Stage 0: LLM extraction → items_raw.jsonl (individual broadcast items)
Stage A: Ingest → items.parquet
Stage B: Embedding (LaBSE) → embeddings.parquet
Stage C: Item-level flow metrics → item_flow.parquet
Stage D: Day-level JS divergence → day_flow.parquet
Stage E: Week-level patterns → week_analysis.parquet
Stage F: Transition analysis → transition_analysis.parquet
```

**Key files:**
- `radio_flow_pipeline.py` — CLI dispatcher for running stages
- `radio_flow/README.md` — Comprehensive documentation
- `radio_flow/config.yaml` — Configuration for all stages
- `radio_flow/stages/` — Stage implementations (mostly TODO)
- `radio_flow/utils/` — Checkpointing, date parsing, text processing, flow metrics

**Dependencies:**
- `/tmp/INF-MLLM/Infinity-Parser/assets/extraction` (symlinked to `assets/extraction`)

### 📊 Analysis Notebooks

| Notebook | Purpose | Dependencies |
|----------|---------|--------------|
| `analysis_enriched.ipynb` | **Discogs enrichment** + genre/style/geographic analysis | Discogs API, output_categorize.csv |
| `cultural_evolution.ipynb` | 5 metrics: adoption speed, Shannon entropy, lifespan, turnover, style succession | Enriched data from analysis_enriched.ipynb |
| `bayesian_analysis.ipynb` | Probabilistic modeling of cultural trends | scipy, pymc? |
| `bayesian_regression.ipynb` | Regression models (unclear difference from above) | scipy |
| `corpus_characterisation.ipynb` | OCR quality, page type distributions, temporal coverage | output_categorize.csv |

**Key script:**
- `patch_cultural_evolution.py` — Injects cultural evolution analysis cells into `analysis_enriched.ipynb`

### 🔍 OCR Evaluation

**Purpose:** Validate OCR quality against gold standard transcriptions

| File/Folder | Purpose |
|-------------|---------|
| `ocr_evaluation_sample/` | 50 pages selected for manual transcription |
| `ocr_evaluation_comparison/` | Side-by-side OCR vs. gold standard |
| `ocr-goldstandard/` | Manual transcriptions (gold standard) |
| `ocr_evaluation_sample_50.json` | Sample metadata |
| `ocr_evaluation_results.json` | Evaluation metrics (WER, CER, etc.) |
| `OCR_EVALUATION_README.md` | Methodology documentation |
| `select_ocr_evaluation_sample.py` | Sampling script |
| `prepare_ocr_comparison.py` | Generate comparison views |
| `evaluate_transcriptions.py` | Compute error rates |

### 📄 Core Scripts

| Script | Purpose | Status |
|--------|---------|--------|
| `categorize.py` | Classify pages into 8 document types + detect language | ✅ Production-ready |
| `run_parser_simple.py` | OCR PDFs → Markdown via Infinity-Parser (Qwen2.5-VL) | ✅ Production-ready |
| `process_pdfs.sh` | Wrapper for `run_parser_simple.py` with resume logic | ✅ Production-ready |
| `sample_pages.py` | Stratified sampling of "undefined" pages for review | ✅ Complete |
| `radio_flow_pipeline.py` | Radio flow analysis pipeline runner | 🔄 Infrastructure only |
| `patch_cultural_evolution.py` | Injects cells into `analysis_enriched.ipynb` | ✅ Utility script |
| `install_deps.sh` | Dependency installer | ✅ Utility |

### 🗑️ Cleanup Candidates

| Item | Reason | Action |
|------|--------|--------|
| `sampled_pages/` | Old sample (replaced by `sampled_pages_400_undefined/`) | **DELETE** |
| `sampled_pages_200.json`, `sampled_pages_200.txt` | Old samples | **DELETE** |
| `RNW-main.zip`, `RNW-1.0.0.zip` | Now a git submodule | **DELETE** |
| `discogs_enrichment.log` | 36MB debug log | **DELETE** or move to gitignore |
| `rnw_pages_csv.csv` | 65MB - purpose unclear, possibly redundant | **REVIEW** first |

### 📈 Output Files

| File | Size | Purpose |
|------|------|---------|
| `figures/fig1_rockroll_vs_swing_share_vs_absolute.png` | 178KB | Style succession visualization |
| `figures/fig2_indonesian_decline_robustness.png` | 188KB | Repertoire origin analysis |
| `figures/captions.md` | 1KB | Figure captions |

---

## Data Flow: How Everything Connects

### Phase 1: OCR & Classification
```
kitlv_rnw_pdfs/               (PDF scans)
    ↓ run_parser_simple.py
output_folders/               (226K markdown files)
    ↓ categorize.py
output_categorize.csv         (8 document types + language)
```

### Phase 2: Enrichment & Analysis
```
output_categorize.csv
    ↓ analysis_enriched.ipynb (Discogs API matching)
enriched dataset (in-memory DataFrame)
    ↓ cultural_evolution.ipynb
5 cultural evolution metrics
    ↓ bayesian_analysis.ipynb
probabilistic models
    ↓ figures/
publication-ready visualizations
```

### Phase 3 (Future): Radio Flow Analysis
```
output_folders/ (filtered via output_categorize.csv)
    ↓ radio_flow Stage 0 (LLM extraction)
items_raw.jsonl
    ↓ Stages A-F
item_flow.parquet, day_flow.parquet, transition_analysis.parquet
    ↓ validation + visualization
flow analysis report
```

---

## RNW-main Integration Opportunities

The student project contains useful logic not yet integrated:

### 1. ML Classification (`classify/`)
- **What:** Random forest classifier to improve categorization beyond regex
- **Integration:** Run as post-processing step after `categorize.py`
- **Value:** Higher accuracy for ambiguous pages

### 2. Date Extraction (`get_dates/`)
- **What:** Extract broadcast dates from dagrapport pages
- **Integration:** Add date column to `output_categorize.csv`
- **Value:** Temporal analysis without filename parsing

### 3. Analysis Notebooks (`analyze/`)
- **What:** Language distribution, type-token ratio, word frequency
- **Integration:** Merge insights into `corpus_characterisation.ipynb`
- **Value:** More comprehensive corpus statistics

---

## Recommended Organization

### Option A: Keep Current Structure (Minimal Cleanup)
```
wereldomroep/
├── data/                      ← Create new folder
│   ├── raw/                   ← Move kitlv_rnw_pdfs/ here
│   ├── ocr/                   ← Symlink to output_folders/
│   └── enriched/              ← output_categorize.csv, future enriched CSVs
├── notebooks/                 ← Move all .ipynb here
│   ├── enrichment/
│   ├── analysis/
│   └── evaluation/
├── scripts/                   ← Move all .py here
│   ├── ocr/
│   ├── enrichment/
│   └── evaluation/
├── radio_flow/                ← Keep as-is
├── RNW-main/                  ← Git submodule
├── evaluation/                ← OCR evaluation results
├── figures/
└── README.md
```

### Option B: Separate Data Enrichment Repo (Your Goal)
```
wereldomroep/                  ← This repo: enrichment + description
├── enrichment/
│   ├── discogs_matching.py    ← Extract from analysis_enriched.ipynb
│   ├── genre_classification.py
│   └── geographic_mapping.py
├── data/
│   ├── output_categorize.csv  ← From categorize.py
│   └── enriched/              ← All enriched datasets (CSV/parquet)
├── notebooks/
│   ├── discogs_enrichment_demo.ipynb
│   └── enrichment_validation.ipynb
├── README.md                  ← Focus on enrichment pipeline
└── CLAUDE.md                  ← Update with enrichment focus

rnw-analysis/                  ← New repo: research analysis
├── cultural_evolution/
├── bayesian_models/
├── radio_flow/
└── figures/

rnw-ocr/                       ← Separate repo: OCR pipeline
├── run_parser_simple.py
├── categorize.py
├── evaluation/
└── README.md
```

---

## Next Steps: Your Decision

**Questions to clarify your goal:**

1. **Scope:** Do you want this repo to be:
   - A) Data enrichment pipeline ONLY (Discogs, genre, geography)
   - B) Enrichment + analysis (current state)
   - C) Everything (current + radio_flow)

2. **RNW-main usage:**
   - Integrate specific notebooks (which ones?)
   - Keep as reference only (git submodule)
   - Extract and adapt key functions

3. **radio_flow/:**
   - Keep in this repo (large scope)
   - Move to separate research repo
   - Delete (not needed)

4. **Cleanup priority:**
   - Start with safe deletions (old samples, zips)
   - Restructure folders (Option A)
   - Split into multiple repos (Option B)

**I can help you implement any of these options. What's your preference?**

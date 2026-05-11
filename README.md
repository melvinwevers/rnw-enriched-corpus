# RNW Data Enrichment Pipeline

**Data enrichment and description for Radio Nederland Wereldomroep (RNW) broadcast archives (1950–1966)**

This repository provides tools to extract, classify, and enrich historical radio broadcast documentation from the KITLV archives. The pipeline processes 226K pages of broadcast logs, extracting structured metadata for cultural and historical analysis.

---

## 🎯 Project Scope

**Focus:** Data enrichment and preparation for analysis
- ✅ OCR: PDF → structured markdown
- ✅ Classification: Document type + language detection
- ✅ Music extraction: Song metadata with LLM
- ✅ Integration: Links to RNW-main for dates/ML classification

**Out of scope:** Analysis pipelines moved to separate repositories
- [rnw-radio-flow](../rnw-radio-flow/) — Event-flow analysis (embedding-based)
- Cultural evolution analysis — In this repo's notebooks (may move later)

---

## 🗂️ Repository Structure

```
wereldomroep/
├── scripts/
│   ├── ocr/              # PDF → Markdown pipeline
│   ├── enrichment/       # Document classification, sampling
│   ├── evaluation/       # OCR quality assessment
│   └── utils/            # Miscellaneous tools
├── notebooks/
│   ├── enrichment/       # Discogs metadata analysis
│   ├── analysis/         # Cultural evolution, Bayesian models
│   └── corpus/           # Corpus characterization
├── assets/extraction/    # Music reference extraction (symlink)
├── evaluation/           # OCR evaluation data
├── figures/              # Publication figures
├── RNW-main/             # Student project (git submodule)
└── archive/              # Archived samples
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- GPU (16GB+ VRAM) for OCR
- Infinity-Parser environment (for OCR)
- API keys (Discogs, SURF/UVA) in `.env`

### Installation

```bash
# Clone repository
git clone <repository-url>
cd wereldomroep

# Initialize submodule
git submodule update --init --recursive

# Install dependencies
bash scripts/utils/install_deps.sh

# Set up environment variables
cp .env.example .env
# Edit .env with your API keys
```

---

## 📋 Usage

### Option A: Quick Pipeline (Basic Enrichment)

Fast classification without dates or ML (5 minutes):

```bash
# 1. OCR (if not done already)
bash scripts/ocr/process_pdfs.sh

# 2. Quick classification
python scripts/enrichment/categorize.py
# Output: output_categorize.csv (8 document types + language)

# 3. Optional: Sample undefined pages for review
python scripts/enrichment/sample_pages.py

# 4. Optional: Extract music references
python assets/extraction/extract_music_references.py
# Output: music_references_enriched.jsonl
```

**Use when:** Prototyping, testing, or you don't need dates/ML confidence.

---

### Option B: Full Pipeline (Complete Enrichment)

Comprehensive enrichment with dates, ML classification, and text metrics:

```bash
# 1. OCR (same as above)
bash scripts/ocr/process_pdfs.sh

# 2. Run RNW-main full pipeline (dates + ML + text metrics)
cd RNW-main/
pip install -r requirements.txt

# Run notebooks in sequence:
jupyter notebook notebooks/categorize.ipynb          # Classification
jupyter notebook notebooks/classify/step_1_get_features.ipynb
jupyter notebook notebooks/classify/step_2_classification.ipynb
jupyter notebook notebooks/get_dates/step_1_extract_dates.ipynb
jupyter notebook notebooks/get_dates/step_2_verify.ipynb
jupyter notebook notebooks/get_dates/step_3_add_dates.ipynb

# Output: rnw_pages_csv.csv (with dates, ML scores, detailed language info)

# 3. Return to wereldomroep for music extraction
cd ..
python assets/extraction/extract_music_references.py

# 4. Run analysis notebooks
jupyter notebook notebooks/enrichment/analysis_enriched.ipynb
jupyter notebook notebooks/analysis/cultural_evolution.ipynb
```

**Use when:** Publication-quality research requiring dates and ML confidence scores.

**Output:** `rnw_pages_csv.csv` (65MB) with:
- Broadcast dates
- ML classification confidence scores (96.2% accuracy)
- Detailed line-level language distributions
- Text quality metrics

See [RNW_INTEGRATION_GUIDE.md](RNW_INTEGRATION_GUIDE.md) for detailed comparison.

---

## 📊 Data Flow

```
┌─────────────────────────────────────────────────────────┐
│                    OCR STAGE                            │
│  kitlv_rnw_pdfs/ → scripts/ocr/ → output_folders/      │
│                   (226K markdown files)                  │
└───────────────────────┬─────────────────────────────────┘
                        │
              ┌─────────┴─────────┐
              │                   │
     ┌────────▼────────┐  ┌──────▼──────────────────┐
     │  Quick Path     │  │  Full Path              │
     │  (5 minutes)    │  │  (4-6 hours)            │
     └────────┬────────┘  └──────┬──────────────────┘
              │                  │
     categorize.py        RNW-main notebooks
              │                  │
              ▼                  ▼
  output_categorize.csv   rnw_pages_csv.csv
  (basic, no dates)       (full: dates, ML, lang)
              │                  │
              └──────────┬───────┘
                         │
                ┌────────▼────────┐
                │  MUSIC          │
                │  EXTRACTION     │
                │  (LLM-based)    │
                └────────┬────────┘
                         │
                         ▼
           music_references_enriched.jsonl
                         │
                ┌────────▼────────┐
                │  ANALYSIS       │
                │  - Discogs      │
                │  - Cultural evo │
                │  - Bayesian     │
                └─────────────────┘
```

---

## 🔑 Key Scripts

### OCR Pipeline (`scripts/ocr/`)

**`run_parser_simple.py`**
- Converts PDF pages to markdown using Infinity-Parser-7B (Qwen2.5-VL)
- Processes at 200 DPI, outputs one `.md` file per page
- Requires GPU with 16GB+ VRAM

**`process_pdfs.sh`**
- Wrapper script with resume logic
- Automatically skips already-processed PDFs
- Logs progress to `output_folders/processing.log`

### Enrichment (`scripts/enrichment/`)

**`categorize.py`**
- Rule-based classification into 8 document types:
  - `avond_draaiboek`, `draaiboek`, `dagrapport`, `technische_dienst`
  - `muziek_programma`, `nieuws`, `rubriek`, `undefined`
- Language detection: nl/en/id/es using `py3langid`
- Fuzzy regex (1 Levenshtein edit distance tolerance)
- Parallel processing (CPU-1 workers)
- Output: `output_categorize.csv`

**`sample_pages.py`**
- Stratified sampling of "undefined" pages for manual review
- Proportional allocation by year-month period
- Extracts page images at 150 DPI
- Output: `sampled_pages_400_undefined/` + JSON metadata

### Music Extraction (`assets/extraction/`)

**`extract_music_references.py`**
- Scans for MUZIEKPROGRAMMA sections in broadcast logs
- Uses SURF LLM (text-only) to extract structured music metadata:
  - Title, composers, artists
  - Record label, catalog number, W.O. archive number
  - Broadcast time
- Fuzzy regex with 2-character tolerance
- Async processing: 2 concurrent requests, 1s delay
- Output: `music_references_enriched.jsonl`

**Runtime:** ~7 hours for 50K pages

### Evaluation (`scripts/evaluation/`)

**`evaluate_transcriptions.py`**
- Computes OCR error rates: Word Error Rate (WER), Character Error Rate (CER)
- Compares OCR output against gold standard transcriptions
- Output: `ocr_evaluation_results.json`

**`select_ocr_evaluation_sample.py`**
- Samples 50 pages for manual transcription
- Stratified by document type and year
- Output: `ocr_evaluation_sample/`

**`prepare_ocr_comparison.py`**
- Generates side-by-side OCR vs. gold standard comparisons
- Output: `ocr_evaluation_comparison/`

See [OCR_EVALUATION_README.md](OCR_EVALUATION_README.md) for methodology.

---

## 📁 Data Files

### Source Data (gitignored)
- **`kitlv_rnw_pdfs/`** — Raw PDF scans from KITLV archive (~50GB)
- **`output_folders/`** — OCR output: 226K markdown files (~9GB)

### Enriched Data
- **`output_categorize.csv`** (8.5MB) — Quick enrichment: document type + language
- **`rnw_pages_csv.csv`** (65MB) — Full enrichment from RNW-main:
  - Broadcast dates extracted
  - ML classification with confidence scores
  - Line-level weighted language distributions

### Music Data
- **`music_references_enriched.jsonl`** — ~72K music references with metadata

### Samples
- **`sampled_pages_400_undefined/`** — 400 undefined pages for manual review
- **`archive/`** — Old samples (not in active use)

### Evaluation
- **`evaluation/ocr/`** — OCR quality evaluation
- **`ocr_evaluation_results.json`** — WER/CER metrics

---

## 🔗 Related Repositories

### RNW-main (Git Submodule)
**Source:** [Herbje/RNW on GitHub](https://github.com/Herbje/RNW)

Student project providing:
- Date extraction from dagrapport pages
- ML classification (96.2% accuracy)
- Text analysis: type-token ratio, word frequency

**Integration:** Use RNW-main for foundational enrichment, wereldomroep for domain-specific features.

### rnw-radio-flow
**Location:** `/home/melvin/projects/rnw-radio-flow/`

Event-flow analysis pipeline using embedding-based novelty detection (Wevers et al. 2021 methodology).

**Status:** Infrastructure complete, stage implementations pending.

---

## 🔧 Environment

### API Keys (`.env`)
```bash
OPENAI_API_KEY=your_key_here
DISCOGS_TOKEN=your_token_here
SURF_API_KEY=your_key_here
UVA_API_KEY=your_key_here
DEFAULT_PROVIDER=surf  # or "uva"
```

### Dependencies
- Core: `py3langid`, `tqdm`, `multiprocess`, `regex`, `pandas`, `numpy`, `scipy`
- OCR: `pdf2image`, `transformers`, `torch`
- Music: `discogs-client`
- ML (RNW-main): `sklearn`, `spacy` (with `nl_core_news_md`)

---

## 📖 Documentation

- **[CLAUDE.md](CLAUDE.md)** — Context for Claude Code (AI assistant)
- **[RNW_INTEGRATION_GUIDE.md](RNW_INTEGRATION_GUIDE.md)** — How to use RNW-main with wereldomroep
- **[REPO_OVERVIEW.md](REPO_OVERVIEW.md)** — Complete repository analysis
- **[RESTRUCTURING_PLAN.md](RESTRUCTURING_PLAN.md)** — Restructuring roadmap (historical)
- **[OCR_EVALUATION_README.md](OCR_EVALUATION_README.md)** — OCR quality methodology

---

## 📝 Analysis Notebooks

### Enrichment
**`notebooks/enrichment/analysis_enriched.ipynb`**
- Loads `music_references_enriched.jsonl` (72K records)
- Discogs metadata analysis
- Genre/style/geographic origin analysis
- Broadcast records and match rates by year

### Analysis
**`notebooks/analysis/cultural_evolution.ipynb`**
- 5 cultural evolution metrics:
  1. **Adoption speed** — Release-to-broadcast lag, by repertoire origin
  2. **Playlist diversity** — Shannon entropy (homogenization over time)
  3. **Song lifespan** — Years in active rotation
  4. **Repertoire turnover** — Annual churn rate
  5. **Style succession** — Rock & Roll vs. Swing displacement

**`notebooks/analysis/bayesian_analysis.ipynb`**
- Probabilistic modeling of cultural trends

**`notebooks/analysis/bayesian_regression.ipynb`**
- Regression models for temporal patterns

### Corpus
**`notebooks/corpus/corpus_characterisation.ipynb`**
- OCR quality assessment
- Page type distributions
- Temporal coverage analysis

---

## 🧪 Testing & Validation

### OCR Quality
- 50-page gold standard sample
- WER and CER computed against manual transcriptions
- See `evaluation/ocr/` and [OCR_EVALUATION_README.md](OCR_EVALUATION_README.md)

### Classification Accuracy
- RNW-main ML classifier: **96.2% accuracy**
- Quick classifier (`categorize.py`): ~93% accuracy (estimated)
- Test set from manually annotated documents

---

## 🤝 Contributing

This is a research project. For questions or collaboration:
- Open an issue
- Contact: Melvin Wevers (University of Amsterdam, ACHL)

---

## 📚 Citation

If you use this pipeline in your research, please cite:
- KITLV archive: *Radiouitzendingen Radio Nederland Wereldomroep (RNW), 1950-1966, 1969*
- RNW-main: [Herbje/RNW on GitHub](https://github.com/Herbje/RNW)

---

## 📄 License

[Add license information]

---

## 🎉 Acknowledgments

- **KITLV** for digitizing and providing the broadcast archives
- **RNW-main contributors** (Herbje et al.) for categorization and ML classification
- **Infinity-Parser** for OCR capabilities
- **SURF/UVA** for LLM API access

---

**Last updated:** 2026-05-11
**Repository status:** Production-ready for enrichment, analysis notebooks in active development

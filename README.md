# RNW Data Enrichment Pipeline

**Data enrichment and description for Radio Nederland Wereldomroep (RNW) broadcast archives (1950–1966)**

Pipeline to extract, classify, and enrich 226K pages of historical radio broadcast documentation from the KITLV archives.

---

## Quick Start

### Prerequisites
- Python 3.11+
- GPU (16GB+ VRAM) for OCR
- API keys in `.env` (Discogs, SURF/UVA)

### Installation

```bash
git clone <repository-url>
cd wereldomroep
pip install -r requirements.txt
cp .env.example .env  # Add your API keys
```

---

## Usage

### Full Pipeline

```bash
# 1. OCR: PDF → Markdown (GPU required)
bash scripts/ocr/process_pdfs.sh

# 2. Rule-based classification
python scripts/enrichment/categorize.py
# → output_categorize.csv (8 document types + language)

# 3. ML classification (optional, for undefined pages)
python scripts/enrichment/ml_classify.py --all
# → output_classification.csv (96.2% accuracy)

# 4. Extract music references
python scripts/extraction/extract_music_references.py
# → data/extraction/music_references_enriched.jsonl

# 5. Analysis
jupyter notebook notebooks/
```

---

## Repository Structure

```
wereldomroep/
├── scripts/
│   ├── ocr/                    # PDF → Markdown (Infinity-Parser-7B)
│   ├── enrichment/             # Classification, ML, sampling
│   ├── extraction/             # Music metadata extraction
│   ├── publication/            # Dataset release
│   └── utils/                  # Helper scripts
├── data/
│   ├── extraction/             # Music references (gitignored)
│   ├── ml_features/            # ML training features (gitignored)
│   ├── training/               # ML training annotations
│   └── publication/            # Dataset examples
├── evaluation/
│   ├── ocr/                    # OCR quality evaluation
│   └── extraction/             # Music extraction evaluation
├── notebooks/                  # Analysis notebooks
└── figures/                    # Publication figures
```

---

## Key Scripts

### OCR ([scripts/ocr/](scripts/ocr/))
- **`run_parser_simple.py`** — PDF → Markdown via Infinity-Parser-7B (Qwen2.5-VL, 200 DPI)
- **`process_pdfs.sh`** — Batch wrapper with resume logic

### Enrichment ([scripts/enrichment/](scripts/enrichment/))
- **`categorize.py`** — Rule-based classification into 8 types + language detection (nl/en/id/es)
- **`ml_classify.py`** — ML classification (ComplementNB + LogisticRegression, 96.2% accuracy)
- **`sample_pages.py`** — Stratified sampling for manual review

### Music Extraction ([scripts/extraction/](scripts/extraction/))
- **`extract_music_references.py`** — LLM-based extraction (title, artists, composers, labels)
- **`discogs_enrichment.py`** — Discogs API matching and genre enrichment
- **`normalise.py`** — Artist/title normalization
- **`extract_page_dates.py`** — Broadcast date extraction

---

## Data Flow

```
kitlv_rnw_pdfs/              → Raw PDF scans (32GB, gitignored)
    ↓ run_parser_simple.py
output_folders/              → 226K markdown files (1.2GB, gitignored)
    ↓ categorize.py
output_categorize.csv        → 8 document types + language
    ↓ ml_classify.py (optional)
output_classification.csv    → ML classifications
    ↓ extract_music_references.py
data/extraction/*.jsonl      → Music metadata (52MB, gitignored)
    ↓ notebooks/
figures/                     → Publication figures
```

---

## Outputs

### Classification
- **`output_categorize.csv`** (8.5MB) — Document types + language
- **`output_classification.csv`** — ML-classified undefined pages

### Music Data
- **`music_references_enriched.jsonl`** (~72K records) — Extracted music metadata
- **`artist_canonical.csv`**, **`title_canonical.csv`** — Normalized names
- **`artist_stats.csv`**, **`title_stats.csv`** — Usage statistics

### Evaluation
- **`evaluation/ocr/results.json`** — WER/CER metrics against gold standard
- **`evaluation/extraction/`** — Extraction quality annotations

---

## Document Types

**8 categories from regex classification:**
1. **`draaiboek`** — Broadcast schedule
2. **`centraal_draaiboek`** — Central broadcast schedule
3. **`dagrapport`** — Daily report
4. **`technische_dienst`** — Technical service report
5. **`muziek_programma`** — Music program
6. **`nieuws`** — News bulletin
7. **`rubriek`** — Program section
8. **`undefined`** — Unclassified (requires ML)

**Languages detected:** Dutch (nl), English (en), Indonesian (id), Spanish (es)

---

## Analysis Notebooks

- **`enrichment/analysis_enriched.ipynb`** — Discogs metadata analysis (genres, styles, geography)
- **`analysis/cultural_evolution.ipynb`** — 5 cultural metrics:
  1. Adoption speed (release-to-broadcast lag)
  2. Playlist diversity (Shannon entropy)
  3. Song lifespan
  4. Repertoire turnover
  5. Style succession (Rock & Roll vs. Swing)
- **`corpus/corpus_characterisation.ipynb`** — OCR quality, page distributions, temporal coverage

---

## Environment

### API Keys (`.env`)
```bash
OPENAI_API_KEY=your_key_here
DISCOGS_TOKEN=your_token_here
SURF_API_KEY=your_key_here
UVA_API_KEY=your_key_here
DEFAULT_PROVIDER=surf  # or "uva"
```

### Dependencies
- **Core:** `py3langid`, `tqdm`, `multiprocess`, `regex`, `pandas`, `numpy`
- **OCR:** `pdf2image`, `transformers`, `torch`, `Qwen2.5-VL`
- **ML:** `scikit-learn`, `PyPDF2`
- **Music:** `discogs-client`, `httpx`

---

## Documentation

- **[CLAUDE.md](CLAUDE.md)** — AI assistant context and pipeline guide
- **[abstract.md](abstract.md)** — Publication abstract
- **[rnw_data_paper.tex](rnw_data_paper.tex)** — LaTeX data paper

---

## Related Repositories

- **[rnw-radio-flow](../rnw-radio-flow/)** — Event-flow analysis (embedding-based novelty detection)

---

## Citation

If you use this pipeline, please cite:
- KITLV archive: *Radiouitzendingen Radio Nederland Wereldomroep (RNW), 1950-1966*

---

## Acknowledgments

- **KITLV** for digitizing the broadcast archives
- **Infinity-Parser** for OCR capabilities
- **SURF/UVA** for LLM API access

---

**Last updated:** 2026-05-20
**Status:** Production-ready

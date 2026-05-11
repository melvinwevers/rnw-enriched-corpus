# Restructuring Plan: Data Enrichment Focus

**Goal:** Transform this repo into a focused data enrichment pipeline for RNW broadcast archives.

**Date:** 2026-05-11

---

## Phase 1: Clean Up (Safe Deletions)

### Files to Delete ❌

```bash
# Old samples (replaced by sampled_pages_400_undefined/)
rm -rf sampled_pages/
rm sampled_pages_200.json sampled_pages_200.txt

# Zip archives (RNW-main is now a git submodule)
rm RNW-main.zip RNW-1.0.0.zip

# Debug logs (36MB, not needed in git)
rm discogs_enrichment.log
```

### Files to Review 🔍

```bash
# Check if rnw_pages_csv.csv (65MB) is redundant with output_categorize.csv
# If yes, delete. If no, document its purpose in README.
```

### Update .gitignore

Add if not present:
```
*.log
*.zip
sampled_pages/
sampled_pages_200.*
```

---

## Phase 2: Move Radio Flow to Separate Repo

### Steps

1. **Create new repository:**
   ```bash
   cd /home/melvin/projects/
   git init rnw-radio-flow
   cd rnw-radio-flow
   ```

2. **Move radio_flow/ with git history:**
   ```bash
   cd /home/melvin/projects/wereldomroep

   # Use git filter-repo or subtree to preserve history
   git subtree split --prefix=radio_flow -b radio-flow-branch

   cd /home/melvin/projects/rnw-radio-flow
   git pull /home/melvin/projects/wereldomroep radio-flow-branch
   ```

3. **Move related files:**
   - `radio_flow_pipeline.py` → `rnw-radio-flow/pipeline.py`
   - Update `assets/extraction` symlink handling

4. **Update wereldomroep repo:**
   ```bash
   cd /home/melvin/projects/wereldomroep
   git rm -rf radio_flow/
   git rm radio_flow_pipeline.py
   git commit -m "Move radio_flow to separate repository"
   ```

5. **Create rnw-radio-flow README.md:**
   - Link back to wereldomroep for input data
   - Document dependencies on `output_categorize.csv`

---

## Phase 3: Use RNW-main As-Is (No Extraction Needed)

**Decision:** Keep RNW-main as git submodule and use its notebooks directly instead of duplicating code.

### 3.1 Document RNW-main Integration

**Created:** ✅ `RNW_INTEGRATION_GUIDE.md`

**Content:**
- When to use RNW-main vs. wereldomroep
- How to run RNW-main notebooks
- Data flow between the two repos
- File mapping (which CSV to use when)

**Key insight:** `rnw_pages_csv.csv` already exists with dates, ML scores, and detailed language info!

---

### 3.2 Discogs Enrichment Script

**Create:** `scripts/enrichment/discogs_enrichment.py`

**Functionality:**
- Extract from `analysis_enriched.ipynb`:
  - Discogs API matching logic
  - Genre/style classification
  - Geographic origin mapping
  - Release year extraction
- Output: `data/enriched/discogs_matches.csv`

**API:** Requires `DISCOGS_TOKEN` in `.env`

---

## Phase 4: Restructure Directory Layout

### New Structure

```
wereldomroep/                           # Data enrichment repo
├── README.md                           # Focus: enrichment pipeline
├── CLAUDE.md                           # Updated: enrichment context
├── REPO_OVERVIEW.md                    # Archive this
├── RESTRUCTURING_PLAN.md               # This file
│
├── scripts/
│   ├── ocr/
│   │   ├── run_parser_simple.py        # PDF → Markdown OCR
│   │   └── process_pdfs.sh             # Wrapper with resume
│   ├── enrichment/
│   │   ├── categorize.py               # Rule-based classification
│   │   ├── extract_dates.py            # NEW: Date extraction
│   │   ├── ml_classify.py              # NEW: ML classification
│   │   ├── text_metrics.py             # NEW: Text quality metrics
│   │   └── discogs_enrichment.py       # NEW: Discogs matching
│   └── evaluation/
│       ├── evaluate_transcriptions.py
│       ├── select_ocr_evaluation_sample.py
│       └── prepare_ocr_comparison.py
│
├── notebooks/
│   ├── enrichment/
│   │   ├── discogs_matching.ipynb      # Demo: Discogs enrichment
│   │   └── enrichment_validation.ipynb # Validate all enrichments
│   ├── analysis/
│   │   ├── cultural_evolution.ipynb    # Keep for now (or move?)
│   │   ├── bayesian_analysis.ipynb
│   │   └── bayesian_regression.ipynb
│   └── corpus/
│       └── corpus_characterisation.ipynb
│
├── data/
│   ├── raw/                            # Symlink to kitlv_rnw_pdfs/
│   ├── ocr/                            # Symlink to output_folders/
│   ├── enriched/
│   │   ├── output_categorize.csv       # Base enrichment
│   │   ├── discogs_matches.csv         # Discogs enrichment
│   │   └── full_enriched.csv           # All enrichments combined
│   └── samples/
│       └── sampled_pages_400_undefined/
│
├── evaluation/
│   ├── ocr/
│   │   ├── ocr_evaluation_sample/
│   │   ├── ocr_evaluation_comparison/
│   │   ├── ocr-goldstandard/
│   │   ├── ocr_evaluation_sample_50.json
│   │   ├── ocr_evaluation_results.json
│   │   └── OCR_EVALUATION_README.md
│   └── enrichment/
│       └── validation_results.json     # NEW: Enrichment validation
│
├── figures/                            # Keep or move to analysis repo?
│   ├── captions.md
│   ├── fig1_rockroll_vs_swing_share_vs_absolute.png
│   └── fig2_indonesian_decline_robustness.png
│
├── RNW-main/                           # Git submodule (reference)
├── .env                                # API keys (DISCOGS, SURF, UVA)
├── .gitignore
├── .gitmodules
└── requirements.txt                    # NEW: Consolidated dependencies
```

### Optional: Move Analysis Notebooks

**Decision needed:** Keep analysis notebooks here or move to separate `rnw-analysis` repo?

**If moving:**
```
rnw-analysis/                           # New research repo
├── notebooks/
│   ├── cultural_evolution.ipynb
│   ├── bayesian_analysis.ipynb
│   └── bayesian_regression.ipynb
├── figures/
└── README.md                           # Link to wereldomroep for data
```

---

## Phase 5: Update Documentation

### Update README.md

Focus on enrichment pipeline:

```markdown
# RNW Data Enrichment Pipeline

Enrichment pipeline for Radio Nederland Wereldomroep broadcast archives (1950-1966).

## Pipeline Overview

1. **OCR** → Convert PDFs to Markdown
2. **Categorization** → Classify document types + detect language
3. **Date Extraction** → Extract broadcast dates
4. **ML Classification** → Improve categorization with confidence scores
5. **Discogs Enrichment** → Match songs to Discogs database
6. **Text Metrics** → Calculate quality metrics

## Outputs

- `output_categorize.csv` — All enrichments in one file
- `discogs_matches.csv` — Discogs metadata for matched songs

## Usage

See [Usage Guide](docs/USAGE.md)
```

### Update CLAUDE.md

Update project context for Claude Code:

```markdown
## Project Overview

Data enrichment pipeline for RNW broadcast archives (1950-1966).

## Key Enrichment Scripts

- `scripts/enrichment/categorize.py` — Document classification
- `scripts/enrichment/extract_dates.py` — Date extraction
- `scripts/enrichment/ml_classify.py` — ML classification
- `scripts/enrichment/discogs_enrichment.py` — Discogs matching

## Data Flow

raw PDFs → OCR → categorize → extract dates → ML classify → Discogs enrich → output_categorize.csv
```

### Create USAGE.md

Document how to run the enrichment pipeline:

```bash
# 1. OCR (GPU required)
bash scripts/ocr/process_pdfs.sh

# 2. Categorization
python scripts/enrichment/categorize.py

# 3. Date extraction
python scripts/enrichment/extract_dates.py

# 4. ML classification (requires training data)
python scripts/enrichment/ml_classify.py

# 5. Discogs enrichment (requires API token)
python scripts/enrichment/discogs_enrichment.py

# 6. Validation
jupyter notebook notebooks/enrichment/enrichment_validation.ipynb
```

---

## Phase 6: Testing & Validation

### Create Test Suite

**Create:** `tests/test_enrichment.py`

Test each enrichment script:
- Date extraction accuracy on sample pages
- ML classification validation on test set
- Discogs matching precision/recall
- Text metrics sanity checks

### Create Validation Notebook

**Create:** `notebooks/enrichment/enrichment_validation.ipynb`

Visualizations:
- Date extraction coverage by year
- ML confidence score distributions
- Discogs match rate by decade
- Text metric distributions

---

## Implementation Timeline

### Week 1: Cleanup & Move
- [ ] Phase 1: Delete files (5 min)
- [ ] Phase 2: Move radio_flow to separate repo (1 hour)
- [ ] Update .gitignore and README.md (30 min)

### Week 2: Extract RNW-main Features
- [ ] Phase 3.1: Date extraction script (2-3 hours)
- [ ] Phase 3.2: ML classification script (3-4 hours, needs training data)
- [ ] Phase 3.3: Text metrics script (1 hour)
- [ ] Phase 3.4: Discogs enrichment script (2-3 hours)

### Week 3: Restructure & Document
- [ ] Phase 4: Move files to new structure (1 hour)
- [ ] Phase 5: Update documentation (2 hours)
- [ ] Phase 6: Create validation suite (3-4 hours)

### Week 4: Testing & Refinement
- [ ] Run full pipeline on sample data (1 day)
- [ ] Fix bugs and edge cases (2-3 days)
- [ ] Generate validation report (1 day)

---

## Open Questions

1. **rnw_pages_csv.csv (65MB):** What is this file? Is it redundant with `output_categorize.csv`?
   - Action: Check first 100 rows, compare with output_categorize.csv schema

2. **Analysis notebooks:** Keep in enrichment repo or move to separate `rnw-analysis` repo?
   - Recommendation: Move to separate repo (cleaner separation of concerns)

3. **ML training data:** Do annotated training samples exist in RNW-main or elsewhere?
   - Action: Check RNW-main for training data files

4. **Discogs API rate limits:** How long does full enrichment take?
   - Action: Estimate from `discogs_enrichment.log` if available

5. **OCR evaluation:** Keep in enrichment repo or move to `rnw-ocr` repo?
   - Recommendation: Keep (OCR quality affects enrichment quality)

---

## Next Steps

**Ready to proceed?**

1. Start with Phase 1 (safe deletions)
2. Move to Phase 2 (separate radio_flow repo)
3. Extract features (Phase 3)

**Or prefer different order?**

Let me know and I'll execute the plan!

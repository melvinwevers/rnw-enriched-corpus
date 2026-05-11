# RNW-main Integration Guide

**Strategy:** Use RNW-main as-is (git submodule) instead of duplicating code. This repo focuses on enrichments NOT covered by RNW-main.

---

## Division of Responsibilities

### RNW-main (Student Project)
**Location:** `RNW-main/` (git submodule)

**Provides:**
1. ✅ **Rule-based categorization** → 8 document types
2. ✅ **Language detection** → nl/en/id/es with line-level distributions
3. ✅ **Date extraction** → Broadcast dates from dagrapport pages
4. ✅ **ML classification** → 96.2% accuracy with confidence scores
5. ✅ **Text analysis** → Type-token ratio, word frequency

**Output:** `rnw_pages_csv.csv` (already exists!)
- 226K pages with dates, categories, detailed language distributions

**How to run:**
```bash
cd RNW-main/
pip install -r requirements.txt

# Run notebooks in sequence:
jupyter notebook notebooks/categorize.ipynb
jupyter notebook notebooks/classify/step_1_get_features.ipynb
jupyter notebook notebooks/classify/step_2_classification.ipynb
jupyter notebook notebooks/get_dates/step_1_extract_dates.ipynb
jupyter notebook notebooks/get_dates/step_2_verify.ipynb
jupyter notebook notebooks/get_dates/step_3_add_dates.ipynb
```

---

### wereldomroep (This Repo)
**Focus:** Enrichments unique to this research project

**Provides:**
1. ✅ **OCR Pipeline** → PDF to Markdown (GPU-based, production-ready)
2. ✅ **Quick categorization** → `categorize.py` (standalone version of RNW-main logic)
3. 🔄 **Discogs enrichment** → Match songs to Discogs database (genre, style, geography)
4. 🔄 **Cultural evolution analysis** → 5 metrics (adoption speed, entropy, lifespan, turnover, style succession)
5. 🔄 **Bayesian modeling** → Probabilistic analysis of cultural trends

**Outputs:**
- `output_categorize.csv` — Quick classification (no dates)
- `discogs_matches.csv` — Discogs metadata (TODO)
- Cultural analysis results — Notebooks + figures

---

## Unified Enrichment Pipeline

### Option A: Quick Pipeline (Skip RNW-main)
Use when you only need basic classification:

```bash
# 1. OCR
bash process_pdfs.sh

# 2. Quick classification (no dates, no ML)
python categorize.py
# Output: output_categorize.csv

# 3. Your analysis here
jupyter notebook analysis_enriched.ipynb
```

### Option B: Full Pipeline (Use RNW-main)
Use when you need dates, ML classification, text metrics:

```bash
# 1. OCR (same as Option A)
bash process_pdfs.sh

# 2. Run RNW-main full pipeline
cd RNW-main/
jupyter notebook notebooks/categorize.ipynb
# ... run all RNW-main notebooks in sequence ...
# Output: results/pages/ (JSON files) + output_classification.csv

# 3. Export to CSV (RNW-main should have this)
# Output: rnw_pages_csv.csv (already exists!)

# 4. Back to wereldomroep for Discogs enrichment
cd ..
python scripts/enrichment/discogs_enrichment.py
# Input: rnw_pages_csv.csv
# Output: data/enriched/discogs_matches.csv

# 5. Cultural analysis
jupyter notebook cultural_evolution.ipynb
```

---

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                     OCR STAGE                               │
│  kitlv_rnw_pdfs/ → run_parser_simple.py → output_folders/  │
│                    (226K markdown files)                     │
└──────────────────────────┬──────────────────────────────────┘
                           │
                 ┌─────────┴──────────┐
                 │                    │
        ┌────────▼─────────┐  ┌──────▼────────────────┐
        │  Quick Path      │  │  Full Path            │
        │  (wereldomroep)  │  │  (RNW-main)           │
        └────────┬─────────┘  └──────┬────────────────┘
                 │                   │
                 │                   │
        categorize.py          RNW-main notebooks
                 │                   │
                 ▼                   ▼
      output_categorize.csv   rnw_pages_csv.csv
      (basic, no dates)       (full: dates, ML, lang)
                 │                   │
                 └─────────┬─────────┘
                           │
                  ┌────────▼─────────┐
                  │  DISCOGS         │
                  │  ENRICHMENT      │
                  │  (wereldomroep)  │
                  └────────┬─────────┘
                           │
                           ▼
                 discogs_matches.csv
                           │
                  ┌────────▼─────────┐
                  │  ANALYSIS        │
                  │  - Cultural evo  │
                  │  - Bayesian      │
                  │  - Corpus stats  │
                  └──────────────────┘
```

---

## File Mapping

| Feature | RNW-main Output | wereldomroep Output | Prefer |
|---------|----------------|-------------------|--------|
| Document type | `rnw_pages_csv.csv` (category) | `output_categorize.csv` (category) | RNW-main (has ML) |
| Language | `rnw_pages_csv.csv` (detailed) | `output_categorize.csv` (basic) | RNW-main (line-level) |
| Dates | `rnw_pages_csv.csv` (date) | ❌ Not available | RNW-main only |
| ML confidence | `output_classification.csv` | ❌ Not available | RNW-main only |
| Discogs | ❌ Not available | `discogs_matches.csv` (TODO) | wereldomroep only |
| Cultural metrics | ❌ Not available | `cultural_evolution.ipynb` | wereldomroep only |

---

## When to Use Each

### Use `categorize.py` (wereldomroep) when:
- ✅ You need quick results (5 minutes vs. hours)
- ✅ You're prototyping or testing
- ✅ You don't need dates or ML confidence scores
- ✅ You only care about document type + language

### Use RNW-main pipeline when:
- ✅ You need broadcast dates for temporal analysis
- ✅ You want ML classification confidence scores
- ✅ You need detailed line-level language distributions
- ✅ You want text quality metrics (word count, TTR)
- ✅ You're doing publication-quality research

---

## Next Steps

### Immediate (This Week)
1. ✅ Keep RNW-main as git submodule (done)
2. 🔄 Extract Discogs enrichment from `analysis_enriched.ipynb` to standalone script
3. 🔄 Update README.md to document both pipelines (Quick vs. Full)
4. 🔄 Test: Run RNW-main notebooks to reproduce `rnw_pages_csv.csv`

### Future (Next Month)
1. Create wrapper script: `run_full_pipeline.sh` that orchestrates both
2. Add validation: Compare `output_categorize.csv` vs. RNW-main results
3. Document differences in methodology between the two approaches
4. Consider: Contribute improvements back to RNW-main project?

---

## Questions & Answers

**Q: Should we delete `categorize.py` since RNW-main has it?**
A: No - keep it for quick runs. It's useful for prototyping.

**Q: Should we merge the two CSV files?**
A: No - `rnw_pages_csv.csv` is already the "merged" version with everything. Use it as the base for downstream enrichment.

**Q: Which CSV should Discogs enrichment use?**
A: Use `rnw_pages_csv.csv` (from RNW-main) because it has dates, which are needed for temporal analysis.

**Q: Should we update RNW-main code or keep it as-is?**
A: Keep as-is (it's a student project). If you find bugs, consider contributing upstream.

---

## Summary

**Strategy:** Use RNW-main for foundational enrichment (dates, ML, language), focus wereldomroep on domain-specific enrichment (Discogs, cultural analysis).

**Benefits:**
- ✅ No code duplication
- ✅ Clear separation of concerns
- ✅ Easy to update RNW-main independently
- ✅ Can cite student work properly in publications

**Trade-offs:**
- ⚠️ Must run Jupyter notebooks (not automated scripts)
- ⚠️ RNW-main may not be maintained long-term
- ⚠️ Two different codebases to understand

**Mitigation:** Document everything clearly, consider extracting critical features to standalone scripts if RNW-main becomes unmaintained.

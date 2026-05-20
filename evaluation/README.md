# Evaluation Suites

Two comprehensive evaluation suites for assessing pipeline quality.

---

## OCR Quality Evaluation

**Location:** [evaluation/ocr/](ocr/)

### Purpose
Assess OCR accuracy by comparing Infinity-Parser-7B output against gold standard manual transcriptions.

### Components

**Gold Standard:**
- [goldstandard/txt/](ocr/goldstandard/txt/) — 50 manually transcribed pages
- [goldstandard/metadata.xml](ocr/goldstandard/metadata.xml) — Sample metadata

**Sample:**
- [sample/](ocr/sample/) — 50 PNG images (symlinks to sampled_pages_400_undefined/)
- [sample_50.json](ocr/sample_50.json) — Sample metadata

**Comparison:**
- [comparison/ocr_plaintext/](ocr/comparison/ocr_plaintext/) — OCR transcriptions for comparison

**Results:**
- [results.json](ocr/results.json) — WER (Word Error Rate) and CER (Character Error Rate) metrics

### Scripts

**[scripts/select_ocr_evaluation_sample.py](ocr/scripts/select_ocr_evaluation_sample.py)**
- Samples 50 pages stratified by document type and year
- Creates symlinks in `sample/`
- Generates `sample_50.json` metadata

**[scripts/evaluate_transcriptions.py](ocr/scripts/evaluate_transcriptions.py)**
- Computes WER and CER against gold standard
- Outputs `results.json`

**[scripts/prepare_ocr_comparison.py](ocr/scripts/prepare_ocr_comparison.py)**
- Generates side-by-side comparisons
- Outputs to `comparison/ocr_plaintext/`

### Usage

```bash
# 1. Sample pages for evaluation (already done)
python evaluation/ocr/scripts/select_ocr_evaluation_sample.py

# 2. Manually transcribe the 50 sampled pages
# → Save to evaluation/ocr/goldstandard/txt/

# 3. Prepare comparison files
python evaluation/ocr/scripts/prepare_ocr_comparison.py

# 4. Compute error rates
python evaluation/ocr/scripts/evaluate_transcriptions.py
```

### Metrics

**WER (Word Error Rate):** Proportion of word-level errors (substitutions, insertions, deletions)

**CER (Character Error Rate):** Proportion of character-level errors

Lower is better. Typical OCR systems: WER 5-15%, CER 2-8%

---

## Music Extraction Evaluation

**Location:** [evaluation/extraction/](extraction/)

### Purpose
Assess music reference extraction quality by manually annotating LLM output.

### Components

**Samples:**
- [extraction_sample.csv](extraction/extraction_sample.csv) — Sampled extractions for annotation
- [extraction_sample_annotated.csv](extraction/extraction_sample_annotated.csv) — Manually annotated

**Documentation:**
- [README.md](extraction/README.md) — Evaluation overview
- [EVALUATION_PLAN.md](extraction/EVALUATION_PLAN.md) — Detailed plan
- [QUICKSTART.md](extraction/QUICKSTART.md) — Quick guide
- [annotation_guide.md](extraction/annotation_guide.md) — Annotation instructions
- [ANNOTATION_EXAMPLE.md](extraction/ANNOTATION_EXAMPLE.md) — Example annotations
- [INTERACTIVE_TOOL.md](extraction/INTERACTIVE_TOOL.md) — Interactive annotation tool

### Scripts

**[scripts/sample_extraction.py](extraction/scripts/sample_extraction.py)**
- Stratified sampling of music extractions
- Samples across years, match quality, document types

**[scripts/sample_matching.py](extraction/scripts/sample_matching.py)**
- Stratified sampling for Discogs matching evaluation

**[scripts/calculate_metrics.py](extraction/scripts/calculate_metrics.py)**
- Computes precision, recall, F1 from annotations
- Analyzes error patterns

**[scripts/annotate_interactive.py](extraction/scripts/annotate_interactive.py)**
- Interactive CLI tool for annotation
- Validates annotations, tracks progress

**[scripts/view_extraction.py](extraction/scripts/view_extraction.py)**
- View extraction results in context
- Compare with source markdown

### Usage

```bash
# 1. Sample extractions for annotation
python evaluation/extraction/scripts/sample_extraction.py

# 2. Annotate samples (interactive)
python evaluation/extraction/scripts/annotate_interactive.py

# 3. Calculate metrics
python evaluation/extraction/scripts/calculate_metrics.py
```

### Metrics

**Extraction Quality:**
- Precision: Proportion of extracted fields that are correct
- Recall: Proportion of present fields that were extracted
- F1: Harmonic mean of precision and recall

**Matching Quality:**
- Match rate: Proportion successfully matched to Discogs
- Match accuracy: Proportion of matches that are correct

---

## Summary

| Evaluation | Sample Size | Status | Metrics |
|------------|-------------|--------|---------|
| **OCR Quality** | 50 pages | ✅ Complete | WER, CER |
| **Music Extraction** | ~100 records | ✅ Annotated | Precision, Recall, F1 |

Both evaluation suites are production-ready and documented.

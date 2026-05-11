# Music Extraction Evaluation Suite

This directory contains tools for evaluating the quality of music reference extraction and Discogs matching.

## Overview

Two main evaluation tasks:

1. **Extraction Quality**: Did we correctly extract song references from OCR pages?
2. **Matching Quality**: Did we correctly match extracted references to Discogs?

## Workflow

### 1. Generate Samples

```bash
# Sample pages for extraction evaluation
python evaluation/sample_extraction.py --output evaluation/extraction_sample.csv --n 150

# Sample records for matching evaluation
python evaluation/sample_matching.py --output evaluation/matching_sample.csv --n 300
```

### 2. Annotate

Open the generated CSVs in your spreadsheet editor and fill in the annotation columns:

- `extraction_sample_annotated.csv` - Mark extraction correctness
- `matching_sample_annotated.csv` - Validate Discogs matches

### 3. Calculate Metrics

```bash
# Compute extraction metrics
python evaluation/calculate_metrics.py --task extraction --input evaluation/extraction_sample_annotated.csv

# Compute matching metrics
python evaluation/calculate_metrics.py --task matching --input evaluation/matching_sample_annotated.csv
```

## Files

- `sample_extraction.py` - Stratified page sampler for extraction eval
- `sample_matching.py` - Stratified record sampler for matching eval
- `calculate_metrics.py` - Metrics computation from annotations
- `annotation_guide.md` - Detailed annotation instructions
- `extraction_sample.csv` - Generated page sample (before annotation)
- `matching_sample.csv` - Generated record sample (before annotation)

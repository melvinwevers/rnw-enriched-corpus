# Quick Start Guide

## Generate Sample Files

### 1. Sample pages for extraction evaluation
```bash
cd /home/melvin/projects/wereldomroep

python evaluation/sample_extraction.py \
  --enriched assets/extraction/music_references_enriched.jsonl \
  --output-folders output_folders \
  --output evaluation/extraction_sample.csv \
  --n 150 \
  --seed 42
```

**Output**: `evaluation/extraction_sample.csv` (ready for annotation)

### 2. Sample records for matching evaluation
```bash
python evaluation/sample_matching.py \
  --enriched assets/extraction/music_references_enriched.jsonl \
  --output evaluation/matching_sample.csv \
  --n 300 \
  --seed 42
```

**Output**: `evaluation/matching_sample.csv` (ready for annotation)

---

## Annotate

1. Open CSVs in your spreadsheet editor
2. Follow instructions in [annotation_guide.md](annotation_guide.md)
3. Save annotated versions as:
   - `evaluation/extraction_sample_annotated.csv`
   - `evaluation/matching_sample_annotated.csv`

---

## Calculate Metrics

### Extraction metrics
```bash
python evaluation/calculate_metrics.py \
  --task extraction \
  --input evaluation/extraction_sample_annotated.csv \
  --output evaluation/extraction_metrics.json
```

### Matching metrics
```bash
python evaluation/calculate_metrics.py \
  --task matching \
  --input evaluation/matching_sample_annotated.csv \
  --output evaluation/matching_metrics.json
```

---

## Example Output

### Extraction Metrics
```
======================================================================
EXTRACTION QUALITY METRICS
======================================================================

📊 Overall Performance:
  Pages annotated:           150
  Songs (ground truth):      2,847
  Songs extracted:           2,534
  True positives:            2,401
  False positives:           133
  False negatives:           446

🎯 Extraction Performance (Micro-averaged):
  Recall:     84.3%  (detected 84.3% of songs)
  Precision:  94.7%  (94.7% of extractions are correct)
  F1 Score:   89.2%

✅ Field Accuracy (among correctly extracted songs):
  Title:   91.5%  (exact match)
  Artist:  87.3%  (exact match)
  Label:   95.1%  (exact match)
```

### Matching Metrics
```
======================================================================
DISCOGS MATCHING QUALITY METRICS
======================================================================

📊 Sample Overview:
  Total records:      300
  Matched:            189 (63.0%)
  Unmatched:          111 (37.0%)

🎯 Matching Precision (for matched records):
  Total matched:      189
  Correct:            147 (77.8%)
  Partial:            28 (14.8%)
  Incorrect:          14 (7.4%)

  Precision (strict):  77.8%  (only 'yes' counts)
  Precision (lenient): 92.6%  ('yes' or 'partial')
```

---

## Sample Size Recommendations

Based on desired confidence intervals:

| Population Size | Sample Size (95% CI, ±5%) | Sample Size (95% CI, ±3%) |
|-----------------|---------------------------|---------------------------|
| 1,000 pages     | 278                       | 516                       |
| 5,000 pages     | 357                       | 879                       |
| 10,000 pages    | 370                       | 964                       |
| 72,093 records  | 382                       | 1,065                     |

Current defaults (150 pages, 300 records) provide ~8% margin of error at 95% confidence.

Increase sample sizes with `--n` flag for tighter confidence intervals:
```bash
python evaluation/sample_extraction.py --n 370  # ±5% CI
python evaluation/sample_matching.py --n 382    # ±5% CI
```

---

## Troubleshooting

**Issue**: `FileNotFoundError` for page paths
- **Fix**: Check that `output_folders/` directory structure is correct
- Pages should be organized as: `output_folders/YYYY/MM/YYYY-MMpage_NNN.md`

**Issue**: No matches found in sampling
- **Fix**: Ensure `music_references_enriched.jsonl` has been generated
- Run: `ls -lh assets/extraction/music_references_enriched.jsonl`

**Issue**: Metrics calculation fails with "No valid annotations"
- **Fix**: Ensure annotation columns are filled (not blank)
- Check that CSV doesn't have extra header rows
- Lines starting with `#` are automatically ignored

**Issue**: stratification errors (too few samples in a stratum)
- **Fix**: Reduce `--n` parameter or adjust stratification in the script

---

## Next Steps

1. **Pilot test**: Annotate 10-20 samples to refine annotation protocol
2. **Inter-rater check** (optional): Have another person annotate same 20 samples
3. **Full annotation**: Complete full sample
4. **Error analysis**: Investigate patterns in false positives/negatives
5. **Iterate**: Improve extraction/matching based on findings

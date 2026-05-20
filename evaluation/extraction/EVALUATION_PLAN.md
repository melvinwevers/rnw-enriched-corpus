# Music Extraction & Matching Evaluation Plan

## Overview

This evaluation suite measures the quality of two pipeline stages:

1. **Extraction Quality**: How well does the LLM extract song references from OCR pages?
2. **Matching Quality**: How accurately does Discogs enrichment match extracted songs to releases?

---

## Evaluation Metrics

### Extraction Quality Metrics

**Primary metrics:**
- **Recall** (Sensitivity): % of actual songs on pages that were extracted
  - Formula: `true_positives / (true_positives + false_negatives)`
  - Target: ≥80% (most songs detected)

- **Precision** (Positive Predictive Value): % of extractions that are actual songs
  - Formula: `true_positives / (true_positives + false_positives)`
  - Target: ≥90% (few spurious extractions)

- **F1 Score**: Harmonic mean of precision and recall
  - Formula: `2 × (precision × recall) / (precision + recall)`
  - Target: ≥85%

**Secondary metrics:**
- **Field Accuracy**: % of correctly extracted songs with accurate title/artist/label fields
  - Title accuracy (target: ≥85%)
  - Artist accuracy (target: ≥80%)
  - Label accuracy (target: ≥90%)

**Breakdowns:**
- By document type (MUZIEKPROGRAMMA vs DAGRAPPORT)
- By time period (1950-1955, 1956-1960, 1961-1966)
- By extraction density (pages with few vs many songs)

### Matching Quality Metrics

**Primary metrics:**
- **Match Precision (strict)**: % of Discogs matches that are correct
  - Formula: `correct_matches / total_matched`
  - Target: ≥75%

- **Match Precision (lenient)**: Including partial matches
  - Formula: `(correct + partial) / total_matched`
  - Target: ≥85%

**Secondary metrics:**
- **Matchable Rate**: % of unmatched records that annotator could find manually
  - Indicates upper bound on recall improvement
  - Helps identify if gaps are due to extraction errors or Discogs coverage

**Breakdowns:**
- By match method (catalog number vs title+artist)
- By match score bins (low/medium/high)
- By label type (Western vs Indonesian vs internal)
- By time period

---

## Sample Sizes & Statistical Power

### Current Defaults
- **Extraction**: 150 pages (~8% margin of error at 95% confidence)
- **Matching**: 300 records (~6% margin of error at 95% confidence)

### Recommended for Publication-Quality Results
- **Extraction**: 370 pages (±5% margin of error)
- **Matching**: 382 records (±5% margin of error)

Adjust with `--n` flag in sampling scripts.

---

## Workflow

### Phase 1: Sample Generation (10 minutes)

```bash
# Generate page sample for extraction evaluation
python evaluation/sample_extraction.py --n 150

# Generate record sample for matching evaluation
python evaluation/sample_matching.py --n 300
```

**Outputs:**
- `evaluation/extraction_sample.csv`
- `evaluation/matching_sample.csv`

### Phase 2: Annotation (10-20 hours)

**Extraction annotation** (~4 minutes per page × 150 pages = 10 hours):
1. Open page markdown file
2. Count total songs on page
3. Compare with extracted songs (check in JSONL)
4. Count false positives and field errors
5. Add notes

**Matching annotation** (~2 minutes per record × 300 records = 10 hours):
1. For matched: Click Discogs URL, verify correctness
2. For unmatched: Attempt manual search
3. Classify error types
4. Add notes

**Tools:**
- Use `view_extraction.py` to see page + extractions side-by-side
- Work in batches (e.g., all 1950s pages together)
- Take frequent breaks to avoid fatigue

### Phase 3: Metrics Calculation (1 minute)

```bash
# Calculate extraction metrics
python evaluation/calculate_metrics.py \
  --task extraction \
  --input evaluation/extraction_sample_annotated.csv

# Calculate matching metrics
python evaluation/calculate_metrics.py \
  --task matching \
  --input evaluation/matching_sample_annotated.csv
```

**Outputs:**
- Detailed metrics reports (printed to console)
- Optional JSON files for further analysis

---

## Error Analysis

After computing metrics, investigate patterns:

### Extraction Errors

**High false negative rate (low recall)?**
- Check: Which document types have lowest recall?
- Check: Are we missing specific music section types?
- Check: OCR quality issues in certain years?
- Action: Improve regex patterns or add more few-shot examples

**High false positive rate (low precision)?**
- Check: What types of non-songs are being extracted?
- Check: Programme names extracted as songs?
- Action: Refine LLM prompt to exclude non-music content

**Poor field accuracy?**
- Check: Which fields have most errors (title/artist/label)?
- Check: Consistent OCR errors (e.g., "Laine" → "Lane")?
- Action: Add post-processing normalization rules

### Matching Errors

**Low match precision?**
- Check: Error types (wrong title/artist/release)?
- Check: Are low-score matches more likely wrong?
- Action: Increase match score thresholds

**High matchable rate (many unmatched but findable)?**
- Check: Are extraction errors preventing matching?
- Check: Do certain label types have low match rates?
- Action: Improve artist/title normalization (see `rematch_unmatched.py`)

**Geographic/temporal biases?**
- Check: Indonesian music match rate vs Western?
- Check: 1950s match rate vs 1960s?
- Action: Consider using different matching strategies per label type

---

## Iteration Strategy

1. **Pilot test** (20 samples): Refine annotation protocol
2. **First round** (150 pages, 300 records): Identify major issues
3. **Pipeline improvements**: Fix identified problems
4. **Second round** (50 new samples): Validate improvements
5. **Final evaluation**: Full sample for publication

---

## Quality Assurance

### During Annotation
- [ ] Spot-check 10% of annotations for consistency
- [ ] Flag ambiguous cases in notes for discussion
- [ ] Track annotation speed (slow → protocol unclear)

### Before Metrics Calculation
- [ ] All required columns filled
- [ ] No invalid values (e.g., text in numeric columns)
- [ ] Comments (`#` lines) preserved for reference

### After Metrics Calculation
- [ ] Metrics match intuition (sanity check)
- [ ] Breakdowns sum correctly
- [ ] No obvious data entry errors

---

## Post-Processing Enhancement Evaluation

To specifically evaluate the impact of `rematch_unmatched.py`:

1. **Baseline**: Current match rate in `music_references_enriched.jsonl`
2. **Identify unmatched subset**: Records with `match_method == 'none'`
3. **Sample unmatched**: Take 100-200 unmatched records
4. **Annotate**: Classify error types
   - `normalization_could_fix`: Name variation (e.g., "Bing Crosby and Orchestra" vs "Bing Crosby")
   - `not_in_discogs`: Genuinely missing from database
   - `extraction_error`: OCR/extraction was wrong
   - `other`: Other reasons

5. **Calculate improvement potential**:
   ```
   max_improvement = normalization_could_fix / total_unmatched
   ```

6. **After running rematch_unmatched.py**: Compare new match rate
   ```
   actual_improvement = (new_matches - old_matches) / total_unmatched
   effectiveness = actual_improvement / max_improvement
   ```

This tells you what % of fixable mismatches your normalization rules actually fixed.

---

## Reporting Results

### For Research Paper

Include:
- Sample sizes and stratification strategy
- Overall precision/recall with confidence intervals
- Breakdowns by document type, time period, label type
- Error analysis with examples
- Comparison to baseline/previous work

### For Internal Documentation

Include:
- All above, plus:
- Annotation protocol refinements
- Edge cases encountered
- Suggestions for future improvements
- Raw annotated data (for reproducibility)

---

## Timeline Estimate

| Phase | Time | Cumulative |
|-------|------|------------|
| Sample generation | 10 min | 10 min |
| Pilot annotation (20 samples) | 2 hours | 2h 10m |
| Protocol refinement | 30 min | 2h 40m |
| Full annotation (130 pages + 280 records) | 18 hours | 20h 40m |
| Metrics calculation & initial analysis | 1 hour | 21h 40m |
| Error pattern investigation | 3 hours | 24h 40m |
| Pipeline improvements | Variable | — |
| Validation round | 4 hours | 28h 40m |
| Report writing | 4 hours | 32h 40m |

**Total: ~33 hours** for complete evaluation cycle (1 person, full methodology)

---

## Files in This Directory

- `README.md` — Overview and workflow
- `QUICKSTART.md` — Command cheat sheet
- `EVALUATION_PLAN.md` — This file (detailed methodology)
- `annotation_guide.md` — Instructions for annotators
- `sample_extraction.py` — Generate extraction quality sample
- `sample_matching.py` — Generate matching quality sample
- `calculate_metrics.py` — Compute metrics from annotations
- `view_extraction.py` — Helper to view pages during annotation

---

## Contact / Questions

If you encounter issues or have questions about the evaluation protocol, document them in `notes` columns or create an issue in the project repository.

Good luck with the evaluation! 📊🎵

# OCR Quality Evaluation Workflow

This directory contains scripts for evaluating the quality of OCR output from the Infinity-Parser pipeline by comparing it to manual transcriptions.

## Overview

The evaluation process:
1. **Sample Selection** - Select 50 pages stratified by year from the 400 undefined pages
2. **Manual Transcription** - Use Transkribus to manually transcribe the images
3. **Comparison** - Calculate Character Error Rate (CER) and Word Error Rate (WER)

## Prerequisites

The evaluation script has fallback implementations and will work without additional packages. For better performance, optionally install:

```bash
pip install python-Levenshtein
# or
pip install rapidfuzz
```

## Workflow

### Step 1: Select Sample (DONE ✓)

```bash
python select_ocr_evaluation_sample.py
```

**Output:**
- `ocr_evaluation_sample_50.json` - Manifest of 50 selected pages
- `ocr_evaluation_sample/` - Directory with symbolic links to page images

**Sample distribution:** 50 pages stratified across years 1950-1965

### Step 2: Prepare OCR Text (DONE ✓)

```bash
python prepare_ocr_comparison.py
```

**Output:**
- `ocr_evaluation_comparison/ocr_plaintext/` - OCR outputs stripped of markdown formatting

This script:
- Reads OCR markdown from `sampled_pages_400_undefined/`
- Strips markdown formatting (headers, bold, lists, etc.)
- Saves plain text versions for fair comparison

### Step 3: Manual Transcription (TODO)

1. Open **Transkribus**
2. Create a new collection or project
3. Import images from: `ocr_evaluation_sample/`
4. Manually transcribe all 50 pages as **plain text**:
   - Transcribe the actual text content
   - Ignore structural elements (headers, formatting)
   - Preserve line breaks and paragraph structure
   - Use lowercase for consistency (optional but recommended)
5. Export transcriptions as `.txt` files

**Important:** Text files must have the same base names as images.
- Example: `1950-01page_464.png` → `1950-01page_464.txt`

6. Place exported `.txt` files in: `ocr_evaluation_comparison/manual_transcriptions/`

### Step 4: Evaluate OCR Quality

After completing manual transcriptions:

```bash
python evaluate_transcriptions.py
```

**Output:**
- `ocr_evaluation_results.json` - Detailed results with:
  - Overall CER and WER
  - Per-year statistics
  - Individual page metrics
- Console summary with statistics

## Metrics

**Character Error Rate (CER)**
- Edit distance at character level
- Lower is better (0% = perfect)
- Typical range for OCR: 2-10%

**Word Error Rate (WER)**
- Edit distance at word level
- Lower is better (0% = perfect)
- Typically higher than CER

## Files Generated

```
ocr_evaluation_sample_50.json                    # Manifest of 50 pages
ocr_evaluation_sample/                           # Images for transcription (symlinks)
  ├── 1950-01page_464.png
  ├── 1950-02page_1013.png
  └── ...

ocr_evaluation_comparison/
  ├── ocr_plaintext/                             # Stripped OCR text
  │   ├── 1950-01page_464.txt
  │   └── ...
  └── manual_transcriptions/                     # Your Transkribus output (TO CREATE)
      ├── 1950-01page_464.txt
      └── ...

ocr_evaluation_results.json                      # Final evaluation results
```

## Notes

- **Why exclude draaiboek?** Table structures are harder to transcribe and evaluate consistently
- **Sample size:** 50 pages balances effort with statistical significance
- **Plain text:** Markdown is stripped to focus on OCR accuracy, not structure
- **Stratification:** Sampling across years captures temporal variations in document quality
- **Reproducibility:** Random seed (42) ensures same sample each run

## Interpretation

**Good OCR Performance:**
- CER < 5%
- WER < 10%

**Acceptable OCR Performance:**
- CER 5-10%
- WER 10-20%

**Poor OCR Performance:**
- CER > 10%
- WER > 20%

Compare metrics across years to identify if quality varies by time period (paper degradation, print quality, etc.).

## Example Transkribus Export Settings

When exporting from Transkribus:
- Format: **Plain text (.txt)**
- File naming: Use **document name** or **page name**
- Ensure filenames match: `{year}-{month}page_{page_num}.txt`
- No additional metadata or headers in files

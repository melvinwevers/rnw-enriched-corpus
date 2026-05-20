# ML Classification Pipeline

This implements the two-stage machine learning classification from the RNW-main student project to reduce undefined pages.

## Overview

**Goal**: Classify "undefined" pages from regex-based categorization into one of 3 categories:
- `draaiboek` (script)
- `nieuws` (news)
- `rubriek` (rubric/talk)

**Approach**: Two-stage pipeline
1. **Complement Naive Bayes**: TF-IDF on text → probabilities for each class
2. **Logistic Regression**: NB probabilities + page features → final classification

**Expected accuracy**: 96.2% (from student's paper)

## Prerequisites

```bash
# Install additional dependencies
pip install joblib PyPDF2 pdf2image
```

## Pipeline Steps

### Step 0: Run Regex Classification First

```bash
# Must have output_categorize.csv first
python scripts/enrichment/categorize.py
```

This produces ~170k "undefined" pages that need ML classification.

### Step 1: Extract Features

```bash
python scripts/enrichment/ml_classify.py --extract-features
```

Extracts features from PDFs and markdown files:
- **PDF features**: page width, page height
- **Text features**: character count, word count

Output: `data/ml_features/{year}/{month}/{page}.json`

**Time**: ~2-3 hours for full corpus (226k pages)

### Step 2: Train Model

```bash
python scripts/enrichment/ml_classify.py --train-model
```

Trains two-stage pipeline on 394 manually annotated pages:
- 97 draaiboek
- 45 rubriek
- 252 nieuws

Uses:
- RandomizedSearchCV for hyperparameter tuning
- 10-fold cross-validation
- 80/20 train/test split for evaluation

Saves trained model to: `data/ml_model.pkl`

**Time**: ~10-20 minutes

### Step 3: Classify Undefined Pages

```bash
python scripts/enrichment/ml_classify.py --classify
```

Applies trained model to all "undefined" pages from `output_categorize.csv`.

Output: `output_classification.csv` with ML predictions

**Time**: ~30-45 minutes for 170k pages

### All Steps at Once

```bash
python scripts/enrichment/ml_classify.py --all
```

Runs extract-features → train-model → classify in sequence.

## Output

**output_classification.csv** contains:
- All original columns from `output_categorize.csv`
- Updated `category` column (undefined → predicted category)
- New `ml_classified` column (True/False)

## Expected Impact

- **Before ML**: 170,531 undefined (75.3%)
- **After ML**: ~6,000 undefined (2.6%)
- **Improvement**: ~164k pages classified (+73 percentage points)

## Model Details

### Features Used

**NB Stage** (text-based):
- TF-IDF vectors from markdown content
- Outputs 3 probability scores

**LR Stage** (combines):
- 3 NB probability scores
- Page width (pixels)
- Page height (pixels)
- Word count

### Hyperparameters (from paper)

Best parameters found:
```python
{
    'nbs__tfidf__norm': 'l2',
    'nbs__cnb__alpha': 0.726,
    'lr__C': 2.242
}
```

## Training Data

Manual annotations from student's work:
- File: `RNW-main/annotation_wereldomroep_2 - Sheet1.csv`
- 394 labeled pages from "undefined" sample
- Categories: 1=draaiboek, 2=rubriek, 3=nieuws

## Limitations

- **Only classifies 3 categories**: draaiboek, nieuws, rubriek
- Other categories (centraal_draaiboek, dagrapport, muziek_programma) are well-handled by regex
- Requires manual annotation for training
- Model trained on 1950s data may not generalize perfectly to later years

## References

- Student paper: `RNW-main/tutorial_paper.pdf`
- Original notebooks:
  - `RNW-main/notebooks/classify/step_1_get_features.ipynb`
  - `RNW-main/notebooks/classify/step_2_classification.ipynb`

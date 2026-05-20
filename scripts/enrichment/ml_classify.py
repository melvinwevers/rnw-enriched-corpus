"""
ML Classification Pipeline extracted from RNW-main notebooks:
  - notebooks/classify/step_1_get_features.ipynb
  - notebooks/classify/step_2_classification.ipynb

Two-stage classification:
  1. Complement Naive Bayes (TF-IDF on text) → probabilities
  2. Logistic Regression (NB probs + page features) → final class

Usage:
  python ml_classify.py --extract-features  # Extract PDF/MD features
  python ml_classify.py --train-model       # Train on annotated data
  python ml_classify.py --classify          # Apply to undefined pages
  python ml_classify.py --all               # Run all steps
"""

import argparse
import csv
import json
import logging
import re
from pathlib import Path

import multiprocess as mp
import pandas as pd
import tqdm
from PyPDF2 import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import RandomizedSearchCV, train_test_split
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline
from scipy.stats import uniform

# Suppress PyPDF2 warnings
logging.getLogger('PyPDF2').setLevel(logging.ERROR)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
PATH_TO_PDFS = Path("/home/melvin/projects/wereldomroep/kitlv_rnw_pdfs")
PATH_TO_MARKDOWN = Path("/home/melvin/projects/wereldomroep/output_folders")
ANNOTATION_FILE = Path("/home/melvin/projects/wereldomroep/RNW-main/annotation_wereldomroep_2 - Sheet1.csv")
FEATURES_DIR = Path("/home/melvin/projects/wereldomroep/data/ml_features")
INPUT_CSV = Path("/home/melvin/projects/wereldomroep/output_categorize.csv")
OUTPUT_CSV = Path("/home/melvin/projects/wereldomroep/output_classification.csv")
MODEL_PATH = Path("/home/melvin/projects/wereldomroep/data/ml_model.pkl")

CPU_WORKERS = mp.cpu_count() - 1
RANDOM_SEED = 505

# Category mapping: 1=draaiboek, 2=rubriek, 3=nieuws
CATEGORY_MAP = {'1': 'draaiboek', '2': 'rubriek', '3': 'nieuws'}


# ---------------------------------------------------------------------------
# Step 1: Feature Extraction
# ---------------------------------------------------------------------------
def extract_pdf_features(pdf_path: Path) -> list:
    """Extract width and height from each page of a PDF."""
    try:
        pdf_reader = PdfReader(pdf_path)
        features = []
        for i, page in enumerate(pdf_reader.pages):
            filename = pdf_path.stem + f'page_{i + 1}.json'
            features.append((
                filename,
                {
                    'width': int(page.mediabox.width),
                    'height': int(page.mediabox.height),
                }
            ))
        return features
    except Exception as e:
        print(f"Error processing {pdf_path}: {e}")
        return []


def extract_md_features(md_path: Path) -> tuple:
    """Extract character and word count from markdown file."""
    try:
        text = md_path.read_text(encoding='utf-8', errors='replace')
        return (
            md_path.stem + '.json',
            {
                'num_chars': len(text),
                'num_words': len([w for w in re.split(r'\s|\n', text) if w]),
            }
        )
    except Exception as e:
        print(f"Error processing {md_path}: {e}")
        return (None, {})


def extract_features():
    """Extract features from PDFs and markdown files."""
    print("Extracting features from PDFs and markdown files...")
    FEATURES_DIR.mkdir(parents=True, exist_ok=True)

    # Extract PDF features
    print("Processing PDFs...")
    pdf_files = list(PATH_TO_PDFS.rglob('*.pdf'))
    with mp.Pool(CPU_WORKERS) as pool:
        for features_list in tqdm.tqdm(
            pool.imap_unordered(extract_pdf_features, pdf_files),
            total=len(pdf_files),
            desc="PDFs"
        ):
            for filename, features in features_list:
                year, month = filename[:4], filename[5:7]
                feature_file = FEATURES_DIR / year / month / filename
                feature_file.parent.mkdir(parents=True, exist_ok=True)

                if feature_file.exists():
                    existing = json.loads(feature_file.read_text())
                    features = existing | features

                feature_file.write_text(json.dumps(features, indent=2))

    # Extract markdown features
    print("Processing markdown files...")
    md_files = list(PATH_TO_MARKDOWN.rglob('*.md'))
    with mp.Pool(CPU_WORKERS) as pool:
        for filename, features in tqdm.tqdm(
            pool.imap_unordered(extract_md_features, md_files),
            total=len(md_files),
            desc="Markdown"
        ):
            if filename:
                year, month = filename[:4], filename[5:7]
                feature_file = FEATURES_DIR / year / month / filename
                feature_file.parent.mkdir(parents=True, exist_ok=True)

                if feature_file.exists():
                    existing = json.loads(feature_file.read_text())
                    features = existing | features

                feature_file.write_text(json.dumps(features, indent=2))

    print(f"Features saved to {FEATURES_DIR}")


# ---------------------------------------------------------------------------
# Step 2: Two-Stage ML Pipeline
# ---------------------------------------------------------------------------
class NaiveBayesStage(Pipeline):
    """First stage: Naive Bayes that outputs probabilities as features."""

    def __init__(self, steps):
        super().__init__(steps)
        self.md_path = PATH_TO_MARKDOWN

    def fit(self, X_filenames, y):
        """Train on markdown text content."""
        texts = []
        for filename in X_filenames:
            year, month = filename[:4], filename[5:7]
            md_file = self.md_path / year / month / filename
            texts.append(md_file.read_text(encoding='utf-8', errors='replace'))

        super().fit(texts, y)
        return self

    def transform(self, X_filenames):
        """Return NB probabilities + page features as feature vector."""
        features = []
        for filename in X_filenames:
            # Get text and predict probabilities
            year, month = filename[:4], filename[5:7]
            md_file = self.md_path / year / month / filename
            text = md_file.read_text(encoding='utf-8', errors='replace')
            probs = self.predict_proba([text])[0]

            # Get page features
            feature_file = FEATURES_DIR / year / month / filename.replace('.md', '.json')
            if feature_file.exists():
                page_features = json.loads(feature_file.read_text())
                features.append([
                    probs[0],  # P(draaiboek)
                    probs[1],  # P(nieuws)
                    probs[2],  # P(rubriek)
                    page_features.get('width', 0),
                    page_features.get('height', 0),
                    page_features.get('num_words', 0),
                ])
            else:
                # Fallback if features not extracted
                features.append([probs[0], probs[1], probs[2], 0, 0, 0])

        return features


def train_model():
    """Train the two-stage ML model on annotated data."""
    print("Training ML model...")

    # Load annotations
    data = pd.read_csv(ANNOTATION_FILE)
    filtered_data = data[data['document_type'] != '-'].reset_index()

    X_filenames = filtered_data['file_ID']
    y = filtered_data['document_type'].map(CATEGORY_MAP)

    print(f"Training on {len(X_filenames)} annotated pages:")
    print(y.value_counts())

    # Split train/test
    train_idx, test_idx, y_train, y_test = train_test_split(
        X_filenames.index, y, test_size=0.2, random_state=RANDOM_SEED, shuffle=True
    )
    X_train = X_filenames.iloc[train_idx]
    X_test = X_filenames.iloc[test_idx]

    # Build two-stage pipeline
    pipeline = Pipeline([
        ('nbs', NaiveBayesStage([
            ('tfidf', TfidfVectorizer()),
            ('cnb', ComplementNB())
        ])),
        ('lr', LogisticRegression(random_state=RANDOM_SEED + 2, max_iter=20000))
    ])

    # Hyperparameter search
    print("Running hyperparameter search (this may take a while)...")
    param_grid = {
        'nbs__tfidf__norm': ['l1', 'l2'],
        'nbs__cnb__alpha': uniform(loc=0, scale=5),
        'lr__C': uniform(loc=0, scale=5),
    }

    search = RandomizedSearchCV(
        pipeline,
        param_grid,
        n_iter=100,  # Reduced from 1000 for speed
        cv=10,
        random_state=RANDOM_SEED + 1,
        n_jobs=CPU_WORKERS,
        verbose=1
    )

    search.fit(X_train, y_train)

    print(f"\nBest parameters: {search.best_params_}")

    # Evaluate
    y_pred = search.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    print(f"\nTest Accuracy: {accuracy:.1%}")
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred, zero_division=0))

    # Train on full dataset
    print("\nTraining final model on full dataset...")
    final_pipeline = Pipeline([
        ('nbs', NaiveBayesStage([
            ('tfidf', TfidfVectorizer()),
            ('cnb', ComplementNB())
        ])),
        ('lr', LogisticRegression(random_state=RANDOM_SEED + 2, max_iter=20000))
    ])
    final_pipeline.set_params(**search.best_params_)
    final_pipeline.fit(X_filenames, y)

    # Save model
    import joblib
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_pipeline, MODEL_PATH)
    print(f"\nModel saved to {MODEL_PATH}")


def classify_undefined():
    """Apply trained model to all undefined pages."""
    import joblib

    print("Classifying undefined pages...")

    # Load model
    if not MODEL_PATH.exists():
        print(f"Error: Model not found at {MODEL_PATH}")
        print("Run with --train-model first")
        return

    model = joblib.load(MODEL_PATH)
    print(f"Loaded model from {MODEL_PATH}")

    # Load input data
    input_data = pd.read_csv(INPUT_CSV)
    print(f"Total pages: {len(input_data)}")

    undefined_pages = input_data[input_data['category'] == 'undefined']
    print(f"Undefined pages: {len(undefined_pages)}")

    # Classify undefined pages
    results = []
    for idx, row in tqdm.tqdm(input_data.iterrows(), total=len(input_data), desc="Classifying"):
        if row['category'] == 'undefined':
            try:
                prediction = model.predict([row['filename']])[0]
                row['category'] = prediction
                row['ml_classified'] = True
            except Exception as e:
                print(f"Error classifying {row['filename']}: {e}")
                row['ml_classified'] = False
        else:
            row['ml_classified'] = False

        results.append(row)

    # Save results
    output_df = pd.DataFrame(results)
    output_df.to_csv(OUTPUT_CSV, index=False)

    print(f"\nResults saved to {OUTPUT_CSV}")
    print("\nFinal category distribution:")
    print(output_df['category'].value_counts())
    print(f"\nPages classified by ML: {output_df['ml_classified'].sum()}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="ML classification pipeline for RNW documents")
    parser.add_argument('--extract-features', action='store_true', help='Extract features from PDFs and markdown')
    parser.add_argument('--train-model', action='store_true', help='Train ML model on annotated data')
    parser.add_argument('--classify', action='store_true', help='Classify undefined pages')
    parser.add_argument('--all', action='store_true', help='Run all steps')

    args = parser.parse_args()

    if args.all:
        args.extract_features = True
        args.train_model = True
        args.classify = True

    if not any([args.extract_features, args.train_model, args.classify]):
        parser.print_help()
        return

    if args.extract_features:
        extract_features()

    if args.train_model:
        train_model()

    if args.classify:
        classify_undefined()

    print("\nDone!")


if __name__ == "__main__":
    main()

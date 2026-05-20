#!/usr/bin/env python3
"""
ML Classification for RNW Pages

Two-stage classifier to categorize "undefined" pages from regex-based classification:
1. Stage 1: ComplementNB on TF-IDF features (text) → probabilities
2. Stage 2: LogisticRegression on NB probabilities + page metadata → final class

Output classes:
- draaiboek (script/program schedule)
- nieuws (news)
- rubriek (section/column)

Expected accuracy: 96.2% (from RNW-main student project)

Usage:
  python scripts/enrichment/ml_classify.py --extract-features  # Extract PDF/MD features
  python scripts/enrichment/ml_classify.py --train            # Train on annotated data
  python scripts/enrichment/ml_classify.py --classify         # Apply to undefined pages
  python scripts/enrichment/ml_classify.py --all              # Run all steps
"""

import argparse
import json
import logging
import pickle
from pathlib import Path
from typing import Dict, List, Tuple

import multiprocess as mp
import numpy as np
import pandas as pd
from pdf2image import convert_from_path
from PyPDF2 import PdfReader
from scipy.stats import uniform
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import RandomizedSearchCV, train_test_split
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline
from tqdm import tqdm

# Suppress PyPDF2 warnings
logging.getLogger("PyPDF2").setLevel(logging.ERROR)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
PATH_TO_PDFS = Path("kitlv_rnw_pdfs")
PATH_TO_MARKDOWN = Path("output_folders")
ANNOTATION_FILE = Path("data/training/ml_training_annotations.csv")
FEATURES_DIR = Path("data/ml_features")
INPUT_CSV = Path("output_categorize.csv")
OUTPUT_CSV = Path("output_classification.csv")
MODEL_PATH = Path("data/ml_model.pkl")

CPU_WORKERS = mp.cpu_count() - 1
RANDOM_STATE = 507


# ---------------------------------------------------------------------------
# Feature Extraction
# ---------------------------------------------------------------------------


def extract_pdf_features(pdf_path: Path) -> Dict:
    """Extract width, height, and dominant RGB color from PDF page."""
    try:
        # Get page dimensions
        with open(pdf_path, "rb") as f:
            reader = PdfReader(f)
            page = reader.pages[0]
            box = page.mediabox
            width = int(box.width)
            height = int(box.height)

        # Get dominant color
        images = convert_from_path(pdf_path, first_page=1, last_page=1)
        if images:
            img = images[0].quantize(colors=1)
            rgb = img.getpalette()[:3]  # First color (R, G, B)
            return {
                "width": width,
                "height": height,
                "rgb": {"r": rgb[0], "g": rgb[1], "b": rgb[2]},
            }
        else:
            return {"width": width, "height": height, "rgb": {"r": 0, "g": 0, "b": 0}}
    except Exception as e:
        logging.warning(f"Failed to extract PDF features from {pdf_path}: {e}")
        return {"width": 0, "height": 0, "rgb": {"r": 0, "g": 0, "b": 0}}


def extract_markdown_features(md_path: Path) -> Dict:
    """Extract num_chars and num_words from markdown file."""
    try:
        text = md_path.read_text(encoding="utf-8", errors="replace")
        # Clean markdown wrapper if present
        lines = text.splitlines(True)
        if lines and lines[0].strip() == "```markdown":
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        clean_text = "".join(lines)

        return {
            "num_chars": len(clean_text),
            "num_words": len(clean_text.split()),
        }
    except Exception as e:
        logging.warning(f"Failed to extract markdown features from {md_path}: {e}")
        return {"num_chars": 0, "num_words": 0}


def process_file_for_features(args: Tuple[Path, Path, Path]) -> Tuple[str, Dict]:
    """Extract all features for a single file (for multiprocessing)."""
    md_path, pdf_path, output_path = args
    filename = md_path.name

    # Skip if already processed
    if output_path.exists():
        return filename, None

    features = {}
    features.update(extract_pdf_features(pdf_path))
    features.update(extract_markdown_features(md_path))

    return filename, features


def extract_all_features(force: bool = False):
    """Extract features for all pages and save to JSON files."""
    print("Extracting features from PDF and Markdown files...")

    # Collect all files
    tasks = []
    for year_dir in sorted(PATH_TO_MARKDOWN.iterdir()):
        if not year_dir.is_dir():
            continue
        year = year_dir.name
        for month_dir in sorted(year_dir.iterdir()):
            if not month_dir.is_dir():
                continue
            month = month_dir.name

            for md_path in month_dir.glob("*.md"):
                filename = md_path.name
                pdf_name = filename.replace("page_", "").replace(".md", ".pdf")
                pdf_path = PATH_TO_PDFS / pdf_name

                if not pdf_path.exists():
                    continue

                output_path = FEATURES_DIR / year / month / filename.replace(".md", ".json")
                if not force and output_path.exists():
                    continue

                tasks.append((md_path, pdf_path, output_path))

    if not tasks:
        print("All features already extracted. Use --force to re-extract.")
        return

    print(f"Processing {len(tasks)} files...")

    # Extract features in parallel
    with mp.Pool(CPU_WORKERS) as pool:
        for filename, features in tqdm(
            pool.imap_unordered(process_file_for_features, tasks), total=len(tasks)
        ):
            if features is None:  # Already processed
                continue

            # Save to JSON
            year = filename[:4]
            month = filename[5:7]
            output_path = FEATURES_DIR / year / month / filename.replace(".md", ".json")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(features, indent=2))

    print(f"✓ Features extracted and saved to {FEATURES_DIR}")


# ---------------------------------------------------------------------------
# Custom Transformer for 2-Stage Classification
# ---------------------------------------------------------------------------


class TwoStageTransformer(BaseEstimator, TransformerMixin):
    """
    Transformer that:
    1. Loads markdown text for each filename
    2. Extracts NB probabilities using Stage 1 pipeline
    3. Loads metadata features from JSON
    4. Returns combined feature matrix for Stage 2
    """

    def __init__(self, nb_pipeline=None, markdown_dir=None, features_dir=None):
        self.nb_pipeline = nb_pipeline
        self.markdown_dir = Path(markdown_dir) if markdown_dir else PATH_TO_MARKDOWN
        self.features_dir = Path(features_dir) if features_dir else FEATURES_DIR

    def fit(self, X, y=None):
        """Fit the NB pipeline on training data."""
        if self.nb_pipeline is None:
            raise ValueError("nb_pipeline must be provided")

        # Load texts for training
        texts = [self._load_text(filename) for filename in X]
        self.nb_pipeline.fit(texts, y)
        return self

    def transform(self, X):
        """Transform filenames into combined feature matrix."""
        # Get NB probabilities
        texts = [self._load_text(filename) for filename in X]
        nb_probs = self.nb_pipeline.predict_proba(texts)  # Shape: (n_samples, 3)

        # Load metadata features
        metadata = np.array([self._load_metadata(filename) for filename in X])

        # Combine: [nb_prob1, nb_prob2, nb_prob3, width, height, num_words]
        features = np.hstack([nb_probs, metadata])
        return features

    def _load_text(self, filename: str) -> str:
        """Load and clean markdown text."""
        year = filename[:4]
        month = filename[5:7]
        md_path = self.markdown_dir / year / month / filename

        try:
            text = md_path.read_text(encoding="utf-8", errors="replace")
            # Clean markdown wrapper
            lines = text.splitlines(True)
            if lines and lines[0].strip() == "```markdown":
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            return "".join(lines)
        except Exception as e:
            logging.warning(f"Failed to load text for {filename}: {e}")
            return ""

    def _load_metadata(self, filename: str) -> np.ndarray:
        """Load metadata features from JSON: [width, height, num_words]."""
        year = filename[:4]
        month = filename[5:7]
        json_path = self.features_dir / year / month / filename.replace(".md", ".json")

        try:
            data = json.loads(json_path.read_text())
            return np.array([data["width"], data["height"], data["num_words"]])
        except Exception as e:
            logging.warning(f"Failed to load metadata for {filename}: {e}")
            return np.array([0, 0, 0])


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------


def train_classifier(optimize: bool = False):
    """Train the 2-stage ML classifier."""
    print("Training ML classifier...")

    # Load training data
    if not ANNOTATION_FILE.exists():
        raise FileNotFoundError(
            f"Training data not found: {ANNOTATION_FILE}\n"
            f"Ensure RNW-main submodule is present or provide manual annotations."
        )

    df = pd.read_csv(ANNOTATION_FILE)
    df = df[["file_ID", "document_type"]].dropna()

    # Map labels: 1=draaiboek, 2=rubriek, 3=nieuws
    label_map = {1: "draaiboek", 2: "rubriek", 3: "nieuws"}
    df["label"] = df["document_type"].map(label_map)

    X = df["file_ID"].values  # Filenames
    y = df["label"].values

    # Train/test split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )

    print(f"Training samples: {len(X_train)}")
    print(f"Test samples: {len(X_test)}")
    print(f"Class distribution: {pd.Series(y_train).value_counts().to_dict()}")

    # Stage 1: Naive Bayes pipeline
    nb_pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(norm="l2")),
            ("cnb", ComplementNB(alpha=0.726)),  # Optimized hyperparameter
        ]
    )

    # Stage 2: Full pipeline with metadata
    full_pipeline = Pipeline(
        [
            ("two_stage", TwoStageTransformer(nb_pipeline=nb_pipeline)),
            ("lr", LogisticRegression(C=2.24, max_iter=20000, random_state=RANDOM_STATE)),
        ]
    )

    # Hyperparameter optimization (optional)
    if optimize:
        print("Running hyperparameter optimization (this may take a while)...")
        param_dist = {
            "two_stage__nb_pipeline__cnb__alpha": uniform(0.1, 1.0),
            "lr__C": uniform(0.1, 10.0),
        }
        search = RandomizedSearchCV(
            full_pipeline,
            param_dist,
            n_iter=100,
            cv=5,
            random_state=RANDOM_STATE,
            n_jobs=CPU_WORKERS,
            verbose=2,
        )
        search.fit(X_train, y_train)
        full_pipeline = search.best_estimator_
        print(f"Best parameters: {search.best_params_}")
    else:
        full_pipeline.fit(X_train, y_train)

    # Evaluate
    y_pred = full_pipeline.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)

    print("\n" + "=" * 60)
    print(f"Test Accuracy: {accuracy:.1%}")
    print("=" * 60)
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred, target_names=["draaiboek", "nieuws", "rubriek"]))

    # Save model
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(full_pipeline, f)

    print(f"\n✓ Model saved to {MODEL_PATH}")


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def classify_pages():
    """Apply trained model to classify undefined pages."""
    print("Classifying undefined pages...")

    # Load model
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Model not found: {MODEL_PATH}\nRun with --train first."
        )

    with open(MODEL_PATH, "rb") as f:
        model = pickle.load(f)

    # Load input CSV
    df = pd.read_csv(INPUT_CSV)
    undefined = df[df["category"] == "undefined"].copy()

    print(f"Found {len(undefined)} undefined pages to classify")

    if len(undefined) == 0:
        print("No undefined pages found. Nothing to classify.")
        return

    # Classify
    filenames = undefined["filename"].values
    predictions = model.predict(filenames)

    # Update dataframe
    undefined["regex_category"] = undefined["category"]
    undefined["category"] = predictions
    undefined["classification_method"] = "ml"

    # Merge back
    df_classified = df.copy()
    df_classified.loc[df["category"] == "undefined", "category"] = predictions
    df_classified.loc[df["category"] == "undefined", "regex_category"] = "undefined"
    df_classified.loc[df["category"] == "undefined", "classification_method"] = "ml"

    # Save
    df_classified.to_csv(OUTPUT_CSV, index=False)

    print("\n" + "=" * 60)
    print("Classification Results:")
    print("=" * 60)
    print(predictions)
    print(f"\n✓ Results saved to {OUTPUT_CSV}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(description="ML Classification for RNW Pages")
    parser.add_argument(
        "--extract-features", action="store_true", help="Extract features from PDF/MD files"
    )
    parser.add_argument("--train", action="store_true", help="Train the classifier")
    parser.add_argument("--classify", action="store_true", help="Classify undefined pages")
    parser.add_argument(
        "--optimize",
        action="store_true",
        help="Run hyperparameter optimization during training",
    )
    parser.add_argument(
        "--force", action="store_true", help="Force re-extraction of features"
    )
    parser.add_argument("--all", action="store_true", help="Run all steps (extract, train, classify)")

    args = parser.parse_args()

    if args.all:
        extract_all_features(force=args.force)
        train_classifier(optimize=args.optimize)
        classify_pages()
    else:
        if args.extract_features:
            extract_all_features(force=args.force)
        if args.train:
            train_classifier(optimize=args.optimize)
        if args.classify:
            classify_pages()

        if not (args.extract_features or args.train or args.classify):
            parser.print_help()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main()

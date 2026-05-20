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
from pypdf import PdfReader
from scipy.stats import uniform
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import RandomizedSearchCV, train_test_split
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline
from tqdm import tqdm

# Suppress pypdf warnings
logging.getLogger("pypdf").setLevel(logging.ERROR)

# ---------------------------------------------------------------------------
# Default Configuration
# ---------------------------------------------------------------------------
DEFAULT_PATHS = {
    'pdfs': Path("kitlv_rnw_pdfs"),
    'markdown': Path("output_folders"),
    'annotations': Path("data/training/ml_training_annotations.csv"),
    'features': Path("data/ml_features"),
    'input_csv': Path("output_categorize.csv"),
    'output_csv': Path("output_classification.csv"),
    'model': Path("data/ml_model.pkl"),
}

DEFAULT_CPU_WORKERS = mp.cpu_count() - 1
RANDOM_STATE = 507

# Global configuration (set by parse_args)
CONFIG = {}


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

    # Collect all markdown files recursively
    tasks = []
    for md_path in sorted(CONFIG['markdown'].rglob("*.md")):
        filename = md_path.name

        # Derive PDF name from markdown filename
        # Pattern: {pdfname}page_{N}.md -> {pdfname}.pdf
        # Example: 1950-01page_1.md -> 1950-01.pdf
        pdf_name = filename.split('page_')[0] + '.pdf'
        pdf_path = CONFIG['pdfs'] / pdf_name

        if not pdf_path.exists():
            logging.debug(f"PDF not found for {filename}: {pdf_path}")
            continue

        # Store features in flat structure mirroring input
        relative_path = md_path.relative_to(CONFIG['markdown'])
        output_path = CONFIG['features'] / relative_path.with_suffix('.json')

        if not force and output_path.exists():
            continue

        tasks.append((md_path, pdf_path, output_path))

    if not tasks:
        print("All features already extracted. Use --force to re-extract.")
        return

    print(f"Processing {len(tasks)} files...")

    # Extract features in parallel
    with mp.Pool(CONFIG.get('workers', DEFAULT_CPU_WORKERS)) as pool:
        for filename, features in tqdm(
            pool.imap_unordered(process_file_for_features, tasks), total=len(tasks)
        ):
            if features is None:  # Already processed
                continue

            # Find the corresponding output path
            for md_path, pdf_path, output_path in tasks:
                if md_path.name == filename:
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    output_path.write_text(json.dumps(features, indent=2))
                    break

    print(f"✓ Features extracted and saved to {CONFIG['features']}")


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
        self.markdown_dir = Path(markdown_dir) if markdown_dir else CONFIG.get('markdown', DEFAULT_PATHS['markdown'])
        self.features_dir = Path(features_dir) if features_dir else CONFIG.get('features', DEFAULT_PATHS['features'])
        # Build index of markdown files for fast lookup
        self._md_file_index = {}
        for md_path in self.markdown_dir.rglob("*.md"):
            self._md_file_index[md_path.name] = md_path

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
        try:
            md_path = self._md_file_index.get(filename)
            if not md_path or not md_path.exists():
                logging.warning(f"Markdown file not found: {filename}")
                return ""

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
        try:
            # Find JSON file in features directory
            md_path = self._md_file_index.get(filename)
            if not md_path:
                logging.warning(f"Cannot find metadata for unknown file: {filename}")
                return np.array([0, 0, 0])

            relative_path = md_path.relative_to(self.markdown_dir)
            json_path = self.features_dir / relative_path.with_suffix('.json')

            if not json_path.exists():
                logging.warning(f"Feature file not found: {json_path}")
                return np.array([0, 0, 0])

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
    if not CONFIG['annotations'].exists():
        raise FileNotFoundError(
            f"Training data not found: {CONFIG['annotations']}\n"
            f"Ensure RNW-main submodule is present or provide manual annotations."
        )

    df = pd.read_csv(CONFIG['annotations'])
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
            n_jobs=CONFIG.get('workers', DEFAULT_CPU_WORKERS),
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
    CONFIG['model'].parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG['model'], "wb") as f:
        pickle.dump(full_pipeline, f)

    print(f"\n✓ Model saved to {CONFIG['model']}")


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def classify_pages():
    """Apply trained model to classify undefined pages."""
    print("Classifying undefined pages...")

    # Load model
    if not CONFIG['model'].exists():
        raise FileNotFoundError(
            f"Model not found: {CONFIG['model']}\nRun with --train first."
        )

    with open(CONFIG['model'], "rb") as f:
        model = pickle.load(f)

    # Load input CSV
    df = pd.read_csv(CONFIG['input_csv'])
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
    df_classified.to_csv(CONFIG['output_csv'], index=False)

    print("\n" + "=" * 60)
    print("Classification Results:")
    print("=" * 60)
    print(pd.Series(predictions).value_counts().to_dict())
    print(f"\n✓ Results saved to {CONFIG['output_csv']}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    global CONFIG

    parser = argparse.ArgumentParser(
        description="ML Classification for RNW Pages",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    # Actions
    parser.add_argument(
        "--extract-features", action="store_true", help="Extract features from PDF/MD files"
    )
    parser.add_argument("--train", action="store_true", help="Train the classifier")
    parser.add_argument("--classify", action="store_true", help="Classify undefined pages")
    parser.add_argument("--all", action="store_true", help="Run all steps (extract, train, classify)")

    # Options
    parser.add_argument(
        "--optimize",
        action="store_true",
        help="Run hyperparameter optimization during training",
    )
    parser.add_argument(
        "--force", action="store_true", help="Force re-extraction of features"
    )

    # Paths
    parser.add_argument("--pdfs", type=Path, default=DEFAULT_PATHS['pdfs'],
                        help=f"PDF directory (default: {DEFAULT_PATHS['pdfs']})")
    parser.add_argument("--markdown", type=Path, default=DEFAULT_PATHS['markdown'],
                        help=f"Markdown directory (default: {DEFAULT_PATHS['markdown']})")
    parser.add_argument("--annotations", type=Path, default=DEFAULT_PATHS['annotations'],
                        help=f"Training annotations CSV (default: {DEFAULT_PATHS['annotations']})")
    parser.add_argument("--features", type=Path, default=DEFAULT_PATHS['features'],
                        help=f"Features directory (default: {DEFAULT_PATHS['features']})")
    parser.add_argument("--input-csv", type=Path, default=DEFAULT_PATHS['input_csv'],
                        help=f"Input CSV from categorize.py (default: {DEFAULT_PATHS['input_csv']})")
    parser.add_argument("--output-csv", type=Path, default=DEFAULT_PATHS['output_csv'],
                        help=f"Output classification CSV (default: {DEFAULT_PATHS['output_csv']})")
    parser.add_argument("--model", type=Path, default=DEFAULT_PATHS['model'],
                        help=f"Model file path (default: {DEFAULT_PATHS['model']})")

    parser.add_argument("--workers", type=int, default=DEFAULT_CPU_WORKERS,
                        help=f"Number of worker processes (default: {DEFAULT_CPU_WORKERS})")

    args = parser.parse_args()

    # Set global config
    CONFIG = {
        'pdfs': args.pdfs,
        'markdown': args.markdown,
        'annotations': args.annotations,
        'features': args.features,
        'input_csv': args.input_csv,
        'output_csv': args.output_csv,
        'model': args.model,
        'workers': args.workers,
    }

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

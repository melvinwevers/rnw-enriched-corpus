#!/usr/bin/env python3
"""
Calculate evaluation metrics from annotated samples.

Supports two tasks:
- extraction: Precision/recall of song extraction from pages
- matching: Precision of Discogs matching

Usage:
    python evaluation/calculate_metrics.py --task extraction --input extraction_sample_annotated.csv
    python evaluation/calculate_metrics.py --task matching --input matching_sample_annotated.csv
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
import numpy as np


def calculate_extraction_metrics(df: pd.DataFrame) -> dict:
    """
    Calculate extraction quality metrics.

    Expected columns (filled by annotator):
    - total_songs_on_page: Ground truth count of songs on page
    - n_extracted: Number extracted by system
    - false_positives: Number of extracted items that aren't songs
    - title_errors: Count of title field errors
    - artist_errors: Count of artist field errors
    - label_errors: Count of label field errors
    """

    # Filter out header rows or empty annotations
    df = df[df['total_songs_on_page'].notna()].copy()
    df = df[df['total_songs_on_page'] != ''].copy()

    # Convert annotation columns to numeric
    for col in ['total_songs_on_page', 'false_positives', 'title_errors', 'artist_errors', 'label_errors']:
        df[col] = pd.to_numeric(df[col], errors='coerce')

    # Remove rows with missing critical annotations
    df = df.dropna(subset=['total_songs_on_page'])

    if len(df) == 0:
        print("ERROR: No valid annotations found. Check that columns are filled.")
        sys.exit(1)

    print(f"\nProcessing {len(df)} annotated pages...")

    # === Page-level metrics ===
    # Recall: proportion of songs on page that were extracted
    df['recall'] = df['n_extracted'] / df['total_songs_on_page'].replace(0, np.nan)

    # Precision: proportion of extractions that are true songs
    df['precision'] = (df['n_extracted'] - df['false_positives'].fillna(0)) / df['n_extracted'].replace(0, np.nan)

    # F1 score
    df['f1'] = 2 * (df['precision'] * df['recall']) / (df['precision'] + df['recall'])

    # === Field-level accuracy (for correctly extracted songs) ===
    # True positives = n_extracted - false_positives
    df['true_positives'] = df['n_extracted'] - df['false_positives'].fillna(0)

    # Field accuracy = (true_positives - field_errors) / true_positives
    df['title_accuracy'] = (df['true_positives'] - df['title_errors'].fillna(0)) / df['true_positives'].replace(0, np.nan)
    df['artist_accuracy'] = (df['true_positives'] - df['artist_errors'].fillna(0)) / df['true_positives'].replace(0, np.nan)
    df['label_accuracy'] = (df['true_positives'] - df['label_errors'].fillna(0)) / df['true_positives'].replace(0, np.nan)

    # === Aggregate metrics ===
    metrics = {}

    # Overall extraction performance
    total_songs_gt = df['total_songs_on_page'].sum()
    total_extracted = df['n_extracted'].sum()
    total_false_positives = df['false_positives'].fillna(0).sum()
    total_true_positives = total_extracted - total_false_positives

    metrics['total_pages'] = len(df)
    metrics['total_songs_ground_truth'] = int(total_songs_gt)
    metrics['total_extracted'] = int(total_extracted)
    metrics['total_true_positives'] = int(total_true_positives)
    metrics['total_false_positives'] = int(total_false_positives)
    metrics['total_false_negatives'] = int(total_songs_gt - total_true_positives)

    # Micro-averaged metrics (treat all songs equally)
    metrics['recall_micro'] = total_true_positives / total_songs_gt if total_songs_gt > 0 else 0
    metrics['precision_micro'] = total_true_positives / total_extracted if total_extracted > 0 else 0
    metrics['f1_micro'] = 2 * metrics['recall_micro'] * metrics['precision_micro'] / (metrics['recall_micro'] + metrics['precision_micro']) if (metrics['recall_micro'] + metrics['precision_micro']) > 0 else 0

    # Macro-averaged metrics (average page-level metrics)
    metrics['recall_macro'] = df['recall'].mean()
    metrics['precision_macro'] = df['precision'].mean()
    metrics['f1_macro'] = df['f1'].mean()

    # Field accuracy (among correctly extracted songs)
    total_title_errors = df['title_errors'].fillna(0).sum()
    total_artist_errors = df['artist_errors'].fillna(0).sum()
    total_label_errors = df['label_errors'].fillna(0).sum()

    metrics['title_accuracy'] = (total_true_positives - total_title_errors) / total_true_positives if total_true_positives > 0 else 0
    metrics['artist_accuracy'] = (total_true_positives - total_artist_errors) / total_true_positives if total_true_positives > 0 else 0
    metrics['label_accuracy'] = (total_true_positives - total_label_errors) / total_true_positives if total_true_positives > 0 else 0

    # Breakdown by document type
    if 'doc_type' in df.columns:
        metrics['by_doc_type'] = {}
        for doc_type in df['doc_type'].unique():
            if pd.isna(doc_type):
                continue
            subset = df[df['doc_type'] == doc_type]
            gt = subset['total_songs_on_page'].sum()
            ext = subset['n_extracted'].sum()
            fp = subset['false_positives'].fillna(0).sum()
            tp = ext - fp

            metrics['by_doc_type'][doc_type] = {
                'n_pages': len(subset),
                'recall': tp / gt if gt > 0 else 0,
                'precision': tp / ext if ext > 0 else 0,
            }

    # Breakdown by year period
    if 'year' in df.columns:
        df['year_period'] = pd.cut(
            df['year'],
            bins=[1949, 1955, 1960, 1966],
            labels=['1950-1955', '1956-1960', '1961-1966']
        )
        metrics['by_year_period'] = {}
        for period in df['year_period'].cat.categories:
            subset = df[df['year_period'] == period]
            if len(subset) == 0:
                continue
            gt = subset['total_songs_on_page'].sum()
            ext = subset['n_extracted'].sum()
            fp = subset['false_positives'].fillna(0).sum()
            tp = ext - fp

            metrics['by_year_period'][str(period)] = {
                'n_pages': len(subset),
                'recall': tp / gt if gt > 0 else 0,
                'precision': tp / ext if ext > 0 else 0,
            }

    return metrics


def calculate_matching_metrics(df: pd.DataFrame) -> dict:
    """
    Calculate Discogs matching quality metrics.

    Expected columns (filled by annotator):
    - match_correct: yes / no / partial / unknown / na
    - error_type: wrong_title / wrong_artist / wrong_release / not_in_discogs / extraction_error / other
    - confidence: high / medium / low
    """

    # Filter out header rows
    df = df[df['match_correct'].notna()].copy()
    df = df[df['match_correct'] != ''].copy()

    if len(df) == 0:
        print("ERROR: No valid annotations found. Check that 'match_correct' column is filled.")
        sys.exit(1)

    print(f"\nProcessing {len(df)} annotated records...")

    # Normalize annotation values
    df['match_correct'] = df['match_correct'].str.lower().str.strip()
    df['error_type'] = df['error_type'].fillna('').str.lower().str.strip()
    df['confidence'] = df['confidence'].fillna('').str.lower().str.strip()

    # Separate matched and unmatched records
    df_matched = df[df['match_method'] != 'none'].copy()
    df_unmatched = df[df['match_method'] == 'none'].copy()

    metrics = {}
    metrics['total_records'] = len(df)
    metrics['matched_records'] = len(df_matched)
    metrics['unmatched_records'] = len(df_unmatched)

    # === Matched records: Precision ===
    if len(df_matched) > 0:
        correct = df_matched['match_correct'].isin(['yes', 'y']).sum()
        partial = df_matched['match_correct'].isin(['partial', 'p']).sum()
        incorrect = df_matched['match_correct'].isin(['no', 'n']).sum()
        unknown = df_matched['match_correct'].isin(['unknown', 'u', '?']).sum()

        metrics['matched'] = {
            'total': len(df_matched),
            'correct': int(correct),
            'partial': int(partial),
            'incorrect': int(incorrect),
            'unknown': int(unknown),
            'precision_strict': correct / len(df_matched),  # Only 'yes' counts as correct
            'precision_lenient': (correct + partial) / len(df_matched),  # 'yes' or 'partial'
        }

        # Breakdown by match method
        metrics['matched']['by_method'] = {}
        for method in df_matched['match_method'].unique():
            if pd.isna(method):
                continue
            subset = df_matched[df_matched['match_method'] == method]
            corr = subset['match_correct'].isin(['yes', 'y']).sum()
            part = subset['match_correct'].isin(['partial', 'p']).sum()

            metrics['matched']['by_method'][method] = {
                'n': len(subset),
                'precision_strict': corr / len(subset),
                'precision_lenient': (corr + part) / len(subset),
            }

        # Breakdown by match score bins
        df_matched['score_bin'] = pd.cut(
            df_matched['match_score'],
            bins=[0, 0.5, 0.75, 1.0],
            labels=['low', 'medium', 'high']
        )
        metrics['matched']['by_score_bin'] = {}
        for score_bin in ['low', 'medium', 'high']:
            subset = df_matched[df_matched['score_bin'] == score_bin]
            if len(subset) == 0:
                continue
            corr = subset['match_correct'].isin(['yes', 'y']).sum()
            part = subset['match_correct'].isin(['partial', 'p']).sum()

            metrics['matched']['by_score_bin'][score_bin] = {
                'n': len(subset),
                'precision_strict': corr / len(subset),
                'precision_lenient': (corr + part) / len(subset),
            }

        # Breakdown by label type
        if 'label_type' in df_matched.columns:
            metrics['matched']['by_label_type'] = {}
            for label_type in df_matched['label_type'].unique():
                if pd.isna(label_type):
                    continue
                subset = df_matched[df_matched['label_type'] == label_type]
                corr = subset['match_correct'].isin(['yes', 'y']).sum()
                part = subset['match_correct'].isin(['partial', 'p']).sum()

                metrics['matched']['by_label_type'][label_type] = {
                    'n': len(subset),
                    'precision_strict': corr / len(subset),
                    'precision_lenient': (corr + part) / len(subset),
                }

        # Error type analysis (for incorrect matches)
        error_counts = df_matched[df_matched['match_correct'].isin(['no', 'n'])]['error_type'].value_counts()
        metrics['matched']['error_types'] = error_counts.to_dict()

    # === Unmatched records: Manual search success rate ===
    if len(df_unmatched) > 0:
        # Count how many annotators could find manually
        # Check 'notes' column for manual Discogs URLs
        manual_found = 0
        not_in_discogs = df_unmatched['error_type'].str.contains('not_in_discogs', na=False).sum()
        extraction_error = df_unmatched['error_type'].str.contains('extraction_error', na=False).sum()

        # Also check if notes contain discogs.com URLs
        if 'notes' in df_unmatched.columns:
            manual_found = df_unmatched['notes'].fillna('').str.contains('discogs.com', case=False).sum()

        metrics['unmatched'] = {
            'total': len(df_unmatched),
            'manual_found': int(manual_found),  # Annotator found on Discogs
            'not_in_discogs': int(not_in_discogs),  # Confirmed not in Discogs
            'extraction_error': int(extraction_error),  # Extraction was wrong (title/artist)
            'matchable_rate': manual_found / len(df_unmatched) if len(df_unmatched) > 0 else 0,  # Upper bound on recall
        }

        # Breakdown by label type
        if 'label_type' in df_unmatched.columns:
            metrics['unmatched']['by_label_type'] = df_unmatched['label_type'].value_counts().to_dict()

    return metrics


def print_extraction_metrics(metrics: dict):
    """Pretty-print extraction metrics."""
    print("\n" + "="*70)
    print("EXTRACTION QUALITY METRICS")
    print("="*70)

    print(f"\n📊 Overall Performance:")
    print(f"  Pages annotated:           {metrics['total_pages']}")
    print(f"  Songs (ground truth):      {metrics['total_songs_ground_truth']}")
    print(f"  Songs extracted:           {metrics['total_extracted']}")
    print(f"  True positives:            {metrics['total_true_positives']}")
    print(f"  False positives:           {metrics['total_false_positives']}")
    print(f"  False negatives:           {metrics['total_false_negatives']}")

    print(f"\n🎯 Extraction Performance (Micro-averaged):")
    print(f"  Recall:     {metrics['recall_micro']:.1%}  (detected {metrics['recall_micro']*100:.1f}% of songs)")
    print(f"  Precision:  {metrics['precision_micro']:.1%}  ({metrics['precision_micro']*100:.1f}% of extractions are correct)")
    print(f"  F1 Score:   {metrics['f1_micro']:.1%}")

    print(f"\n📈 Extraction Performance (Macro-averaged - page level):")
    print(f"  Recall:     {metrics['recall_macro']:.1%}")
    print(f"  Precision:  {metrics['precision_macro']:.1%}")
    print(f"  F1 Score:   {metrics['f1_macro']:.1%}")

    print(f"\n✅ Field Accuracy (among correctly extracted songs):")
    print(f"  Title:   {metrics['title_accuracy']:.1%}  (exact match)")
    print(f"  Artist:  {metrics['artist_accuracy']:.1%}  (exact match)")
    print(f"  Label:   {metrics['label_accuracy']:.1%}  (exact match)")

    if 'by_doc_type' in metrics:
        print(f"\n📄 By Document Type:")
        for doc_type, stats in metrics['by_doc_type'].items():
            print(f"  {doc_type:20s} (n={stats['n_pages']:3d}):  Recall={stats['recall']:.1%}  Precision={stats['precision']:.1%}")

    if 'by_year_period' in metrics:
        print(f"\n📅 By Time Period:")
        for period, stats in metrics['by_year_period'].items():
            print(f"  {period:15s} (n={stats['n_pages']:3d}):  Recall={stats['recall']:.1%}  Precision={stats['precision']:.1%}")

    print("\n" + "="*70)


def print_matching_metrics(metrics: dict):
    """Pretty-print matching metrics."""
    print("\n" + "="*70)
    print("DISCOGS MATCHING QUALITY METRICS")
    print("="*70)

    print(f"\n📊 Sample Overview:")
    print(f"  Total records:      {metrics['total_records']}")
    print(f"  Matched:            {metrics['matched_records']} ({metrics['matched_records']/metrics['total_records']*100:.1f}%)")
    print(f"  Unmatched:          {metrics['unmatched_records']} ({metrics['unmatched_records']/metrics['total_records']*100:.1f}%)")

    if 'matched' in metrics:
        m = metrics['matched']
        print(f"\n🎯 Matching Precision (for matched records):")
        print(f"  Total matched:      {m['total']}")
        print(f"  Correct:            {m['correct']} ({m['correct']/m['total']*100:.1f}%)")
        print(f"  Partial:            {m['partial']} ({m['partial']/m['total']*100:.1f}%)")
        print(f"  Incorrect:          {m['incorrect']} ({m['incorrect']/m['total']*100:.1f}%)")
        print(f"  Unknown:            {m['unknown']} ({m['unknown']/m['total']*100:.1f}%)")
        print(f"\n  Precision (strict):  {m['precision_strict']:.1%}  (only 'yes' counts)")
        print(f"  Precision (lenient): {m['precision_lenient']:.1%}  ('yes' or 'partial')")

        if 'by_method' in m:
            print(f"\n📋 By Match Method:")
            for method, stats in m['by_method'].items():
                print(f"  {method:20s} (n={stats['n']:3d}):  Precision(strict)={stats['precision_strict']:.1%}  Precision(lenient)={stats['precision_lenient']:.1%}")

        if 'by_score_bin' in m:
            print(f"\n📊 By Match Score:")
            for score_bin, stats in m['by_score_bin'].items():
                print(f"  {score_bin:10s} score (n={stats['n']:3d}):  Precision(strict)={stats['precision_strict']:.1%}  Precision(lenient)={stats['precision_lenient']:.1%}")

        if 'by_label_type' in m:
            print(f"\n🏷️  By Label Type:")
            for label_type, stats in m['by_label_type'].items():
                print(f"  {label_type:15s} (n={stats['n']:3d}):  Precision(strict)={stats['precision_strict']:.1%}  Precision(lenient)={stats['precision_lenient']:.1%}")

        if m['error_types']:
            print(f"\n❌ Error Types (for incorrect matches):")
            for error_type, count in sorted(m['error_types'].items(), key=lambda x: -x[1]):
                if error_type:
                    print(f"  {error_type:25s}: {count}")

    if 'unmatched' in metrics:
        u = metrics['unmatched']
        print(f"\n🔍 Unmatched Records Analysis:")
        print(f"  Total unmatched:       {u['total']}")
        print(f"  Manual found (Discogs): {u['manual_found']} ({u['matchable_rate']:.1%})")
        print(f"  Not in Discogs:        {u['not_in_discogs']}")
        print(f"  Extraction error:      {u['extraction_error']}")
        print(f"\n  → Estimated recall upper bound: {u['matchable_rate']:.1%}")
        print(f"    (if we matched all manually-findable records)")

        if 'by_label_type' in u:
            print(f"\n  Unmatched by label type:")
            for label_type, count in sorted(u['by_label_type'].items(), key=lambda x: -x[1]):
                print(f"    {label_type:15s}: {count}")

    print("\n" + "="*70)


def main():
    parser = argparse.ArgumentParser(description="Calculate evaluation metrics from annotated samples")
    parser.add_argument(
        '--task',
        choices=['extraction', 'matching'],
        required=True,
        help='Evaluation task type'
    )
    parser.add_argument(
        '--input',
        type=Path,
        required=True,
        help='Path to annotated CSV file'
    )
    parser.add_argument(
        '--output',
        type=Path,
        help='Optional: Save metrics as JSON'
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(f"ERROR: Input file not found: {args.input}")
        sys.exit(1)

    print(f"Loading annotations from: {args.input}")
    df = pd.read_csv(args.input, comment='#')

    if args.task == 'extraction':
        metrics = calculate_extraction_metrics(df)
        print_extraction_metrics(metrics)
    else:  # matching
        metrics = calculate_matching_metrics(df)
        print_matching_metrics(metrics)

    if args.output:
        import json
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, 'w') as f:
            json.dump(metrics, f, indent=2)
        print(f"\n💾 Metrics saved to: {args.output}")


if __name__ == '__main__':
    main()

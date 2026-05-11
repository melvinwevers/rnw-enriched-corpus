#!/usr/bin/env python3
"""
Stratified sampling of music references for matching quality evaluation.

Samples records across:
- Match method (catno, title_artist, none)
- Match score (for matched records)
- Label type (Western commercial, Indonesian, internal/unknown)
- Time periods (1950-1955, 1956-1960, 1961-1966)

Output: CSV with sampled records + Discogs metadata for validation
"""

import argparse
import json
import random
import re
from pathlib import Path

import pandas as pd


def load_music_references(enriched_path: Path) -> pd.DataFrame:
    """Load all music references from enriched JSONL."""
    records = []
    with open(enriched_path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    df = pd.DataFrame(records)

    # Parse year from date
    df['year'] = pd.to_datetime(df['date'], errors='coerce').dt.year

    return df


def classify_label_type(label: str) -> str:
    """Classify label into categories."""
    if pd.isna(label) or not label:
        return 'unknown'

    label_lower = str(label).lower().strip()

    # Internal/in-house labels
    internal_labels = {
        'e.o.', 'eo', 'e.o', 'e.0.', 'ulp', 'nru', 'omr', 'sam', 'cid',
        'irama', 'tono', 'unie', 'unie l.p.', 'rad.ned.', 'radioned.',
        'radioned', 'nz', 'band', 'lp', 'l.p.', 'pl', 'g', 'm', 'u', 'u.'
    }
    if label_lower in internal_labels:
        return 'internal'

    # Western commercial labels
    western_labels = {
        'hmv', 'h.m.v.', 'decca', 'columbia', 'col', 'col.', 'philips', 'phil',
        'phil.', 'capitol', 'cap', 'cap.', 'parlophone', 'parl', 'parl.',
        'mercury', 'merc', 'merc.', 'brunswick', 'brunsw', 'brunsw.', 'polydor',
        'mgm', 'm.g.m.', 'rca', 'r.c.a.', 'london', 'lond', 'lond.', 'oriole',
        'telefunken', 'telef', 'tel', 'fontana', 'font', 'pathé', 'pathe',
        'odeon', 'continental', 'coral'
    }
    if label_lower in western_labels or any(label_lower.startswith(w) for w in western_labels):
        return 'western'

    # Indonesian commercial labels
    indonesian_labels = {
        'irama', 'remaco', 'dimita', 'canary', 'cupol', 'lokananta', 'dimita',
        'nirwana', 'mardi-muljo', 'mardi', 'muljo'
    }
    if label_lower in indonesian_labels:
        return 'indonesian'

    return 'other'


def add_stratification_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add columns for stratified sampling."""

    # Match status
    df['matched'] = df['match_method'] != 'none'

    # Match method category
    df['match_method_cat'] = df['match_method'].replace({
        'catno': 'catalog_match',
        'title_artist': 'title_artist_match',
        'none': 'no_match'
    })

    # Match score bins (for matched records only)
    df['match_score_bin'] = pd.cut(
        df.loc[df['matched'], 'match_score'],
        bins=[0, 0.5, 0.75, 1.0],
        labels=['low_score', 'medium_score', 'high_score'],
        include_lowest=True
    )

    # Label type
    df['label_type'] = df['label'].apply(classify_label_type)

    # Year period
    df['year_period'] = pd.cut(
        df['year'],
        bins=[1949, 1955, 1960, 1966],
        labels=['1950-1955', '1956-1960', '1961-1966']
    )

    return df


def stratified_sample(df: pd.DataFrame, n_total: int = 300, seed: int = 42) -> pd.DataFrame:
    """
    Stratified sampling prioritizing:
    1. Match method (oversampling matched records for validation)
    2. Within matched: score bins and label types
    3. Within unmatched: label types and time periods
    """
    random.seed(seed)

    # Split matched and unmatched
    df_matched = df[df['matched']].copy()
    df_unmatched = df[~df['matched']].copy()

    # Allocate samples: 70% matched, 30% unmatched (to validate matches deeply)
    n_matched_target = int(n_total * 0.7)
    n_unmatched_target = n_total - n_matched_target

    # === Sample matched records ===
    # Stratify by: match_method x match_score_bin x label_type
    matched_strata = df_matched.groupby(
        ['match_method_cat', 'match_score_bin', 'label_type'],
        dropna=False
    ).size()

    # Proportional allocation
    matched_targets = (matched_strata / matched_strata.sum() * n_matched_target).round().astype(int)

    # Adjust to sum to n_matched_target
    diff = n_matched_target - matched_targets.sum()
    if diff > 0:
        largest = matched_targets.nlargest(diff).index
        for idx in largest:
            matched_targets[idx] += 1
    elif diff < 0:
        largest = matched_targets.nlargest(-diff).index
        for idx in largest:
            matched_targets[idx] = max(0, matched_targets[idx] - 1)

    # Sample within strata
    matched_samples = []
    for (method, score_bin, label_type), target_n in matched_targets.items():
        if target_n == 0:
            continue

        stratum = df_matched[
            (df_matched['match_method_cat'] == method) &
            (df_matched['match_score_bin'] == score_bin) &
            (df_matched['label_type'] == label_type)
        ]

        if len(stratum) == 0:
            continue

        n_sample = min(target_n, len(stratum))
        matched_samples.append(stratum.sample(n=n_sample, random_state=seed))

    df_matched_sample = pd.concat(matched_samples, ignore_index=True) if matched_samples else pd.DataFrame()

    # === Sample unmatched records ===
    # Stratify by: label_type x year_period
    unmatched_strata = df_unmatched.groupby(['label_type', 'year_period'], dropna=False).size()

    # Proportional allocation
    unmatched_targets = (unmatched_strata / unmatched_strata.sum() * n_unmatched_target).round().astype(int)

    # Adjust to sum
    diff = n_unmatched_target - unmatched_targets.sum()
    if diff > 0:
        largest = unmatched_targets.nlargest(diff).index
        for idx in largest:
            unmatched_targets[idx] += 1
    elif diff < 0:
        largest = unmatched_targets.nlargest(-diff).index
        for idx in largest:
            unmatched_targets[idx] = max(0, unmatched_targets[idx] - 1)

    # Sample within strata
    unmatched_samples = []
    for (label_type, year_period), target_n in unmatched_targets.items():
        if target_n == 0:
            continue

        stratum = df_unmatched[
            (df_unmatched['label_type'] == label_type) &
            (df_unmatched['year_period'] == year_period)
        ]

        if len(stratum) == 0:
            continue

        n_sample = min(target_n, len(stratum))
        unmatched_samples.append(stratum.sample(n=n_sample, random_state=seed))

    df_unmatched_sample = pd.concat(unmatched_samples, ignore_index=True) if unmatched_samples else pd.DataFrame()

    # Combine and sort
    df_sample = pd.concat([df_matched_sample, df_unmatched_sample], ignore_index=True)
    df_sample = df_sample.sort_values(['matched', 'year', 'source_file']).reset_index(drop=True)

    return df_sample


def create_annotation_template(df_sample: pd.DataFrame, output_path: Path) -> None:
    """Create CSV template for manual annotation of matching quality."""

    # Select relevant columns for annotation
    annotation_cols = [
        'source_file', 'date', 'title', 'artists', 'label', 'catalog_number',
        'match_method', 'match_score', 'discogs_url', 'discogs_release_id',
        'match_title', 'match_artist', 'discogs_genres', 'discogs_styles',
        'discogs_country', 'discogs_year', 'label_type', 'year_period'
    ]

    df_annotation = df_sample[annotation_cols].copy()

    # Convert list columns to strings for CSV
    for col in ['artists', 'discogs_genres', 'discogs_styles']:
        if col in df_annotation.columns:
            df_annotation[col] = df_annotation[col].apply(
                lambda x: '; '.join(str(i) for i in x) if isinstance(x, list) else str(x)
            )

    # Add annotation columns
    df_annotation['match_correct'] = ''  # yes / no / partial / unknown
    df_annotation['error_type'] = ''     # wrong_title / wrong_artist / wrong_release / not_in_discogs / other
    df_annotation['confidence'] = ''     # high / medium / low (annotator's confidence in their judgment)
    df_annotation['notes'] = ''

    # Column descriptions
    descriptions = {
        'source_file': 'Source page filename',
        'date': 'Broadcast date',
        'title': 'Extracted song title',
        'artists': 'Extracted artists (semicolon-separated)',
        'label': 'Extracted record label',
        'catalog_number': 'Extracted catalog number',
        'match_method': 'Matching method used (catno/title_artist/none)',
        'match_score': 'Fuzzy match score (0-1)',
        'discogs_url': 'URL to Discogs release (click to verify)',
        'discogs_release_id': 'Discogs release ID',
        'match_title': 'Title from Discogs',
        'match_artist': 'Artist from Discogs',
        'discogs_genres': 'Genres from Discogs',
        'discogs_styles': 'Styles from Discogs',
        'discogs_country': 'Country from Discogs',
        'discogs_year': 'Release year from Discogs',
        'label_type': 'Label category (western/indonesian/internal/other)',
        'year_period': 'Broadcast period',
        'match_correct': '[ANNOTATE] Is Discogs match correct? (yes/no/partial/unknown/na)',
        'error_type': '[ANNOTATE] If wrong: wrong_title/wrong_artist/wrong_release/not_in_discogs/extraction_error/other',
        'confidence': '[ANNOTATE] Confidence in judgment (high/medium/low)',
        'notes': '[ANNOTATE] Free text observations',
    }

    # Save with guide
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("# Matching Quality Annotation Template\n")
        f.write("# Instructions:\n")
        f.write("#  1. For MATCHED records (match_method != 'none'):\n")
        f.write("#     - Click discogs_url to open the release page\n")
        f.write("#     - Verify if it matches the extracted title/artist/label\n")
        f.write("#     - Fill: match_correct (yes/no/partial), error_type if wrong\n")
        f.write("#  2. For UNMATCHED records (match_method == 'none'):\n")
        f.write("#     - Manually search Discogs for the title/artist\n")
        f.write("#     - Fill: match_correct='na', error_type (not_in_discogs / extraction_error / other)\n")
        f.write("#     - If you find it, note the correct URL in 'notes'\n")
        f.write("#  3. Use 'confidence' to flag uncertain cases\n")
        f.write("#\n")
        for col, desc in descriptions.items():
            f.write(f"# {col}: {desc}\n")
        f.write("#\n\n")

    # Append CSV
    df_annotation.to_csv(output_path, mode='a', index=False)

    print(f"Created annotation template: {output_path}")
    print(f"  Total records: {len(df_annotation)}")
    print(f"\nDistribution:")
    print(f"  By match_method:\n{df_annotation['match_method'].value_counts()}")
    print(f"\n  By label_type:\n{df_annotation['label_type'].value_counts()}")
    print(f"\n  By year_period:\n{df_annotation['year_period'].value_counts()}")

    matched = df_annotation['match_method'] != 'none'
    if matched.any():
        print(f"\n  Match scores (matched only):")
        print(df_annotation.loc[matched, 'match_score'].describe())


def main():
    parser = argparse.ArgumentParser(
        description="Sample music references for matching quality evaluation"
    )
    parser.add_argument(
        '--enriched',
        type=Path,
        default=Path('assets/extraction/music_references_enriched.jsonl'),
        help='Path to enriched music references JSONL'
    )
    parser.add_argument(
        '--output',
        type=Path,
        default=Path('evaluation/matching_sample.csv'),
        help='Output CSV path'
    )
    parser.add_argument(
        '--n',
        type=int,
        default=300,
        help='Total number of records to sample'
    )
    parser.add_argument(
        '--seed',
        type=int,
        default=42,
        help='Random seed for reproducibility'
    )
    args = parser.parse_args()

    print("Loading music references...")
    df = load_music_references(args.enriched)
    print(f"  Loaded {len(df):,} music references")
    print(f"  Matched: {(df['match_method'] != 'none').sum():,} ({(df['match_method'] != 'none').mean()*100:.1f}%)")

    print("\nAdding stratification columns...")
    df = add_stratification_columns(df)

    print(f"\nStratified sampling {args.n} records...")
    df_sample = stratified_sample(df, n_total=args.n, seed=args.seed)

    print("\nCreating annotation template...")
    create_annotation_template(df_sample, args.output)

    print("\n✓ Done! Next steps:")
    print(f"  1. Open {args.output} in your spreadsheet editor")
    print(f"  2. For matched records, verify Discogs URLs")
    print(f"  3. For unmatched records, attempt manual search")
    print(f"  4. Save as: {args.output.parent / (args.output.stem + '_annotated.csv')}")
    print(f"  5. Run: python evaluation/calculate_metrics.py --task matching --input {args.output.parent / (args.output.stem + '_annotated.csv')}")


if __name__ == '__main__':
    main()

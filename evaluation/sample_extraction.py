#!/usr/bin/env python3
"""
Stratified sampling of pages for extraction quality evaluation.

Samples pages containing music content across:
- Document types (muziekprogramma, dagrapport)
- Time periods (1950-1966)
- Extraction density (low/medium/high songs per page)
- Match rates (proportion of extracted songs that matched Discogs)

Output: CSV with sampled pages + metadata for annotation
"""

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd


def load_music_references(enriched_path: Path) -> pd.DataFrame:
    """Load all music references from enriched JSONL."""
    records = []
    with open(enriched_path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    return pd.DataFrame(records)


def find_music_pages(output_folders: Path) -> list[Path]:
    """Find all pages that were processed for music extraction."""
    # Read from the extraction checkpoint to get list of processed files
    checkpoint_path = Path("assets/extraction/music_extraction_checkpoint.json")
    if checkpoint_path.exists():
        with open(checkpoint_path) as f:
            processed_files = set(json.load(f))
        return [output_folders / f for f in processed_files if (output_folders / f).exists()]
    else:
        # Fallback: infer from music_references.jsonl
        print("Warning: No checkpoint found, inferring pages from source_file field")
        return []


def get_page_metadata(page_path: Path, df_refs: pd.DataFrame) -> dict:
    """Extract metadata for a single page."""
    page_name = page_path.name

    # Get all extractions from this page
    page_refs = df_refs[df_refs['source_file'] == page_name]

    if len(page_refs) == 0:
        return None

    # Parse year from filename (YYYY-MMpage_NNN.md)
    year_match = page_name.split('-')[0] if '-' in page_name else None
    try:
        year = int(year_match) if year_match else None
    except ValueError:
        year = None

    # Get document type from first record (all records from same page have same doc_type)
    doc_type = page_refs.iloc[0].get('doc_type', 'unknown')

    # Count extractions and matches
    n_extracted = len(page_refs)
    n_matched = page_refs['match_method'].ne('none').sum()
    match_rate = n_matched / n_extracted if n_extracted > 0 else 0.0

    # Get date
    date = page_refs.iloc[0].get('date', None)

    return {
        'page_name': page_name,
        'page_path': str(page_path),
        'year': year,
        'date': date,
        'doc_type': doc_type,
        'n_extracted': n_extracted,
        'n_matched': n_matched,
        'match_rate': match_rate,
    }


def stratified_sample(df_pages: pd.DataFrame, n_total: int = 150, seed: int = 42) -> pd.DataFrame:
    """
    Stratified sampling across multiple dimensions.

    Strata:
    - doc_type: muziekprogramma vs dagrapport
    - year_period: 1950-1955, 1956-1960, 1961-1966
    - extraction_density: low (1-2), medium (3-5), high (6+)
    - match_rate_bin: low (<0.3), medium (0.3-0.7), high (>0.7)
    """
    random.seed(seed)

    # Add stratification columns
    df_pages['year_period'] = pd.cut(
        df_pages['year'],
        bins=[1949, 1955, 1960, 1966],
        labels=['1950-1955', '1956-1960', '1961-1966']
    )

    df_pages['extraction_density'] = pd.cut(
        df_pages['n_extracted'],
        bins=[0, 2, 5, float('inf')],
        labels=['low', 'medium', 'high']
    )

    df_pages['match_rate_bin'] = pd.cut(
        df_pages['match_rate'],
        bins=[0, 0.3, 0.7, 1.0],
        labels=['low_match', 'medium_match', 'high_match']
    )

    # Define primary strata (doc_type x year_period)
    strata_cols = ['doc_type', 'year_period']
    strata_counts = df_pages.groupby(strata_cols).size()

    # Calculate target samples per stratum (proportional)
    strata_targets = (strata_counts / strata_counts.sum() * n_total).round().astype(int)

    # Adjust to ensure total equals n_total
    diff = n_total - strata_targets.sum()
    if diff > 0:
        # Add to largest strata
        largest = strata_targets.nlargest(diff).index
        for idx in largest:
            strata_targets[idx] += 1
    elif diff < 0:
        # Remove from largest strata
        largest = strata_targets.nlargest(-diff).index
        for idx in largest:
            strata_targets[idx] -= 1

    # Sample within each primary stratum
    samples = []
    for (doc_type, year_period), target_n in strata_targets.items():
        stratum = df_pages[
            (df_pages['doc_type'] == doc_type) &
            (df_pages['year_period'] == year_period)
        ]

        if len(stratum) == 0:
            continue

        # Further sub-sample to balance secondary strata (extraction density, match rate)
        # Try to get diverse samples within this primary stratum
        n_to_sample = min(target_n, len(stratum))

        if n_to_sample >= len(stratum):
            # Take all
            sampled = stratum
        else:
            # Stratify by secondary dimensions if possible
            secondary_strata = stratum.groupby(['extraction_density', 'match_rate_bin'], dropna=False)
            if len(secondary_strata) > 0:
                # Proportional sampling within secondary strata
                sampled_indices = []
                remaining = n_to_sample

                for (density, match_bin), group in secondary_strata:
                    if remaining == 0:
                        break
                    n_sec = max(1, int(len(group) / len(stratum) * n_to_sample))
                    n_sec = min(n_sec, remaining, len(group))
                    sampled_indices.extend(group.sample(n=n_sec, random_state=seed).index)
                    remaining -= n_sec

                # If we still need more, randomly sample from remainder
                if remaining > 0:
                    unsampled = stratum.drop(sampled_indices)
                    if len(unsampled) > 0:
                        sampled_indices.extend(
                            unsampled.sample(n=min(remaining, len(unsampled)), random_state=seed).index
                        )

                sampled = stratum.loc[sampled_indices]
            else:
                sampled = stratum.sample(n=n_to_sample, random_state=seed)

        samples.append(sampled)

    df_sample = pd.concat(samples, ignore_index=True)

    # Sort by year and page name for easier annotation
    df_sample = df_sample.sort_values(['year', 'page_name']).reset_index(drop=True)

    return df_sample


def create_annotation_template(df_sample: pd.DataFrame, output_path: Path) -> None:
    """Create CSV template for manual annotation."""

    # Annotation columns
    df_annotation = df_sample[[
        'page_name', 'page_path', 'year', 'date', 'doc_type',
        'n_extracted', 'n_matched', 'match_rate'
    ]].copy()

    # Add annotation columns (to be filled by annotator)
    df_annotation['total_songs_on_page'] = ''  # Annotator counts manually from page
    df_annotation['extraction_recall'] = ''   # Auto-calculated: n_extracted / total_songs_on_page
    df_annotation['false_positives'] = ''     # Annotator counts: how many extracted aren't actually songs
    df_annotation['extraction_precision'] = ''  # Auto-calculated: (n_extracted - false_positives) / n_extracted
    df_annotation['title_errors'] = ''        # Count of title field errors (wrong/missing/partial)
    df_annotation['artist_errors'] = ''       # Count of artist field errors
    df_annotation['label_errors'] = ''        # Count of label field errors
    df_annotation['notes'] = ''               # Free text notes

    # Add column descriptions as first row (will be filtered out during metric calculation)
    descriptions = {
        'page_name': 'Filename',
        'page_path': 'Full path to markdown file',
        'year': 'Broadcast year',
        'date': 'Broadcast date (YYYY-MM-DD)',
        'doc_type': 'Document type (muziekprogramma/dagrapport)',
        'n_extracted': 'Number of songs extracted by LLM',
        'n_matched': 'Number matched to Discogs',
        'match_rate': 'Proportion matched (0-1)',
        'total_songs_on_page': '[ANNOTATE] Count all songs mentioned on page',
        'extraction_recall': '[CALCULATED] n_extracted / total_songs_on_page',
        'false_positives': '[ANNOTATE] Count extracted items that are NOT songs',
        'extraction_precision': '[CALCULATED] (n_extracted - false_positives) / n_extracted',
        'title_errors': '[ANNOTATE] Count songs where title field is wrong/incomplete',
        'artist_errors': '[ANNOTATE] Count songs where artist field is wrong/incomplete',
        'label_errors': '[ANNOTATE] Count songs where label field is wrong/incomplete',
        'notes': '[ANNOTATE] Any observations, edge cases, or issues',
    }

    # Save with descriptions as header comments
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        # Write column guide as comments
        f.write("# Extraction Quality Annotation Template\n")
        f.write("# Instructions: Open the page at 'page_path' and fill in the [ANNOTATE] columns\n")
        f.write("# The [CALCULATED] columns will be auto-computed during metric calculation\n")
        f.write("#\n")
        for col, desc in descriptions.items():
            f.write(f"# {col}: {desc}\n")
        f.write("#\n\n")

    # Append CSV data
    df_annotation.to_csv(output_path, mode='a', index=False)

    print(f"Created annotation template: {output_path}")
    print(f"  Total pages: {len(df_annotation)}")
    print(f"\nDistribution:")
    print(f"  By doc_type:\n{df_annotation['doc_type'].value_counts()}")
    print(f"\n  By year:\n{df_annotation['year'].value_counts().sort_index()}")
    print(f"\n  By extraction count:")
    print(df_annotation['n_extracted'].describe())


def main():
    parser = argparse.ArgumentParser(
        description="Sample pages for extraction quality evaluation"
    )
    parser.add_argument(
        '--enriched',
        type=Path,
        default=Path('assets/extraction/music_references_enriched.jsonl'),
        help='Path to enriched music references JSONL'
    )
    parser.add_argument(
        '--output-folders',
        type=Path,
        default=Path('output_folders'),
        help='Path to output_folders directory'
    )
    parser.add_argument(
        '--output',
        type=Path,
        default=Path('evaluation/extraction_sample.csv'),
        help='Output CSV path'
    )
    parser.add_argument(
        '--n',
        type=int,
        default=150,
        help='Total number of pages to sample'
    )
    parser.add_argument(
        '--seed',
        type=int,
        default=42,
        help='Random seed for reproducibility'
    )
    args = parser.parse_args()

    print("Loading music references...")
    df_refs = load_music_references(args.enriched)
    print(f"  Loaded {len(df_refs):,} music references from {df_refs['source_file'].nunique():,} pages")

    print("\nBuilding page metadata...")
    # Get unique pages from source_file column
    unique_pages = df_refs['source_file'].unique()
    page_metadata = []

    for page_name in unique_pages:
        # Try to find the actual file path
        # Search in output_folders by year
        found = False
        for year_dir in args.output_folders.glob('*'):
            if year_dir.is_dir():
                for month_dir in year_dir.glob('*'):
                    if month_dir.is_dir():
                        page_path = month_dir / page_name
                        if page_path.exists():
                            metadata = get_page_metadata(page_path, df_refs)
                            if metadata:
                                page_metadata.append(metadata)
                            found = True
                            break
                if found:
                    break

        if not found:
            # Still create metadata even if file not found (for sampling purposes)
            metadata = get_page_metadata(Path(page_name), df_refs)
            if metadata:
                metadata['page_path'] = f"NOT_FOUND: {page_name}"
                page_metadata.append(metadata)

    df_pages = pd.DataFrame(page_metadata)
    print(f"  Found metadata for {len(df_pages):,} pages")

    print(f"\nStratified sampling {args.n} pages...")
    df_sample = stratified_sample(df_pages, n_total=args.n, seed=args.seed)

    print("\nCreating annotation template...")
    create_annotation_template(df_sample, args.output)

    print("\n✓ Done! Next steps:")
    print(f"  1. Open {args.output} in your spreadsheet editor")
    print(f"  2. For each page, open the markdown file and fill in annotation columns")
    print(f"  3. Run: python evaluation/calculate_metrics.py --task extraction --input {args.output.parent / (args.output.stem + '_annotated.csv')}")


if __name__ == '__main__':
    main()

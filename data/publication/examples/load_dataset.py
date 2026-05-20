#!/usr/bin/env python3
"""
Example: Loading RNW Enriched Corpus in Python

This script demonstrates how to load and explore the RNW datasets
using pandas, with examples of common operations.
"""

import pandas as pd
import json
from pathlib import Path

# File paths (adjust to your location)
PAGES_FILE = "rnw_pages_enriched_v1.0.0.parquet"
MUSIC_FILE = "rnw_music_references_v1.0.0.parquet"

def load_pages(filepath: str, columns: list = None) -> pd.DataFrame:
    """
    Load page corpus.

    Args:
        filepath: Path to parquet file
        columns: Optional list of columns to load (saves memory)

    Returns:
        DataFrame with page data
    """
    return pd.read_parquet(filepath, columns=columns)


def load_music(filepath: str) -> pd.DataFrame:
    """Load music references."""
    df = pd.read_parquet(filepath)

    # Parse JSON fields
    if 'discogs_genres' in df.columns:
        df['discogs_genres'] = df['discogs_genres'].apply(
            lambda x: json.loads(x) if pd.notna(x) else []
        )
    if 'discogs_styles' in df.columns:
        df['discogs_styles'] = df['discogs_styles'].apply(
            lambda x: json.loads(x) if pd.notna(x) else []
        )

    return df


def example_basic_stats(df_pages: pd.DataFrame):
    """Example 1: Basic corpus statistics."""
    print("=" * 60)
    print("EXAMPLE 1: Basic Statistics")
    print("=" * 60)

    print(f"\nTotal pages: {len(df_pages):,}")
    print(f"Date range: {df_pages['year'].min()}–{df_pages['year'].max()}")
    print(f"\nPages by category:")
    print(df_pages['category'].value_counts())
    print(f"\nPages by primary language:")
    print(df_pages['language_primary'].value_counts())
    print(f"\nAverage text length: {df_pages['text_length'].mean():.0f} characters")


def example_temporal_analysis(df_pages: pd.DataFrame):
    """Example 2: Temporal analysis."""
    print("\n" + "=" * 60)
    print("EXAMPLE 2: Temporal Analysis")
    print("=" * 60)

    # Pages per year
    pages_by_year = df_pages.groupby('year').size()
    print("\nPages per year:")
    print(pages_by_year)

    # Music programs over time
    music_programs = df_pages[df_pages['category'] == 'muziekprogramma']
    music_by_year = music_programs.groupby('year').size()
    print("\nMusic programs per year:")
    print(music_by_year)


def example_text_analysis(df_pages: pd.DataFrame):
    """Example 3: Text analysis."""
    print("\n" + "=" * 60)
    print("EXAMPLE 3: Text Analysis")
    print("=" * 60)

    # Find pages mentioning specific keywords
    keyword = "jazz"
    matches = df_pages[df_pages['text'].str.contains(keyword, case=False, na=False)]
    print(f"\nPages mentioning '{keyword}': {len(matches):,}")

    # Show first match
    if len(matches) > 0:
        first_match = matches.iloc[0]
        print(f"\nExample page: {first_match['filename']}")
        print(f"Category: {first_match['category']}")
        print(f"Year: {first_match['year']}")
        print(f"Text preview: {first_match['text'][:200]}...")


def example_music_analysis(df_music: pd.DataFrame):
    """Example 4: Music analysis."""
    print("\n" + "=" * 60)
    print("EXAMPLE 4: Music Analysis")
    print("=" * 60)

    # Total tracks
    print(f"\nTotal music references: {len(df_music):,}")

    # Discogs match rate
    matched = df_music['discogs_release_id'].notna().sum()
    print(f"Matched to Discogs: {matched:,} ({matched/len(df_music)*100:.1f}%)")

    # Top genres
    genres = df_music['discogs_genres'].explode()
    print(f"\nTop 10 genres:")
    print(genres.value_counts().head(10))

    # Top artists
    print(f"\nTop 10 artists:")
    print(df_music['artists'].value_counts().head(10))


def example_join_datasets(df_pages: pd.DataFrame, df_music: pd.DataFrame):
    """Example 5: Join page and music data."""
    print("\n" + "=" * 60)
    print("EXAMPLE 5: Join Datasets")
    print("=" * 60)

    # Join music references with page metadata
    merged = df_music.merge(
        df_pages[['filename', 'year', 'category', 'language_primary']],
        left_on='source_file',
        right_on='filename',
        how='left'
    )

    print(f"\nMerged records: {len(merged):,}")

    # Analyze by language service
    print(f"\nMusic references by language:")
    print(merged['language_primary'].value_counts())

    # Genre distribution by service
    print(f"\nGenre diversity by language:")
    for lang in merged['language_primary'].dropna().unique()[:3]:
        lang_data = merged[merged['language_primary'] == lang]
        genres = lang_data['discogs_genres'].explode()
        n_unique = genres.nunique()
        print(f"  {lang}: {n_unique} unique genres")


def example_save_subset(df_pages: pd.DataFrame):
    """Example 6: Save filtered subset."""
    print("\n" + "=" * 60)
    print("EXAMPLE 6: Save Filtered Subset")
    print("=" * 60)

    # Filter to 1960s music programs in English
    subset = df_pages[
        (df_pages['year'] >= 1960) &
        (df_pages['year'] <= 1966) &
        (df_pages['category'] == 'muziekprogramma') &
        (df_pages['language_primary'] == 'en')
    ]

    print(f"\nFiltered to {len(subset):,} pages")
    print(f"Saving to: music_programs_1960s_english.csv")

    # Save as CSV
    subset.to_csv('music_programs_1960s_english.csv', index=False)
    print("✓ Saved!")


def main():
    """Run all examples."""
    print("🚀 RNW Corpus Loading Examples")
    print("=" * 60)

    # Check if files exist
    if not Path(PAGES_FILE).exists():
        print(f"❌ Error: {PAGES_FILE} not found")
        print("Please download the dataset first or adjust the file path.")
        return

    # Load data (only load columns we need to save memory)
    print(f"\n📖 Loading page corpus...")
    df_pages = load_pages(PAGES_FILE, columns=[
        'filename', 'year', 'month', 'category',
        'language_primary', 'text', 'text_length'
    ])
    print(f"✓ Loaded {len(df_pages):,} pages")

    # Load music if available
    df_music = None
    if Path(MUSIC_FILE).exists():
        print(f"\n📖 Loading music references...")
        df_music = load_music(MUSIC_FILE)
        print(f"✓ Loaded {len(df_music):,} tracks")

    # Run examples
    example_basic_stats(df_pages)
    example_temporal_analysis(df_pages)
    example_text_analysis(df_pages)

    if df_music is not None:
        example_music_analysis(df_music)
        example_join_datasets(df_pages, df_music)

    example_save_subset(df_pages)

    print("\n" + "=" * 60)
    print("✅ All examples completed!")
    print("=" * 60)


if __name__ == '__main__':
    main()

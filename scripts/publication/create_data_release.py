#!/usr/bin/env python3
"""
Create data release package for RNW enriched corpus.

Consolidates 226K markdown files with enrichment metadata into
structured formats (Parquet, CSV) for data publication.

Usage:
    python scripts/publication/create_data_release.py [--sample N]

Options:
    --sample N    Create sample dataset with N pages (for testing)
    --no-parquet  Skip Parquet generation
    --no-csv      Skip CSV generation
"""

import argparse
import json
import os
import re
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any

import pandas as pd
import numpy as np
from tqdm.auto import tqdm
from multiprocessing import Pool, cpu_count

# Configuration
OUTPUT_DIR = Path("data/publication")
MARKDOWN_DIR = Path("output_folders")
METADATA_CSV = Path("rnw_pages_csv.csv")
MUSIC_JSONL = Path("/home/melvin/projects/INF-MLLM/Infinity-Parser/assets/extraction/music_references_enriched.jsonl")

# Version info
VERSION = "1.0.0"
RELEASE_DATE = datetime.now().strftime("%Y-%m-%d")


def read_markdown_file(filepath: Path) -> Optional[str]:
    """Read markdown file with error handling."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return None
    except UnicodeDecodeError:
        # Try latin-1 as fallback
        try:
            with open(filepath, 'r', encoding='latin-1') as f:
                return f.read()
        except Exception:
            return None
    except Exception:
        return None


def extract_page_info(filename: str) -> Dict[str, Any]:
    """Extract structured info from filename (e.g., '1955-02page_781.md')."""
    # Pattern: YYYY-MMpage_NNN.md
    match = re.match(r'(\d{4})-(\d{2})page_(\d+)\.md', filename)
    if match:
        year, month, page_num = match.groups()
        return {
            'year': int(year),
            'month': int(month),
            'page_number': int(page_num),
            'page_id': f"{year}-{month}-page_{page_num}"
        }
    # Fallback: try to extract year at least
    match = re.match(r'(\d{4})', filename)
    if match:
        return {
            'year': int(match.group(1)),
            'month': None,
            'page_number': None,
            'page_id': filename.replace('.md', '')
        }
    return {
        'year': None,
        'month': None,
        'page_number': None,
        'page_id': filename.replace('.md', '')
    }


def process_row(args):
    """Process a single row (for parallel processing)."""
    idx, row, markdown_dir = args
    filename = row['filename']

    # Extract year/month from filename to find correct subdirectory
    # Format: YYYY-MMpage_N.md -> output_folders/YYYY/MM/YYYY-MMpage_N.md
    match = re.match(r'(\d{4})-(\d{2})page_', filename)
    if match:
        year, month = match.groups()
        md_path = markdown_dir / year / month / filename
    else:
        # Fallback to flat structure
        md_path = markdown_dir / filename

    # Read markdown content
    text = read_markdown_file(md_path)

    # Extract page info
    page_info = extract_page_info(filename)

    # Build record
    record = {
        'page_id': page_info['page_id'],
        'filename': filename,
        'year': page_info['year'],
        'month': page_info['month'],
        'page_number': page_info['page_number'],
        'broadcast_date': row.get('date'),
        'category': row.get('category'),
        'language_primary': row.get('language (subset)'),
        'language_all': row.get('language (all)'),
        'language_dist_weighted': row.get('language distribution (weighted line-level)'),
        'language_dist_fraction': row.get('language distribution (weighted line-level / fraction)'),
        'service': None,  # Can be derived from language if needed
        'text': text,
        'text_length': len(text) if text else 0,
        'text_missing': text is None,
    }

    return record


def load_and_merge_data(metadata_path: Path, markdown_dir: Path, sample_size: Optional[int] = None) -> pd.DataFrame:
    """Load metadata and merge with markdown content."""
    print(f"📖 Loading metadata from {metadata_path}")
    df_meta = pd.read_csv(metadata_path)

    if sample_size:
        print(f"📊 Sampling {sample_size} pages")
        df_meta = df_meta.sample(n=min(sample_size, len(df_meta)), random_state=42)

    print(f"📄 Processing {len(df_meta):,} pages")

    # Prepare arguments for parallel processing
    args_list = [(idx, row, markdown_dir) for idx, row in df_meta.iterrows()]

    # Process in parallel
    n_workers = min(cpu_count(), 8)  # Cap at 8 to avoid memory issues
    print(f"⚙️  Using {n_workers} workers")

    records = []
    with Pool(n_workers) as pool:
        for record in tqdm(
            pool.imap(process_row, args_list),
            total=len(args_list),
            desc="Processing pages"
        ):
            records.append(record)

    # Convert to DataFrame
    df = pd.DataFrame(records)

    # Quality report
    missing_text = df['text_missing'].sum()
    print(f"\n📊 Quality Report:")
    print(f"   Total pages: {len(df):,}")
    print(f"   Missing text: {missing_text:,} ({missing_text/len(df)*100:.1f}%)")
    print(f"   Average text length: {df['text_length'].mean():.0f} chars")
    print(f"   Total text size: {df['text_length'].sum() / 1e6:.1f} MB")

    return df


def optimize_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """Optimize DataFrame data types for smaller file size."""
    # Convert year to nullable int
    if 'year' in df.columns:
        df['year'] = df['year'].astype('Int16')
    if 'month' in df.columns:
        df['month'] = df['month'].astype('Int8')
    if 'page_number' in df.columns:
        df['page_number'] = df['page_number'].astype('Int32')
    if 'text_length' in df.columns:
        df['text_length'] = df['text_length'].astype('Int32')

    # Convert boolean
    if 'text_missing' in df.columns:
        df['text_missing'] = df['text_missing'].astype('boolean')

    # Convert categories to categorical
    for col in ['category', 'language_primary', 'language_all', 'service']:
        if col in df.columns and df[col].dtype == 'object':
            df[col] = df[col].astype('category')

    return df


def export_datasets(df: pd.DataFrame, output_dir: Path, version: str,
                   generate_parquet: bool = True, generate_csv: bool = True):
    """Export to multiple formats."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Optimize dtypes
    print("\n🔧 Optimizing data types")
    df = optimize_dtypes(df)

    # Drop internal columns
    df_export = df.drop(columns=['text_missing'], errors='ignore')

    # Export Parquet
    if generate_parquet:
        parquet_path = output_dir / f"rnw_pages_enriched_v{version}.parquet"
        print(f"\n💾 Exporting Parquet: {parquet_path}")
        df_export.to_parquet(
            parquet_path,
            engine='pyarrow',
            compression='snappy',
            index=False
        )
        size_mb = parquet_path.stat().st_size / 1e6
        print(f"   ✅ Saved: {size_mb:.1f} MB")

    # Export CSV (gzipped)
    if generate_csv:
        csv_path = output_dir / f"rnw_pages_enriched_v{version}.csv.gz"
        print(f"\n💾 Exporting CSV (gzipped): {csv_path}")
        df_export.to_csv(
            csv_path,
            index=False,
            compression='gzip'
        )
        size_mb = csv_path.stat().st_size / 1e6
        print(f"   ✅ Saved: {size_mb:.1f} MB")

    # Export sample (100 pages, uncompressed CSV for quick preview)
    sample_path = output_dir / f"rnw_pages_sample_100_v{version}.csv"
    print(f"\n💾 Exporting sample: {sample_path}")
    df_sample = df_export.sample(n=min(100, len(df_export)), random_state=42)
    df_sample.to_csv(sample_path, index=False)
    print(f"   ✅ Saved: {len(df_sample)} pages")


def generate_metadata(output_dir: Path, df: pd.DataFrame, version: str):
    """Generate dataset metadata JSON."""
    metadata = {
        "version": version,
        "release_date": RELEASE_DATE,
        "title": "Radio Nederland Wereldomroep Enriched Corpus (1950-1966)",
        "description": "OCR-extracted text and metadata from RNW archival documents",
        "n_pages": len(df),
        "temporal_coverage": {
            "start_year": int(df['year'].min()) if df['year'].notna().any() else None,
            "end_year": int(df['year'].max()) if df['year'].notna().any() else None,
        },
        "categories": df['category'].value_counts().to_dict(),
        "languages": df['language_primary'].value_counts().to_dict(),
        "total_text_chars": int(df['text_length'].sum()),
        "avg_text_length": float(df['text_length'].mean()),
        "missing_text_count": int(df[df['text'].isna()].shape[0]),
        "schema": {
            "page_id": "Unique page identifier",
            "filename": "Original markdown filename",
            "year": "Year (1950-1966)",
            "month": "Month (1-12)",
            "page_number": "Page number within PDF",
            "broadcast_date": "Extracted broadcast date (YYYY-MM-DD)",
            "category": "Document type classification",
            "language_primary": "Primary detected language",
            "language_all": "All detected languages",
            "language_dist_weighted": "Weighted language distribution",
            "language_dist_fraction": "Fractional language distribution",
            "service": "Broadcast service",
            "text": "Full OCR-extracted text",
            "text_length": "Text length in characters"
        }
    }

    metadata_path = output_dir / f"metadata_v{version}.json"
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2, default=str)

    print(f"\n📋 Metadata saved: {metadata_path}")
    return metadata


def process_music_references(music_jsonl: Path, output_dir: Path, version: str,
                            generate_parquet: bool = True, generate_csv: bool = True):
    """Process music references JSONL and export to structured formats."""
    if not music_jsonl.exists():
        print(f"\n⚠️  Music references file not found: {music_jsonl}")
        print("   Skipping music dataset generation")
        return None

    print(f"\n📖 Loading music references from {music_jsonl}")

    # Read JSONL
    records = []
    with open(music_jsonl, 'r', encoding='utf-8') as f:
        for line in tqdm(f, desc="Reading JSONL"):
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    df = pd.DataFrame(records)
    print(f"✓ Loaded {len(df):,} music references")

    # Convert JSON arrays to strings for Parquet compatibility (must be done first!)
    # Check all columns for lists and convert them
    def convert_to_json(x):
        if x is None or (isinstance(x, float) and pd.isna(x)):
            return None
        elif isinstance(x, list):
            return json.dumps(x)
        else:
            return x

    for col in df.columns:
        if df[col].dtype == 'object':
            # Check if any value is a list
            has_list = df[col].apply(lambda x: isinstance(x, list)).any()
            if has_list:
                df[col] = df[col].apply(convert_to_json)

    # Optimize dtypes
    if 'discogs_release_id' in df.columns:
        df['discogs_release_id'] = df['discogs_release_id'].astype('Int64')
    if 'discogs_master_id' in df.columns:
        df['discogs_master_id'] = df['discogs_master_id'].astype('Int64')
    if 'discogs_year' in df.columns:
        df['discogs_year'] = df['discogs_year'].astype('Int16')
    if 'match_score' in df.columns:
        df['match_score'] = df['match_score'].astype('float32')

    # Convert categories (only after converting lists to strings!)
    for col in ['match_method', 'discogs_country']:
        if col in df.columns and df[col].dtype == 'object':
            df[col] = df[col].astype('category')

    # Export Parquet
    if generate_parquet:
        parquet_path = output_dir / f"rnw_music_references_v{version}.parquet"
        print(f"\n💾 Exporting music Parquet: {parquet_path}")
        df.to_parquet(
            parquet_path,
            engine='pyarrow',
            compression='snappy',
            index=False
        )
        size_mb = parquet_path.stat().st_size / 1e6
        print(f"   ✅ Saved: {size_mb:.1f} MB")

    # Export CSV (gzipped)
    if generate_csv:
        csv_path = output_dir / f"rnw_music_references_v{version}.csv.gz"
        print(f"\n💾 Exporting music CSV (gzipped): {csv_path}")
        df.to_csv(
            csv_path,
            index=False,
            compression='gzip'
        )
        size_mb = csv_path.stat().st_size / 1e6
        print(f"   ✅ Saved: {size_mb:.1f} MB")

    # Quality report
    matched = df['discogs_release_id'].notna().sum()
    print(f"\n📊 Music Quality Report:")
    print(f"   Total references: {len(df):,}")
    print(f"   Discogs matches: {matched:,} ({matched/len(df)*100:.1f}%)")

    if 'match_method' in df.columns:
        print(f"   Match methods:")
        for method, count in df['match_method'].value_counts().items():
            print(f"      {method}: {count:,}")

    return df


def main():
    parser = argparse.ArgumentParser(description="Create RNW data release")
    parser.add_argument('--sample', type=int, help='Create sample dataset with N pages')
    parser.add_argument('--no-parquet', action='store_true', help='Skip Parquet generation')
    parser.add_argument('--no-csv', action='store_true', help='Skip CSV generation')
    parser.add_argument('--output-dir', type=Path, default=OUTPUT_DIR, help='Output directory')
    parser.add_argument('--markdown-dir', type=Path, default=MARKDOWN_DIR, help='Markdown directory')
    parser.add_argument('--metadata', type=Path, default=METADATA_CSV, help='Metadata CSV path')

    args = parser.parse_args()

    # Validate inputs
    if not args.metadata.exists():
        print(f"❌ Error: Metadata file not found: {args.metadata}")
        return 1

    if not args.markdown_dir.exists():
        print(f"❌ Error: Markdown directory not found: {args.markdown_dir}")
        return 1

    print("=" * 60)
    print("🚀 RNW Data Release Generator")
    print("=" * 60)
    print(f"Version: {VERSION}")
    print(f"Release date: {RELEASE_DATE}")
    print(f"Output directory: {args.output_dir}")
    if args.sample:
        print(f"Sample size: {args.sample} pages")
    print("=" * 60)

    # Load and merge data
    df = load_and_merge_data(
        metadata_path=args.metadata,
        markdown_dir=args.markdown_dir,
        sample_size=args.sample
    )

    # Export datasets
    export_datasets(
        df=df,
        output_dir=args.output_dir,
        version=VERSION,
        generate_parquet=not args.no_parquet,
        generate_csv=not args.no_csv
    )

    # Generate metadata
    metadata = generate_metadata(args.output_dir, df, VERSION)

    # Process music references
    df_music = process_music_references(
        music_jsonl=MUSIC_JSONL,
        output_dir=args.output_dir,
        version=VERSION,
        generate_parquet=not args.no_parquet,
        generate_csv=not args.no_csv
    )

    print("\n" + "=" * 60)
    print("✅ Data release created successfully!")
    print("=" * 60)
    print(f"\n📦 Generated files:")
    print(f"   - Page corpus: {len(df):,} records")
    if df_music is not None:
        print(f"   - Music references: {len(df_music):,} records")
    print(f"\nNext steps:")
    print(f"1. Review files in: {args.output_dir}")
    print(f"2. Test loading with example scripts:")
    print(f"   cd {args.output_dir}/examples")
    print(f"   python load_dataset.py")
    print(f"3. Review documentation (README, CODEBOOK)")
    print(f"4. Upload to Zenodo")

    return 0


if __name__ == '__main__':
    exit(main())

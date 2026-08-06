#!/usr/bin/env python3
"""
Revise the RNW data release from v1.0.0 to v1.1.0.

Responds to peer-review feedback on ambiguous blank cells. The revision:

  1. Removes three columns that are (near-)entirely empty and carry no usable
     signal, so no column is present without meaning:
        - pages:  `service`       (100% empty)
        - music:  `arrangers`     (populated for 1 of 72,212 rows)
        - music:  `track_number`  (populated for 3 of 72,212 rows)
  2. Keeps every remaining blank as a TRUE NULL (empty CSV field / Parquet null)
     rather than inserting sentinel strings, so numeric columns stay numeric and
     `.isna()` / `IS NULL` keep working. The *reason* each field can be blank is
     documented per-field in CODEBOOK.md using a controlled missingness
     vocabulary (Not applicable / Not recorded / No match / Not available).

The typed v1.0.0 Parquet files are the source of truth here (they preserve
dtypes); we drop columns and re-export. Row content is otherwise unchanged.

Usage:
    python scripts/publication/revise_release_v1_1_0.py
"""

import json
from pathlib import Path

import pandas as pd

OUTPUT_DIR = Path("data/publication")
OLD = "1.0.0"
NEW = "1.1.0"
RELEASE_DATE = "2026-08-06"

PAGES_DROP = ["service"]
MUSIC_DROP = ["arrangers", "track_number"]


def revise_pages():
    src = OUTPUT_DIR / f"rnw_pages_enriched_v{OLD}.parquet"
    df = pd.read_parquet(src)
    before = list(df.columns)
    df = df.drop(columns=[c for c in PAGES_DROP if c in df.columns])
    # `category`/`language_*` were categorical incl. the now-unused levels; keep as-is.
    print(f"pages: {len(df):,} rows | dropped {PAGES_DROP} | "
          f"{len(before)} -> {len(df.columns)} cols")

    df.to_parquet(OUTPUT_DIR / f"rnw_pages_enriched_v{NEW}.parquet",
                  engine="pyarrow", compression="snappy", index=False)
    # utf-8-sig = UTF-8 with a BOM, so Excel (esp. on macOS) detects UTF-8
    # instead of Mac Roman and does not garble accented characters. pandas/R/
    # DuckDB strip the BOM automatically on read.
    df.to_csv(OUTPUT_DIR / f"rnw_pages_enriched_v{NEW}.csv.gz",
              index=False, compression="gzip", encoding="utf-8-sig")

    # Regenerate the 100-row preview from the previous sample so the same rows
    # are shown, minus the dropped column.
    sample_src = OUTPUT_DIR / f"rnw_pages_sample_100_v{OLD}.csv"
    if sample_src.exists():
        s = pd.read_csv(sample_src)
        s = s.drop(columns=[c for c in PAGES_DROP if c in s.columns])
        s.to_csv(OUTPUT_DIR / f"rnw_pages_sample_100_v{NEW}.csv",
                 index=False, encoding="utf-8-sig")
        print(f"pages sample: {len(s)} rows re-exported")
    return df


def revise_music():
    src = OUTPUT_DIR / f"rnw_music_references_v{OLD}.parquet"
    df = pd.read_parquet(src)
    before = list(df.columns)
    df = df.drop(columns=[c for c in MUSIC_DROP if c in df.columns])
    print(f"music: {len(df):,} rows | dropped {MUSIC_DROP} | "
          f"{len(before)} -> {len(df.columns)} cols")

    df.to_parquet(OUTPUT_DIR / f"rnw_music_references_v{NEW}.parquet",
                  engine="pyarrow", compression="snappy", index=False)
    df.to_csv(OUTPUT_DIR / f"rnw_music_references_v{NEW}.csv.gz",
              index=False, compression="gzip", encoding="utf-8-sig")
    return df


def write_metadata(pages: pd.DataFrame):
    meta = {
        "version": NEW,
        "release_date": RELEASE_DATE,
        "title": "Radio Nederland Wereldomroep Enriched Corpus (1950-1966)",
        "description": "OCR-extracted text and metadata from RNW archival documents",
        "n_pages": int(len(pages)),
        "temporal_coverage": {
            "start_year": int(pages["year"].min()),
            "end_year": int(pages["year"].max()),
        },
        "categories": {k: int(v) for k, v in
                       pages["category"].value_counts().items()},
        "languages": {k: int(v) for k, v in
                      pages["language_primary"].value_counts().items()},
        "total_text_chars": int(pages["text_length"].sum()),
        "avg_text_length": float(pages["text_length"].mean()),
        "missing_text_count": int(pages["text"].isna().sum()),
        "missing_data_policy": (
            "Blank cells are true NULLs (empty CSV field / Parquet null). "
            "The reason a value is missing is documented per field in CODEBOOK.md "
            "using a controlled vocabulary: Not applicable, Not recorded, No match, "
            "Not available. Where a missing state is analytically meaningful it is "
            "encoded with an explicit token instead of a blank "
            "(match_method='none', match_score=0.0)."
        ),
        "schema": {
            "page_id": "Unique page identifier",
            "filename": "Original markdown filename",
            "year": "Year (1950-1969)",
            "month": "Month (1-12)",
            "page_number": "Page number within PDF",
            "broadcast_date": "Extracted broadcast date (YYYY-MM-DD)",
            "category": "Document type classification",
            "language_primary": "Primary detected language",
            "language_all": "All detected languages",
            "language_dist_weighted": "Weighted line-level language distribution (JSON)",
            "language_dist_fraction": "Fractional line-level language distribution (JSON)",
            "text": "Full OCR-extracted text",
            "text_length": "Text length in characters",
        },
    }
    path = OUTPUT_DIR / f"metadata_v{NEW}.json"
    with open(path, "w") as f:
        json.dump(meta, f, indent=2)
    print(f"metadata: {path}")


def main():
    pages = revise_pages()
    revise_music()
    write_metadata(pages)
    print("Done.")


if __name__ == "__main__":
    main()

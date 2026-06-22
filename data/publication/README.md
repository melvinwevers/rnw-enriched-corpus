# Radio Nederland Wereldomroep Enriched Corpus (1950–1969)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.20798118.svg)](https://doi.org/10.5281/zenodo.20798118)
[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/)

## Overview

This dataset contains **226,360 pages** from Radio Nederland Wereldomroep (RNW) archival broadcast documents primarily spanning 1950–1966, with additional material from November 1969 (3,002 pages). It is enriched with OCR-extracted text, document classifications, broadcast dates, language metadata, and **72,212 music references** with Discogs enrichment.

**Radio Nederland Wereldomroep** was the Dutch international broadcasting service during the Cold War, transmitting in multiple languages to audiences worldwide. This corpus provides unique insights into:
- Cold War cultural diplomacy
- International radio broadcasting practices
- Multilingual media production (Dutch, English, Indonesian, Spanish)
- Music programming and cultural exchange

## Dataset Contents

### 1. Page-Level Corpus (`rnw_pages_enriched`)
- **Format:** Parquet (primary), CSV.gz (fallback)
- **Size:** ~400-600 MB compressed
- **Records:** 226,360 pages
- **Fields:**
  - `page_id`: Unique identifier
  - `filename`: Original markdown filename
  - `year`, `month`: Temporal metadata (1950–1969)
  - `broadcast_date`: Extracted broadcast date
  - `category`: Document type (8 categories)
  - `language_primary`: Primary language (nl/en/id/es)
  - `language_dist_*`: Detailed language distributions
  - `text`: Full OCR-extracted text content
  - `text_length`: Character count

### 2. Music References (`rnw_music_references`)
- **Format:** Parquet (primary), JSONL (original)
- **Size:** ~48 MB
- **Records:** 72,212 music tracks
- **Fields:**
  - `title`, `composers`, `artists`: Music metadata
  - `label`, `catalog_number`: Label information
  - `broadcast_time`, `date`: Broadcast context
  - `source_file`: Link to page corpus
  - `discogs_*`: Discogs enrichment (genres, styles, country, year)
  - `match_method`, `match_score`: Matching metadata

## Quick Start

### Python (pandas)
```python
import pandas as pd

# Load page corpus
df_pages = pd.read_parquet('rnw_pages_enriched_v1.0.0.parquet')

# Load music references
df_music = pd.read_parquet('rnw_music_references_v1.0.0.parquet')

# Example: Find all pages from 1955
pages_1955 = df_pages[df_pages['year'] == 1955]

# Example: Most common genres
genre_counts = df_music['discogs_genres'].explode().value_counts()
```

### R (arrow/dplyr)
```r
library(arrow)
library(dplyr)

# Load page corpus
df_pages <- read_parquet('rnw_pages_enriched_v1.0.0.parquet')

# Load music references
df_music <- read_parquet('rnw_music_references_v1.0.0.parquet')

# Example: Pages by category
df_pages %>% count(category, sort = TRUE)
```

### DuckDB (SQL)
```sql
-- Load and query without loading full dataset into memory
SELECT category, COUNT(*) as n_pages
FROM read_parquet('rnw_pages_enriched_v1.0.0.parquet')
GROUP BY category
ORDER BY n_pages DESC;

-- Music by year
SELECT discogs_year, COUNT(*) as n_tracks
FROM read_parquet('rnw_music_references_v1.0.0.parquet')
WHERE discogs_year IS NOT NULL
GROUP BY discogs_year
ORDER BY discogs_year;
```

## Dataset Statistics

| Metric | Value |
|--------|-------|
| Total pages | 226,360 |
| Temporal coverage | 1950–1966 (+ November 1969) |
| Languages | Dutch, English, Indonesian, Spanish |
| Music references | 72,212 tracks |
| Discogs matches | ~35,000 (estimated) |
| Document types | 8 categories |
| Total text | ~450 million characters |

## Document Types

1. **draaiboek** — Broadcast scripts
2. **muziekprogramma** — Music programs
3. **nieuwsberichten** — News bulletins
4. **persberichten** — Press releases
5. **programma-overzicht** — Program schedules
6. **transcripties** — Transcriptions
7. **correspondentie** — Correspondence
8. **undefined** — Unclassified documents

## Data Quality

### OCR Quality
- **Average CER (Character Error Rate):** ~8% (estimated)
- **Temporal variation:** Higher quality for later years (1960s)
- **Language variation:** Dutch/English generally higher quality than Indonesian/Spanish

### Music Matching
- **Match methods:** Catalog number, artist-title fuzzy matching
- **Match confidence:** Scores from 0.0–1.0 (higher = better)
- **Coverage:** ~50% of music references matched to Discogs

## Use Cases

### Research Applications
- **Media history:** Cold War broadcasting strategies
- **Cultural diplomacy:** Dutch international cultural policy
- **Music circulation:** International music distribution patterns
- **Computational linguistics:** Multilingual document analysis
- **Digital humanities:** Large-scale archival corpus analysis

### Example Research Questions
1. How did music programming evolve across different language services?
2. What genres were promoted to different global audiences?
3. How did broadcast content reflect geopolitical tensions?
4. What was the linguistic composition of multilingual services?

## Citation

If you use this dataset, please cite:

```bibtex
@dataset{rnw_corpus_2026,
  title = {Radio Nederland Wereldomroep Enriched Corpus (1950–1966)},
  author = {Wevers, Melvin and Simons, Annabel and Datema, Jelmer and Smits, Thomas},
  year = {2026},
  publisher = {Zenodo},
  version = {1.0.0},
  doi = {10.5281/zenodo.20798118},
  url = {https://doi.org/10.5281/zenodo.20798118}
}
```

## Methodology

### OCR Pipeline
- **Model:** Infinity-Parser-7B (Qwen2.5-VL)
- **Resolution:** 200 DPI
- **Format:** PDF → Markdown
- **Evaluation:** See `evaluation/ocr/` for quality metrics

### Document Classification
- **Method:** Rule-based with fuzzy regex (1 Levenshtein edit)
- **Categories:** 8 document types
- **Accuracy:** ~85% (estimated from manual review)

### Language Detection
- **Tool:** py3langid
- **Granularity:** Page-level and line-level weighted distributions
- **Languages:** Dutch (nl), English (en), Indonesian (id), Spanish (es)

### Music Extraction
- **Method:** LLM-based structured extraction
- **Fields:** Title, artists, composers, label, catalog number
- **Coverage:** All MUZIEKPROGRAMMA sections

### Discogs Enrichment
- **API:** Discogs database (v2)
- **Matching:** Catalog number (exact), artist-title (fuzzy)
- **Metadata:** Genres, styles, country, release year

## Known Limitations

1. **OCR errors:** ~8% character error rate, varies by document quality
2. **Missing dates:** ~30% of pages lack extracted broadcast dates
3. **Music matching:** ~50% coverage, varying confidence levels
4. **Document classification:** "undefined" category contains heterogeneous documents
5. **Language detection:** Some pages have mixed or ambiguous language

## License

This dataset is released under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

**Original materials:** KITLV Archives (Leiden University)
**OCR and enrichment:** Melvin Wevers, Annabel Simons, Jelmer Datema, Thomas Smits (University of Amsterdam)

## Related Resources

- **GitHub repository:** https://github.com/melvinwevers/rnw-enriched-corpus
- **Source archive:** KITLV RNW Collection
- **Analysis code:** See repository for Jupyter notebooks

## Version History

### v1.0.0 (2026-05-19)
- Initial release
- 226,360 pages with OCR text and enrichments
- 72,212 music references with Discogs metadata
- Temporal coverage extended to include November 1969 material

## Contact

For questions or issues with this dataset:
- **Email:** melvinwevers@gmail.com
- **GitHub Issues:** https://github.com/melvinwevers/rnw-enriched-corpus/issues

## Acknowledgments

- **KITLV Archives** for providing access to source materials
- **Discogs** for music metadata
- **Contributors:** Melvin Wevers, Annabel Simons, Jelmer Datema, Thomas Smits

---

**Last updated:** 2026-05-19
**Version:** 1.0.0

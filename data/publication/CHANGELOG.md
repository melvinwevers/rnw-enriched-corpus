# Changelog

All notable changes to the RNW Enriched Corpus dataset will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-05-19

### Added
- Initial release of RNW Enriched Corpus (1950-1966)
- 226,360 pages with OCR-extracted text from Radio Nederland Wereldomroep archives
- Document type classification (8 categories)
- Multilingual metadata (Dutch, English, Indonesian, Spanish)
- Broadcast date extraction
- Line-level weighted language distributions
- 72,093 music references with Discogs enrichment
- Parquet and CSV.gz formats for all datasets
- 100-page sample for quick preview
- Complete documentation (README, CODEBOOK)
- Example loading scripts (Python, R)
- MIT License

### Dataset Statistics
- Total pages: 226,360
- Temporal coverage: 1950-1966
- Total text: ~450 million characters
- Music references: 72,093 tracks
- Discogs matches: ~36,000 tracks (~50%)
- Languages: nl (Dutch), en (English), id (Indonesian), es (Spanish)

### Known Limitations
- OCR character error rate: ~8% average
- Missing broadcast dates: ~30% of pages
- Music Discogs matching: ~50% coverage
- "undefined" category contains heterogeneous documents

## Future Versions (Planned)

### [1.1.0] - Future
- Improved date extraction (reduce missing dates to <20%)
- Additional document classifications (reduce "undefined" category)
- MusicBrainz enrichment as supplement to Discogs
- Enhanced language detection for mixed-language documents
- OCR confidence scores per page

### [2.0.0] - Future
- Re-OCR with improved model (target CER <5%)
- Full paragraph/section structure annotation
- Named entity recognition (people, places, organizations)
- Topic modeling results
- Audio-visual alignment (if audio recordings become available)

---

**Note:** This changelog will be updated with each new release of the dataset.

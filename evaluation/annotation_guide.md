# Annotation Guide for Music Extraction Evaluation

This guide explains how to annotate samples for evaluating extraction and matching quality.

---

## Task 1: Extraction Quality Evaluation

**Goal**: Evaluate whether the LLM correctly extracted song references from OCR pages.

### Setup

1. Open `extraction_sample.csv` in your spreadsheet editor (Excel, Google Sheets, LibreOffice)
2. For each row, you'll need to:
   - Open the markdown file at `page_path`
   - Count the actual songs on the page
   - Compare with what was extracted
   - Fill in annotation columns

### How to Annotate

#### Step 1: Open the Page
Open the markdown file listed in `page_path`. You'll see OCR text from a broadcast log.

**Example page structure:**
```
MUZIEKPROGRAMMA

| 14.27 | VALSE INGENIA |
| | J.Elders |
| | Orkest olv. G.van Helvoirt |
| | E.O. 1403 |
```

#### Step 2: Count Total Songs
**Fill: `total_songs_on_page`**

Count ALL song/music references mentioned on the page, including:
- ✅ Individual songs in MUZIEKPROGRAMMA sections
- ✅ Songs in DAGRAPPORT schedule tables (with catalog numbers)
- ✅ Songs in "Muzikaal Intermezzo" or "Mana Suka" sections
- ✅ Background music (if catalog number is present)

**DO NOT count:**
- ❌ News bulletins
- ❌ Speech segments
- ❌ Station IDs / announcements
- ❌ Programme names (unless they refer to a specific recording)

**Edge cases:**
- If a song title is mentioned but it's just a programme name (e.g., "MUZIEKPROGRAMMA presents..."), don't count it
- If unsure, err on the side of inclusion (better to overcount than undercount)

#### Step 3: Check Extracted Records
Look up this page in `music_references_enriched.jsonl` to see what was extracted. The column `n_extracted` shows the count.

Compare the extracted records with what you see on the page.

#### Step 4: Count False Positives
**Fill: `false_positives`**

How many extracted items are **NOT** actually songs?

Examples of false positives:
- Programme names extracted as song titles
- Announcer names extracted as artists
- Section headers extracted as songs
- Duplicates (same song extracted twice)

If all extractions are correct, enter `0`.

#### Step 5: Count Field Errors
For each **correctly identified song** (true positives), check if the fields are accurate:

**Fill: `title_errors`**
- Count songs where the title field is wrong, incomplete, or missing
- Examples:
  - Title: "VALSE" instead of "VALSE INGENIA" → count as error
  - Title missing subtitle in parentheses → count as error
  - Title completely wrong → count as error

**Fill: `artist_errors`**
- Count songs where artist/performer is wrong or missing
- Examples:
  - Artist: "G.van Helvoirt" instead of "Orkest olv. G.van Helvoirt" → count as error
  - Artist missing → count as error
  - Wrong artist name → count as error

**Fill: `label_errors`**
- Count songs where label is wrong or missing
- Examples:
  - Label: "E.O" instead of "E.O." → **NOT** an error (minor normalization)
  - Label: "HMV" instead of "Decca" → **IS** an error
  - Label completely missing when it's on the page → count as error

**Be reasonable**: Don't count minor formatting differences (periods, spacing) as errors. Focus on substantive mistakes.

#### Step 6: Add Notes
**Fill: `notes`**

Record any observations:
- OCR quality issues (garbled text)
- Ambiguous cases
- Interesting patterns
- Edge cases for discussion

### Example Annotation

| page_name | n_extracted | total_songs_on_page | false_positives | title_errors | artist_errors | label_errors | notes |
|-----------|-------------|---------------------|-----------------|--------------|---------------|--------------|-------|
| 1950-01page_729.md | 15 | 18 | 2 | 3 | 5 | 1 | OCR poor, two programme names extracted as songs |

**Interpretation**:
- Ground truth: 18 songs on page
- System extracted: 15 items
- Of the 15 extracted: 2 were false positives (not songs) → 13 true positives
- Of the 13 true positives: 3 had title errors, 5 had artist errors, 1 had label error
- Recall: 13/18 = 72% (missed 5 songs)
- Precision: 13/15 = 87% (2 false positives)

---

## Task 2: Matching Quality Evaluation

**Goal**: Evaluate whether extracted songs were correctly matched to Discogs releases.

### Setup

1. Open `matching_sample.csv` in your spreadsheet editor
2. For each matched record, verify the Discogs URL
3. For unmatched records, attempt manual search

### How to Annotate

#### For MATCHED Records (match_method ≠ 'none')

**Step 1: Click the Discogs URL**
Open `discogs_url` in your browser to see the release page.

**Step 2: Verify the Match**
Compare the Discogs release with the extracted data:
- Does the title match? (allow for minor differences like "THE" prefix)
- Does the artist match?
- Does the label match?
- Is the release year plausible? (should be ≤ broadcast year)

**Fill: `match_correct`**
- `yes` — Perfect match (or very close, e.g., missing "The" prefix)
- `partial` — Mostly correct but some discrepancy (e.g., right song but different pressing/version)
- `no` — Wrong release (different song, artist, or label)
- `unknown` — Can't determine (Discogs page ambiguous, OCR too poor)

**Fill: `error_type`** (if `match_correct` = no)
- `wrong_title` — Title doesn't match
- `wrong_artist` — Artist doesn't match
- `wrong_release` — Right song/artist but wrong version/pressing
- `extraction_error` — The extracted data itself was wrong
- `other` — Other issue (explain in notes)

**Examples:**

**Example 1: Correct Match**
```
Extracted: "ANCHORS AWEIGH" by "Phil Green and his Orchestra"
Discogs:   "Anchors Aweigh" by "Phil Green And His Orchestra"
→ match_correct: yes
```

**Example 2: Wrong Release**
```
Extracted: "BLUE MOON" by "Bing Crosby"
Discogs:   "Blue Moon" by "Elvis Presley"
→ match_correct: no
→ error_type: wrong_artist
```

**Example 3: Partial Match**
```
Extracted: "STARDUST" by "Artie Shaw"
Discogs:   "Stardust" by "Artie Shaw and His Orchestra" (1940 pressing)
Broadcast date: 1950
→ match_correct: partial (right song/artist but might be different pressing)
```

#### For UNMATCHED Records (match_method = 'none')

**Step 1: Manual Search**
Go to https://www.discogs.com and search for the title + artist.

**Step 2: Determine Why Unmatched**
**Fill: `match_correct`**: `na` (not applicable — system didn't attempt a match)

**Fill: `error_type`**:
- `not_in_discogs` — You couldn't find it either (likely not in database)
- `extraction_error` — The extracted title/artist is wrong/garbled (OCR error)
- `other` — Matchable but system missed it (explain in notes)

**If you find it**: Add the correct Discogs URL in `notes` column so we can analyze why the system missed it.

**Example:**
```
Extracted: "SUNRISE SERENAD" by "Bob Laine"
Discogs search: Found "Sunrise Serenade" by "Bob Lane"
→ error_type: extraction_error (artist name OCR error: "Laine" vs "Lane")
→ notes: https://www.discogs.com/release/12345678
```

#### Confidence Level
**Fill: `confidence`**
- `high` — You're certain about your judgment
- `medium` — Some uncertainty (ambiguous case)
- `low` — Very uncertain (flag for review)

Use `low` confidence for:
- OCR too poor to read
- Multiple plausible matches on Discogs
- Obscure releases you're unfamiliar with

### Tips for Efficient Annotation

1. **Work in batches** — Group by year or label type
2. **Use keyboard shortcuts** — Copy/paste common values
3. **Flag edge cases** — Use notes liberally for discussion
4. **Take breaks** — Annotation fatigue leads to errors
5. **Be consistent** — Develop your own judgment rules and stick to them

### Quality Checks

Before submitting:
- [ ] All required columns filled (no blanks except `notes`)
- [ ] `match_correct` values are valid: yes/no/partial/unknown/na
- [ ] `error_type` filled for all 'no' matches
- [ ] `confidence` filled for all records
- [ ] URLs in notes are valid (if added)

---

## Common Questions

**Q: What if I can't open the markdown file?**
A: Note in `notes` column, mark as unable to annotate, and skip.

**Q: The OCR is completely garbled. How do I count songs?**
A: Do your best estimate. If impossible, note "OCR illegible" and mark confidence as `low`.

**Q: What if a song appears multiple times on the same page?**
A: Count each occurrence separately (it's a broadcast log, songs can repeat).

**Q: For matching: What if Discogs has multiple releases of the same recording?**
A: If the title/artist/label match, mark `yes` even if it's a different pressing.

**Q: How precise should I be about artist names?**
A: Allow minor differences: "Bing Crosby" vs "Bing Crosby And His Orchestra" is OK.
   But "Bing Crosby" vs "Bob Crosby" is NOT OK.

---

## After Annotation

Once you've completed annotation:

1. Save the file as `*_annotated.csv` (e.g., `extraction_sample_annotated.csv`)
2. Run metrics calculation:
   ```bash
   python evaluation/calculate_metrics.py --task extraction --input evaluation/extraction_sample_annotated.csv
   ```
3. Review the metrics output
4. Investigate any surprising patterns

The metrics script will automatically calculate precision, recall, F1, and field accuracy from your annotations.

---

Good luck! 🎵

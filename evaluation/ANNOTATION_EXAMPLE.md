# Annotation Examples with Real Scenarios

## Example 1: Perfect Extraction (No Errors)

**Page content:**
```
| 17.13 | MUZIEKPROGRAMMA |
| | 1. MY HAPPINESS - Rita Williams, Columbia F.B. 3423 |
| | 2. BLUE SKIES - Bing Crosby, Decca M 32402 |
```

**System extracted:** 2 songs (MY HAPPINESS, BLUE SKIES)

**Annotation:**
- `total_songs_on_page`: **2** (I count 2 songs)
- `false_positives`: **0** (both extractions are real songs)
- `title_errors`: **0** (both titles correct)
- `artist_errors`: **0** (both artists correct)
- `label_errors`: **0** (both labels correct)
- `notes`: *(empty)*

---

## Example 2: System Missed Some Songs

**Page content:**
```
| 17.13 | MUZIEKPROGRAMMA |
| | 1. MY HAPPINESS - Rita Williams, Columbia F.B. 3423 |
| | 2. BLUE SKIES - Bing Crosby, Decca M 32402 |
| | 3. STARDUST - Artie Shaw, HMV B 9714 |
```

**System extracted:** 2 songs (only MY HAPPINESS and BLUE SKIES, missed STARDUST)

**Annotation:**
- `total_songs_on_page`: **3** (I count 3 songs, system missed 1)
- `false_positives`: **0** (the 2 extracted are real songs)
- `title_errors`: **0** (the 2 extracted titles are correct)
- `artist_errors`: **0** (the 2 extracted artists are correct)
- `label_errors`: **0** (the 2 extracted labels are correct)
- `notes`: "Missed STARDUST (3rd song)"

**What this means:**
- Recall = 2/3 = 67% (only got 2 out of 3 songs)
- Precision = 2/2 = 100% (both extractions were correct)

---

## Example 3: System Extracted Non-Song (False Positive)

**Page content:**
```
| 17.00 | Opening, programma melding | Tune. |
| 17.01 | NIEUWS |  |
| 17.04 | MUZIEKPROGRAMMA |
| | 1. MY HAPPINESS - Rita Williams, Columbia F.B. 3423 |
| | 2. BLUE SKIES - Bing Crosby, Decca M 32402 |
```

**System extracted:** 3 items
1. "NIEUWS" (wrong - this is a news segment, not a song!)
2. MY HAPPINESS (correct)
3. BLUE SKIES (correct)

**Annotation:**
- `total_songs_on_page`: **2** (only 2 real songs)
- `false_positives`: **1** (NIEUWS is not a song)
- `title_errors`: **0** (the 2 real songs have correct titles)
- `artist_errors`: **0** (the 2 real songs have correct artists)
- `label_errors`: **0** (the 2 real songs have correct labels)
- `notes`: "NIEUWS extracted as song (false positive)"

**What this means:**
- Recall = 2/2 = 100% (got both real songs)
- Precision = 2/3 = 67% (1 out of 3 extractions was wrong)

---

## Example 4: Title Was Extracted Wrong

**Page content:**
```
| | 1. RIDERS IN THE SKY (Western song) - Bing Crosby, Decca M 32690 |
| | 2. MY HAPPINESS - Rita Williams, Columbia F.B. 3423 |
```

**System extracted:** 2 songs
1. "RIDERS IN THE SKY" (correct - system ignored the subtitle, which is OK)
2. "MY HAPP" (wrong - title truncated/OCR error)

**Annotation:**
- `total_songs_on_page`: **2** (2 songs on page)
- `false_positives`: **0** (both are real songs)
- `title_errors`: **1** (MY HAPPINESS title was extracted wrong as "MY HAPP")
- `artist_errors`: **0** (artists correct)
- `label_errors`: **0** (labels correct)
- `notes`: "MY HAPPINESS title truncated"

---

## Example 5: Artist Was Extracted Wrong

**Page content:**
```
| | BLUE SKIES - Bing Crosby with Orchestra, Decca M 32402 |
```

**System extracted:** 1 song
1. Title: "BLUE SKIES"
2. Artist: "Bing Crosby" (missing "with Orchestra")

**Question: Is this an error?**

**Answer:** **No, this is fine!** Minor variations like "with Orchestra" vs "Bing Crosby" are acceptable. Only count as error if:
- Completely wrong artist name
- Missing important info (e.g., "feat. Louis Armstrong" is significant)

**Annotation:**
- `total_songs_on_page`: **1**
- `false_positives`: **0**
- `title_errors`: **0**
- `artist_errors`: **0** (minor variation OK)
- `label_errors`: **0**
- `notes`: *(empty)*

---

## Example 6: Label Was Extracted Wrong

**Page content:**
```
| | STARDUST - Artie Shaw, HMV B 9714 |
```

**System extracted:**
- Title: "STARDUST" ✓
- Artist: "Artie Shaw" ✓
- Label: "Decca" ✗ (WRONG! Should be HMV)

**Annotation:**
- `total_songs_on_page`: **1**
- `false_positives`: **0**
- `title_errors`: **0**
- `artist_errors`: **0**
- `label_errors`: **1** (extracted Decca, should be HMV)
- `notes`: "Label wrong: extracted Decca but page says HMV"

---

## Quick Reference: When to Count as Error

### Title Errors ✗
- Wrong title completely
- Significant truncation ("MY HAPP" instead of "MY HAPPINESS")
- Missing important subtitle

### NOT Title Errors ✓
- Minor differences ("The Blue Skies" vs "Blue Skies")
- Case differences ("Blue Skies" vs "BLUE SKIES")
- Missing parenthetical notes that aren't part of title

### Artist Errors ✗
- Wrong artist name
- Missing featured artist ("feat. Louis Armstrong")

### NOT Artist Errors ✓
- "Bing Crosby" vs "Bing Crosby with Orchestra"
- "Wayne King" vs "Wayne King and his Orchestra"
- Minor spelling variations

### Label Errors ✗
- Wrong label completely ("Decca" vs "HMV")

### NOT Label Errors ✓
- "Columbia" vs "Col."
- "Philips" vs "Phil."
- Minor abbreviation differences

---

## Pro Tips

1. **Use view_extraction.py** to see page + extractions side-by-side
   ```bash
   python evaluation/view_extraction.py --page-num 1
   ```

2. **Work in batches** - Do all 1950s pages together

3. **Be consistent** - If you allow "with Orchestra" differences in row 1, allow them everywhere

4. **When in doubt** - Add a note and mark confidence as "low" (for matching task)

5. **Common patterns to watch for:**
   - Programme names extracted as songs
   - News segments extracted as songs
   - Duplicates (same song listed twice)
   - OCR errors in titles (especially non-English titles)

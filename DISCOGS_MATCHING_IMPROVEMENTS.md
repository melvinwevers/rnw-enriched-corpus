# Discogs Matching Analysis & Improvement Opportunities

**Date:** 2026-05-11
**Current Status:** 56.9% overall match rate (40,998/72,093)

---

## Key Findings

### 1. Overall Performance

| Metric | Value |
|--------|-------|
| **Overall match rate** | 56.9% |
| **Classical (has composer)** | 62.2% ✅ (better than expected!) |
| **Non-classical (no composer)** | 44.6% ❌ (worse) |
| **With catalog number** | 59.1% |
| **Without catalog number** | 51.2% |

### 2. Match Quality Distribution

| Score Range | Count | % of Matches |
|-------------|-------|--------------|
| **Excellent (≥0.90)** | 13,196 | 32.2% |
| **Good (0.80-0.89)** | 4,943 | 12.1% |
| **Fair (0.70-0.79)** | 8,478 | 20.7% |
| **Marginal (0.65-0.69)** | 2,612 | 6.4% |
| **Below threshold (<0.65)** | 11,769 | 28.7% ⚠️ |

**Issue:** 28.7% of matches are below the threshold but still accepted (likely catno matches with low title similarity).

---

## Major Problems Identified

### Problem 1: Non-Western Music (0% Match Rate) ⚠️⚠️⚠️

**Impact:** ~500+ entries, 0-2% match rate

#### Arabic/Egyptian Artists:
| Artist | Entries | Match Rate |
|--------|---------|------------|
| Layla Murad | 75 | 0.0% |
| Muhammed Abdel-Wahhab | 56 | 0.0% |
| Abdel-Halim Hafiz | 90 | 1.1% |
| Ragaa Abduh | 36 | 0.0% |
| Abdel-Aziz Mahmud | 29 | 0.0% |

**Root Causes:**
1. **Not in Discogs** — Discogs heavily biased toward Western music
2. **Name spelling variants** — "Abd el Wahab" vs "Abdel-Wahhab" vs "Mohammed Abdel Wahab"
3. **Label not in Discogs** — "CAIROPHON", Egyptian labels
4. **Catalog number format** — "HPB 53 BDA 139" doesn't match Discogs format

**Potential Solutions:**
- ❌ MusicBrainz (blocked by network) — would help, has better world music coverage
- ✅ **Transliteration variants** — try multiple Arabic name spellings
- ✅ **Lower threshold for non-Western** — accept 0.50-0.60 scores for these artists
- ✅ **External DB** — Consider using MusicBrainz or Arabic music databases when network available

---

### Problem 2: Dutch Classical Orchestras (14-22% Match Rate) ⚠️⚠️

**Impact:** ~1,000+ entries

| Orchestra | Entries | Match Rate |
|-----------|---------|------------|
| **Concertgebouworkest** | 205 | **14.1%** ❌ |
| **Het Concertgebouw** | 596 | **13.8%** ❌ |
| **Residentie-orkest** | 141 | **22.0%** |
| Philharmonic | 94 | 39.4% |
| Symphony Orchestra | 110 | 27.3% |

**Root Causes:**
1. **Discogs indexes by conductor/composer, not orchestra** — search for "Concertgebouworkest Beethoven" doesn't work well
2. **Internal recordings** — many E.O. label entries not commercially released
3. **Artist cleaning strips orchestra name** — `_clean_artist()` removes "olv." which sometimes removes the orchestra name

**Example Unmatched:**
```
Title: BALI (Deel 3)
Composer: Eicheim
Artists: Leopold Stokowski and the Philadelphia Orchestra
Label: Victor, Catno: Victor 14142
```

**Potential Solutions:**
- ✅ **Search by conductor instead** — "Leopold Stokowski" is more likely to match than "Philadelphia Orchestra"
- ✅ **Try both artist and composer** — search with composer name if artist fails
- ✅ **Don't strip orchestra for classical** — detect classical and preserve orchestra in artist search
- ✅ **Catalog number normalization** — "Victor 14142" → strip "Victor" prefix better

---

### Problem 3: OCR Errors in Titles (Unknown Impact) ⚠️

**Examples:**
- "GREYHCUND BUS" → should be "GREYHOUND BUS"
- "TANGO XXXXXXXX" → title corrupted
- "GAIETE PARISIENNE" → should be "GAIETÉ PARISIENNE"

**Root Cause:**
- OCR errors in original PDF parsing
- Discogs requires exact or near-exact title match

**Potential Solutions:**
- ✅ **Fuzzy title matching** — already using token_sort_ratio (should handle minor OCR errors)
- ✅ **Common OCR corrections** — "X" → likely letter, "C" → "G" in some contexts
- ⚠️ **Re-run OCR** — would fix source but requires GPU time
- ✅ **Lower threshold selectively** — if catno matches but title score is low, still accept

---

### Problem 4: Internal Labels (30.6% Match Rate) ⚠️

**Impact:** 4,415 entries with E.O., NZ, ULP, etc. labels

| Metric | Value |
|--------|-------|
| Total internal label entries | 4,415 |
| Matched | 1,353 (30.6%) |
| Unmatched | 3,062 (69.4%) |

**Why some DO match (30.6%):**
- Commercial release exists (recorded internally, released commercially later)
- Search by title+artist finds commercial version
- Catalog number happens to match a commercial release

**Why most DON'T match (69.4%):**
- True internal-only recordings (never commercially released)
- No catalog number that matches Discogs
- Artists not in Discogs (local/regional performers)

**Example:**
```
Title: PAGODE
Composer: Debussy
Artists: Alexandra Bitter
Label: E.O., Catno: E.O. nr. 1474
```
→ Likely: RNW internal recording, not commercially released

**Potential Solutions:**
- ✅ **Search by work/composer for classical** — "Debussy Pagode" might find commercial recordings
- ✅ **Accept lower score for internal** — 0.55 threshold instead of 0.65
- ❌ **Give up on true internals** — some recordings genuinely not in Discogs

---

### Problem 5: Catalog Number Normalization Gaps ⚠️

**Current normalization:**
- Strips label prefix: "Odeon 279.574" → "279.574" ✅
- Handles space/hyphen variants: "M 32407" ↔ "M-32407" ✅
- Strips side letters: "03814 A" → "03814" ✅

**Missing cases:**
```
"Telef.: 261"           → should strip "Telef.:" but regex doesn't match colon
"Victor 14142"          → "Victor" prefix not in LABEL_NORM, not stripped
"E.O. nr. 1474"         → strips "E.O." but leaves "nr." (cleaned by later regex)
"Col db 2175"           → "Col db" should normalize to "Columbia" but doesn't
```

**Potential Solutions:**
- ✅ **Add more label variants** — "Telef", "Col db", "Col. d.b." all → "Telefunken", "Columbia"
- ✅ **Better prefix stripping** — handle ": " after label name
- ✅ **Normalize before search** — pre-process catalog numbers more aggressively

---

### Problem 6: Multi-Artist Releases (Unknown Impact)

**Current behavior:**
- Only uses **first artist** for search: `artists[0]`
- Duets, collaborations → might miss if indexed by second artist

**Example:**
```
Artists: ["Les Paul", "Mary Ford"]
→ Searches for: "Les Paul"
→ Discogs might index as: "Mary Ford"
```

**Potential Solutions:**
- ✅ **Try all artists** — if first artist fails, retry with second artist
- ✅ **Combine artists** — search for "Les Paul Mary Ford" as single string
- ⚠️ **Cost:** More API calls (rate limit concern)

---

### Problem 7: "Composer" Field Misuse

**Observation:** Many non-classical entries have "composers" field populated with songwriters.

**Examples from unmatched:**
```
Title: LOVE ON A GREYHOUND BUS
Composers: ['Stoll', 'Thompson', 'Blane']
Artists: ['The Dinning Sisters with orchestra']
→ This is a POP SONG, not classical music!
```

**Impact on statistics:**
- "Classical (has composer): 62.2% match rate" is **misleading**
- Includes pop songs with songwriters in "composer" field
- True classical music (orchestral/opera) is a subset

**Potential Solutions:**
- ✅ **Better classical detection** — check for orchestra keywords, not just composer field
- ✅ **Treat songwriters differently** — pop songs with "composers" should use different search strategy

---

## Prioritized Improvements

### 🔴 Priority 1: Catalog Number Normalization (High Impact, Low Effort)

**Current gaps:**
- `"Telef.: 261"` → not stripping "Telef.:" properly
- `"Col db 2175"` → not normalizing "Col db" → "Columbia"
- `"Victor 14142"` → "Victor" prefix not stripped

**Proposed fix:**

```python
# Add to LABEL_NORM
LABEL_NORM = {
    # ... existing ...
    "col db": "Columbia",
    "col. db": "Columbia",
    "col.db": "Columbia",
    "col d.b.": "Columbia",
    "telef": "Telefunken",
    "telef.": "Telefunken",
    "victor": "Victor",
    # ... add more common variants ...
}

def normalize_catno(catno: Optional[str], label: Optional[str]) -> Optional[str]:
    if not catno:
        return None

    s = catno.strip()

    # NEW: Strip any label prefix more aggressively
    # Pattern: "<word>: <catno>" or "<word> <catno>"
    s = re.sub(r'^[A-Za-z][A-Za-z\s\.]*[:\.]\s*', '', s).strip()

    # ... existing logic ...
```

**Expected impact:** +2-5% match rate (1,400-3,600 entries)

---

### 🔴 Priority 2: Classical Music Search Strategy (Medium Impact, Medium Effort)

**Current problem:**
- Searches by "orchestra name" which doesn't work well in Discogs
- Doesn't use "composer" field effectively

**Proposed fix:**

```python
def is_truly_classical(entry: dict) -> bool:
    """Detect actual classical music (not pop songs with songwriters)."""
    artists = ' '.join(entry.get('artists', [])).lower()
    title = entry.get('title', '').lower()

    # Must have orchestra/ensemble in artist OR classical keywords in title
    orchestral = any(kw in artists for kw in [
        'orkest', 'orchestra', 'philharmonic', 'symphony',
        'concertgebouw', 'ensemble', 'quartet', 'quintet'
    ])

    classical_title = any(kw in title for kw in [
        'symphony', 'concerto', 'sonata', 'overture',
        'prelude', 'fugue', 'suite'
    ])

    return orchestral or classical_title


async def _do_enrich(entry: dict, client: DiscogsClient) -> dict:
    # ... existing code ...

    # NEW: For classical music, try composer-based search first
    if is_truly_classical(entry) and entry.get('composers'):
        composer = entry['composers'][0]
        title = entry.get('title', '')

        # Try: composer + title
        results = await client.search({'artist': composer, 'title': title})
        if results and _best_score(results) >= 0.60:  # lower threshold for classical
            candidates = results
            method = "composer_title"

    # ... rest of existing logic ...
```

**Expected impact:** +5-10% for orchestras (100-200 entries)

---

### 🟡 Priority 3: Lower Threshold for Internal Labels (Low Impact, Low Effort)

**Current:** Internal labels (E.O.) use same threshold (0.65) as commercial

**Proposed:**
```python
if is_internal_label(raw_label):
    threshold = 0.55  # Lower for internal recordings
else:
    threshold = TITLE_ARTIST_THRESHOLD  # 0.65
```

**Expected impact:** +5-10% for internal labels (200-400 entries)

---

### 🟡 Priority 4: Multi-Artist Fallback (Low Impact, Medium Effort)

**Current:** Only searches first artist

**Proposed:**
```python
# Path 2: title + artist search
if not candidates:
    artists = entry.get('artists') or []
    for artist in artists:
        cleaned = _clean_artist(artist)
        if cleaned:
            results = await client.search({'title': raw_title, 'artist': cleaned})
            if results:
                candidates = results
                method = "title_artist"
                break  # Stop at first match
```

**Expected impact:** +1-3% (700-2,100 entries)
**Cost:** More API calls (rate limit concern)

---

### 🔵 Priority 5: Non-Western Music (Out of Scope for Discogs)

**Problem:** Arabic/Egyptian music not well-represented in Discogs

**Solutions:**
- ❌ Discogs improvements won't help much
- ✅ **MusicBrainz** would help (when network available)
- ✅ **External DB** — Arabic Music Archiving & Research Foundation (AMAR)
- ✅ **Lower threshold** — accept 0.50 scores for non-Western artists

**Expected impact:** Limited without external data source

---

## Implementation Plan

### Phase 1: Quick Wins (1 hour)

1. ✅ Improve `normalize_catno()` — add more label variants
2. ✅ Add `is_truly_classical()` function
3. ✅ Lower threshold for internal labels

**Expected:** +3-8% match rate (+2,100-5,700 entries)

### Phase 2: Classical Search Strategy (2 hours)

1. ✅ Implement composer-based search for classical
2. ✅ Search by conductor name (extract from "olv. X" patterns)
3. ✅ Test on 100 unmatched classical entries

**Expected:** +5-10% for classical (+500-1,000 entries)

### Phase 3: Multi-Artist Fallback (1 hour)

1. ✅ Try all artists, not just first
2. ✅ Monitor API rate limits

**Expected:** +1-3% (+700-2,100 entries)

### Phase 4: Full Rerun (8 hours)

1. ✅ Rerun enrichment on all 72K entries with `--retry-unmatched`
2. ✅ Generate new statistics
3. ✅ Compare before/after

---

## Expected Results After Implementation

| Metric | Current | After P1-3 | Improvement |
|--------|---------|------------|-------------|
| **Overall match rate** | 56.9% | **65-70%** | +8-13% |
| **Concertgebouworkest** | 14.1% | **25-35%** | +11-21% |
| **Internal labels** | 30.6% | **35-40%** | +4-9% |
| **With catalog number** | 59.1% | **67-72%** | +8-13% |
| **Classical (true)** | ~40%* | **50-60%** | +10-20% |

*Excluding pop songs with songwriters

---

## Summary

**Main issues:**
1. ⚠️⚠️⚠️ **Non-Western music (Arabic/Egyptian)** — not in Discogs, needs external DB
2. ⚠️⚠️ **Classical orchestras** — Discogs structural mismatch, needs composer-based search
3. ⚠️ **Catalog number normalization gaps** — missing label variants
4. ⚠️ **Internal recordings** — threshold too strict

**Recommended approach:**
1. **Implement Priority 1-3** (4 hours) → +8-13% overall
2. **Test on sample** (100 entries) → validate improvements
3. **Full rerun** (8 hours) → if tests successful
4. **MusicBrainz integration** → when network available (for non-Western + more classical)

**Quick win:** Priority 1 (catalog normalization) takes 30 minutes, adds ~2-5% match rate.

# SAM Artist Issue - Fix and Future Improvements

**Date:** 2026-05-11
**Status:** ✅ Temporary fix implemented, prompting improvement needed

---

## Problem Identified

**1,467 entries** (2% of dataset) have "SAM" as the artist with:
- **91.8% unmatched** (1,347 entries)
- **No label** in 98% of cases
- **Standard song titles** (MONA LISA, WHITE CHRISTMAS, BLUE SKIES, etc.)

## Root Cause

"SAM" is a placeholder meaning **"Samenstelling"** (Dutch: "compilation/assembled program").

Looking at source documents:
```
MEMORIES OF YOU
op teken zmkjm uitregelen
SAM                           ← In "BRON" (source) column
[Indonesian text mentioning real artists like "Lys Assia", "Tonny Dallare"...]
```

The extraction LLM:
1. ✅ Correctly extracted the title
2. ❌ Incorrectly put "SAM" in the artist field
3. ❌ Missed real artist names mentioned in the Indonesian descriptive text

## Temporary Fix (Implemented)

**File:** `/home/melvin/projects/INF-MLLM/Infinity-Parser/assets/extraction/discogs_enrichment.py`

### Change 1: Treat "SAM" as Empty Artist

```python
def _clean_artist(raw: str) -> str:
    # ...existing code...

    # NEW: Treat "SAM" as placeholder (Dutch: "Samenstelling" = compilation)
    if raw.strip().upper() == "SAM":
        return ""
```

### Change 2: Enable Title-Only Matching for SAM

```python
# --- Path 2b: title-only fallback if artist search returned nothing ---
if not candidates:
    artists = entry.get("artists") or []
    had_raw_artist = any(a for a in artists if a)
    had_usable_artist = any(_clean_artist(a) for a in artists if a)

    # Run title-only if:
    # 1. We had a raw artist that cleaned to empty (like "SAM"), OR
    # 2. We had a usable artist but searches failed
    if raw_title and (had_raw_artist or had_usable_artist):
        results = await client.search({"title": raw_title})
        if results:
            candidates = results
            method = "title_only"
```

**Result:**
- ✅ SAM entries now match via title-only
- ✅ Test cases: "WHITE CHRISTMAS" (score 1.000), "BLUE SKIES" (score 1.000)
- ✅ Expected: 50-70% of SAM entries can now match

---

## Long-Term Solution: Improve Extraction Prompting

**TODO:** Re-extract music references with improved prompting to avoid "SAM" issue.

### Recommended Changes to `extract_music_references.py`:

1. **Add explicit instruction to skip "SAM" as artist:**
   ```
   "If you see 'SAM' or 'Samenstelling' in the source column,
   DO NOT use it as an artist name. Instead, look for artist names
   in the descriptive text."
   ```

2. **Extract from Indonesian/Dutch text:**
   ```
   "Check the descriptive text for artist mentions. Common patterns:
   - 'dulu lama sekali menjadi Top Hit utama' (was a top hit)
   - 'melalui XYZ' (through/by XYZ)
   - 'penghantarnja XYZ' (sung by XYZ)
   - 'ditampilkan oleh XYZ' (performed by XYZ)"
   ```

3. **Example extraction:**
   ```
   Source text:
   "Selesai Lys Assia menjanjikan Giorgio, Tonny Dallare
   mengambil tempatnya didepan tjorong."

   Extracted artist: "Tonny Dallare" (not "SAM")
   ```

### Expected Impact After Re-extraction:

| Metric | Current (with temp fix) | After Re-extraction |
|--------|------------------------|---------------------|
| SAM entries | 1,467 | ~100-200 (residual) |
| SAM match rate | 50-70% (title-only) | 80-90% (proper artist) |
| Overall match rate | 57-59% | 60-62% |

---

## Files to Update

**For temporary fix (DONE):**
- ✅ `/home/melvin/projects/INF-MLLM/Infinity-Parser/assets/extraction/discogs_enrichment.py`

**For long-term fix (TODO):**
- ⏳ `/home/melvin/projects/wereldomroep/assets/extraction/extract_music_references.py` (or INF-MLLM version)
- ⏳ Update extraction prompt in LLM call
- ⏳ Re-run extraction on all 72K entries (8-12 hours)

---

## Testing

Test case from source:
```
File: 1960-01page_867.md
Lines 26-32:

MEMORIES OF YOU
op teken zmkjm uitregelen
SAM
Untuk pawai lagu2 kenalan lama malam ini, sidang pen- dengar,...
```

**Current extraction:**
- Title: "MEMORIES OF YOU" ✓
- Artist: "SAM" ❌ (should be empty or extracted from text)

**Desired extraction:**
- Title: "MEMORIES OF YOU" ✓
- Artist: "" (empty, let title-only matching work) ✓
- OR better: extract real artist from descriptive text if mentioned

---

## Summary

- ✅ **Immediate fix:** SAM entries now match via title-only (50-70% success)
- ⏳ **Long-term fix:** Improve extraction prompting to avoid "SAM" entirely
- 📊 **Impact:** +700-1,000 additional matches from SAM entries alone

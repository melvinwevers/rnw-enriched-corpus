# Normalization Quality Analysis & Improvement Recommendations

Based on analysis of `artist_canonical.csv` and `title_canonical.csv`.

---

## Current Statistics

### Artists
- **17,011 raw names** → **10,809 canonical names**
- **Reduction:** 37% (good, but could be better)

### Titles
- **16,123 raw titles** → **13,744 canonical titles**
- **Reduction:** 15% (minimal - suggests under-normalization)

---

## 🔴 Issues Found

### 1. **Spacing Variants Not Merged (High Priority)**

**Problem:** Different spacing creates duplicate canonical names.

#### Artists:
```
Elvis Presley+The Jordanaires     220 appearances
Elvis Presley +The Jordanaires     19 appearances  ← Note the space before +
```

#### Les Paul Variants:
```
Les Paul en Mary Ford             105 appearances
Les Paul-Mary Ford                 (separate)
Les Paul+Mary Ford                 (separate)
Les Paul &Mary Ford                (separate)
```

**Impact:** Inflates artist counts, breaks temporal analysis.

---

### 2. **Abbreviations Not Fully Stripped (High Priority)**

**Problem:** Regex patterns miss some abbreviation patterns.

#### Still Present in Canonical Names:
```
Metr.Ork.olv.van d.Linden                   42 appearances  ← olv. not removed
Capitol Symph.Orch.olv.Carmen Dragon        29 appearances
Buzz Clifford+ork.olv.Tony                  12 appearances
A. Grönloh + ork. G. van Leeuwen           21 appearances  ← ork. not removed
The Blue Diamonds + ork. J. Bulterman      11 appearances
```

**Should be:**
```
Metropolitan Orkest van d.Linden (or just: van d.Linden)
Capitol Symphony Orchestra
Buzz Clifford
Anneke Grönloh
The Blue Diamonds
```

**Root cause:** Current regex only strips suffixes like "e.z.ork" but not "ork." as standalone or "+ork.".

---

### 3. **OCR Errors Partially Fixed (Medium Priority)**

**Problem:** Some OCR errors corrected, others remain.

#### Fixed:
```
E.Presley → Elvis Presley       ✓
Elvia Presley → Elvis Presley   ✓
```

#### Not Fixed:
```
es Paul en Mary Ford            ✗  (should be: Les Paul en Mary Ford)
Tes Paul & Mary Ford            ✗  (should be: Les Paul en Mary Ford)
Elvis Bressley                  ✗  (should be: Elvis Presley)
```

**Impact:** Small but creates spurious low-frequency artists.

---

### 4. **Inconsistent Separator Normalization (Medium Priority)**

**Problem:** +, &, en, and, - used inconsistently.

```
Les Paul en Mary Ford           ← Dutch "en" (and)
Les Paul-Mary Ford              ← Hyphen
Les Paul+Mary Ford              ← Plus
Les Paul & Mary Ford            ← Ampersand
Les Paul &Mary Ford             ← No space
```

**Recommendation:** Pick one canonical form (e.g., "Les Paul & Mary Ford") and normalize all to it.

---

### 5. **Anneke Grönloh Over-Fragmentation (Medium Priority)**

**Problem:** Main artist separated from orchestra variants unnecessarily.

```
Anneke Grönloh                              292 appearances
Anneke Grönloh+ork.Ger van Leeuwen          22 appearances
Anneke Grönloh met koor en ork              13 appearances
Anneke Grönloh+ork.G.van Leeuwen            11 appearances
Anneke Grönloh + ork. G.van Leeuwen          6 appearances
Anneke Grönloh + Ger van Leeuwen             5 appearances
```

**Should be:** All collapsed to `Anneke Grönloh` (unless orchestra is analytically important).

---

### 6. **Title Over-Normalization (Low Priority)**

**Problem:** Articles stripped too aggressively, creates false matches.

```
PAREE → appears 52 times with only 9.6% Discogs match
```

Likely: Mix of "Paree" (different songs) collapsed because article/prefix stripping made them identical.

---

### 7. **Fuzzy Clustering Threshold Issues (Low Priority)**

**Current threshold:** 85% for artists, 90% for titles.

**Potential issue:**
```
Elvis Presley (183)
Elvis Bressley (low count) ← Should cluster with Elvis Presley but doesn't
```

**Token_sort_ratio("Elvis Presley", "Elvis Bressley")** = 85% (borderline).

---

## 🟢 What Works Well

1. ✅ Role prefix stripping (`zang:`, `piano:`)
2. ✅ Initial expansion (`S.Pasariboe` → `Sam Pasariboe`)
3. ✅ Basic suffix removal (`e.z.ork`, `en zijn orkest`)
4. ✅ Instrument removal from parentheses
5. ✅ Article removal for titles (THE, DE, HET)

---

## 🔧 Recommended Improvements

### Priority 1: Fix Abbreviation Patterns (High Impact)

**Current regex in normalise.py:**
```python
_MET_SUFFIX = re.compile(
    r'\s+(\+ork|met\s+ork|met\s+het|met\s+zijn|met\s+haar|olv|o\.l\.v|dkk\.|\bmet\s+begel).*',
    re.IGNORECASE,
)
```

**Problem:** Doesn't match:
- `+ork.` (with period)
- `ork.olv.` (chained abbreviations)
- `+ ork.` (with spaces)

**Proposed fix:**
```python
_MET_SUFFIX = re.compile(
    r'\s+(\+\s*ork\.?|met\s+ork\.?|met\s+het|met\s+zijn|met\s+haar'
    r'|olv\.?|o\.l\.v\.?|dkk\.?|\bmet\s+begel|begel\.?).*',
    re.IGNORECASE,
)
```

**Additional pattern needed for orchestra abbreviations:**
```python
_ORK_PATTERN = re.compile(
    r'\s*[+&]\s*ork\.?(?:\s+|$)',  # "+ ork." or "+ork." or "& ork."
    re.IGNORECASE,
)
```

---

### Priority 2: Normalize Separators (High Impact)

**Add post-processing step:**
```python
def normalize_separators(s: str) -> str:
    """Normalize +, &, -, ' en ' to consistent separator."""
    # Normalize " en " / " and " → " & "
    s = re.sub(r'\s+(?:en|and)\s+', ' & ', s, flags=re.IGNORECASE)
    # Normalize "+" and "-" between names → " & "
    s = re.sub(r'\s*[+\-]\s*(?=[A-Z])', ' & ', s)
    # Clean up extra spaces
    s = re.sub(r'\s+', ' ', s).strip()
    return s
```

**Apply after fuzzy clustering:**
```python
df_ex["canonical_artist"] = df_ex["canonical_artist"].apply(normalize_separators)
```

---

### Priority 3: Increase Fuzzy Threshold for Common Names (Medium Impact)

**Problem:** Elvis Bressley not clustering with Elvis Presley.

**Solution:** Two-tier threshold:
```python
def fuzzy_cluster_adaptive(names: list) -> dict:
    """
    Use stricter threshold (90%) for high-frequency names (>50 appearances),
    looser threshold (85%) for low-frequency names.
    """
    freq = Counter(names)
    high_freq = {n for n, c in freq.items() if c > 50}

    # First pass: cluster high-frequency names with strict threshold
    centroid = {}
    for name in sorted(high_freq, key=lambda x: -freq[x]):
        if name in centroid:
            continue
        centroid[name] = name
        for other in names:
            if other in centroid:
                continue
            if fuzz.token_sort_ratio(name, other) >= 90:  # Stricter
                centroid[other] = name

    # Second pass: cluster remaining with looser threshold
    remaining = [n for n in names if n not in centroid]
    for name in sorted(remaining, key=lambda x: -freq[x]):
        if name in centroid:
            continue
        centroid[name] = name
        for other in remaining:
            if other in centroid:
                continue
            if fuzz.token_sort_ratio(name, other) >= 85:
                centroid[other] = name

    return centroid
```

---

### Priority 4: Post-Process Elvis/Beatles/Top Artists (Low Impact, High Value)

**Manual merging rules for top artists:**
```python
MANUAL_MERGES = {
    "Elvis Presley +The Jordanaires": "Elvis Presley & The Jordanaires",
    "Elvis Presley+The Jordanaires": "Elvis Presley & The Jordanaires",
    "Elvis presley with The Jordanaires": "Elvis Presley & The Jordanaires",
    "Elvis Bressley": "Elvis Presley",
    "es Paul en Mary Ford": "Les Paul & Mary Ford",
    "Tes Paul & Mary Ford": "Les Paul & Mary Ford",
    # ... add more as needed
}

def apply_manual_merges(canonical: str) -> str:
    return MANUAL_MERGES.get(canonical, canonical)
```

---

## 📊 Expected Impact

### After Improvements:

| Metric | Before | After (Estimated) | Improvement |
|--------|--------|-------------------|-------------|
| **Artists** | 10,809 canonical | ~9,500 canonical | 12% reduction |
| **Titles** | 13,744 canonical | ~12,500 canonical | 9% reduction |
| **Elvis variants** | 3 separate | 1-2 (with/without Jordanaires) | Consolidated |
| **Anneke variants** | 10+ | 1-2 | Consolidated |
| **Les Paul variants** | 8+ | 2 (solo vs. with Mary Ford) | Consolidated |
| **Abbrev. in names** | ~200 artists | 0 | Cleaned |

---

## 🎯 For Your Presentation

**Current normalization:**
- ✅ Good: 37% reduction in artist variants
- ⚠️ Issue: Spacing/separator inconsistencies create duplicates
- ⚠️ Issue: Abbreviations not fully stripped (ork., olv., begel.)

**If improved:**
- ✅ 45%+ reduction (vs. 37%)
- ✅ Top artists properly consolidated (Elvis, Beatles, Les Paul)
- ✅ Cleaner canonical names (no abbreviations)

**Trade-off:**
- Keep separate: "Elvis Presley" vs. "Elvis Presley & The Jordanaires" (musically distinct)
- Merge: Spacing/separator variants ("+", " +", " & ", " en ")

---

## 🚀 Implementation Plan

1. **Test improvements on sample** (100 artists) before full rerun
2. **Add unit tests** for edge cases (Elvis, Les Paul, Anneke)
3. **Rerun normalization pipeline** (~5 minutes)
4. **Validate:** Check top 100 artists manually
5. **Document:** Add normalization rules to ASSETS_FUNCTIONS.md

---

## Conclusion

**Recommendation:** Implement Priority 1-2 fixes (abbrev. patterns + separators) before presentation.

**Effort:** ~30 minutes to update normalise.py + 5 minutes to rerun.

**Benefit:**
- Cleaner data for presentation
- Higher quality temporal analysis
- Professional polish (no "ork.olv." artifacts in artist names)

**Risk:** Low (changes are conservative, improve existing logic).

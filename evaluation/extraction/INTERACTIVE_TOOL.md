# Interactive Annotation Tool Guide

## Quick Start

```bash
# Start annotating
python evaluation/annotate_interactive.py
```

That's it! The tool will:
- ✅ Show each page content
- ✅ Show extracted songs
- ✅ Ask you simple questions
- ✅ Auto-save your progress
- ✅ Let you resume later

---

## What It Looks Like

The tool will display:

```
================================================================================
PAGE CONTENT: 1950-01page_819.md
================================================================================
   1 | RADIO NEDERLAND - WERELDOMROEP
   2 |
   3 | DAGRAPPORT VAN DE OMROEPER
  ...
  15 | MY HAPPINESS. Rita Williams, Columbia F.B. 3423
  ...

================================================================================
EXTRACTED SONGS: 5 total
================================================================================
[1] MY HAPPINESS
    🎤 Artist: Rita Williams
    💿 Label: Columbia  |  Cat#: F.B. 3423
    🕐 Time: 17:13
    ✓ Matched (score: 0.66)

[2] BLUE SKIES
    🎤 Artist: Bing Crosby
    💿 Label: Decca  |  Cat#: M 32402
    ...

Now let's annotate this page:

Q1: How many songs are ACTUALLY on this page? [5]: _
```

You just type your answers!

---

## The Questions You'll Answer

For each page, you'll be asked **5 simple questions**:

### Q1: Total songs on page
**"How many songs are ACTUALLY on this page?"**
- Count all songs you see
- Press Enter if the default looks right

### Q2: False positives
**"How many extracted items are NOT songs?"**
- How many of the extractions are wrong?
- Usually 0 (most extractions are correct)

### Q3-5: Field errors (only if there are correct extractions)
**"How many have wrong titles/artists/labels?"**
- Count errors in each field
- Usually 0 or just 1-2

### Q6: Notes (optional)
**"Any notes or observations?"**
- Add comments if you want
- Press Enter to skip

---

## Features

### Auto-Save
- Saves every 5 pages automatically
- No work lost if you quit

### Resume Anytime
```bash
# Resume from page 50
python evaluation/annotate_interactive.py --start 50
```

### Navigation
During annotation:
- `skip` - Skip current page
- `back` - Go to previous page
- `quit` - Save and exit
- `redo` - Redo current page

### Already Annotated Pages
If you go back to a page you already did:
- Shows "Already annotated!"
- Ask if you want to re-do it
- Press Enter to skip

### Progress Tracking
At the end:
```
Progress: 75/150 pages annotated (50.0%)

To resume later, run:
  python evaluation/annotate_interactive.py --start 76
```

---

## Tips for Faster Annotation

1. **Use defaults** - If the suggested number looks right, just press Enter
2. **Most pages are perfect** - Usually you'll just press Enter 5 times
3. **Work in sessions** - Do 20-30 pages, take a break
4. **Use notes sparingly** - Only for weird cases
5. **Don't overthink** - If something is ~95% right, it's OK

---

## Example Session

```
Page 1 of 150

[Page content and extractions shown]

Q1: How many songs are ACTUALLY on this page? [5]: 5 ↵
Q2: How many extracted items are NOT songs? [0]: 0 ↵
Q3: Title errors [0]: 0 ↵
Q4: Artist errors [0]: 0 ↵
Q5: Label errors [0]: 0 ↵
Q6: Notes []: ↵

✓ Progress saved

Page 2 of 150
...
```

Most pages are 5 Enter presses = **~30 seconds per page**.

---

## Common Scenarios

### Scenario 1: Perfect extraction (most common)
- Q1: Press Enter (default is correct)
- Q2: 0 ↵
- Q3-5: 0 ↵ 0 ↵ 0 ↵
- Q6: ↵

**Time: 30 seconds**

### Scenario 2: Missed some songs
- Q1: Type actual count (e.g., "7" if system got 5 but page has 7)
- Q2: 0 ↵
- Q3-5: 0 ↵ 0 ↵ 0 ↵
- Q6: "Missed 2 songs at bottom" ↵

**Time: 1 minute**

### Scenario 3: Some errors
- Q1: 5 ↵
- Q2: 1 ↵ (one extraction was wrong)
- Q3: 1 ↵ (one title error)
- Q4: 0 ↵
- Q5: 0 ↵
- Q6: "Programme name extracted as song" ↵

**Time: 1 minute**

---

## Estimated Time

- **Perfect pages (80%)**: 30 sec each
- **Pages with minor issues (15%)**: 1 min each
- **Complex pages (5%)**: 2-3 min each

**Total for 150 pages: ~8-10 hours**

Much faster than manual CSV editing!

---

## Output

Creates: `evaluation/extraction_sample_annotated.csv`

Use this with the metrics calculator:
```bash
python evaluation/calculate_metrics.py \
  --task extraction \
  --input evaluation/extraction_sample_annotated.csv
```

---

## Troubleshooting

**"Page not found" error**
- Some pages might be missing from output_folders
- Type `skip` to skip them

**"FileNotFoundError" for JSONL**
- Make sure you ran the extraction pipeline first
- Check that `assets/extraction/music_references_enriched.jsonl` exists

**Want to start over?**
```bash
# Delete annotated file and restart
rm evaluation/extraction_sample_annotated.csv
python evaluation/annotate_interactive.py
```

**Want to review annotations?**
```bash
# Open the CSV in your editor
open evaluation/extraction_sample_annotated.csv
```

---

Enjoy the much easier annotation process! 🎉

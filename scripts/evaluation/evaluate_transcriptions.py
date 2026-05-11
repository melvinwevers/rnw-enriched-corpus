#!/usr/bin/env python3
"""
Evaluate OCR quality against the Transkribus gold-standard transcriptions.
Calculates Character Error Rate (CER) and Word Error Rate (WER).

Gold-standard files live in ocr-goldstandard/txt/ and are prefixed NNNN_
(e.g. 0001_1950-01page_464.txt). OCR plaintext files live in
ocr_evaluation_comparison/ocr_plaintext/ without that prefix.
"""

import json
import re
from pathlib import Path
from collections import defaultdict

try:
    from rapidfuzz.distance import Levenshtein as _Lev

    def char_distance(s1, s2):
        return _Lev.distance(s1, s2)

    def word_distance(words1, words2):
        # rapidfuzz operates on sequences; pass lists of strings directly
        return _Lev.distance(words1, words2)

except ImportError:
    try:
        import Levenshtein as _L

        def char_distance(s1, s2):
            return _L.distance(s1, s2)

        def word_distance(words1, words2):
            # python-Levenshtein only handles strings; fall back to DP
            return _word_dp(words1, words2)

    except ImportError:
        def char_distance(s1, s2):
            return _char_dp(s1, s2)

        def word_distance(words1, words2):
            return _word_dp(words1, words2)


def _char_dp(s1, s2):
    if len(s1) < len(s2):
        return _char_dp(s2, s1)
    if not s2:
        return len(s1)
    prev = list(range(len(s2) + 1))
    for c1 in s1:
        curr = [prev[0] + 1]
        for j, c2 in enumerate(s2):
            curr.append(min(curr[-1] + 1, prev[j + 1] + 1, prev[j] + (c1 != c2)))
        prev = curr
    return prev[-1]


def _word_dp(w1, w2):
    m, n = len(w1), len(w2)
    dp = list(range(n + 1))
    for i in range(1, m + 1):
        new = [i]
        for j in range(1, n + 1):
            new.append(min(new[-1] + 1, dp[j] + 1, dp[j - 1] + (w1[i - 1] != w2[j - 1])))
        dp = new
    return dp[-1]


MANIFEST_JSON = "ocr_evaluation_sample_50.json"
OCR_DIR = Path("ocr_evaluation_comparison/ocr_plaintext")
GOLDSTANDARD_DIR = Path("ocr-goldstandard/txt")
RESULTS_FILE = "ocr_evaluation_results.json"


def normalize(text):
    text = text.lower()
    # Resolve hyphenation: word- followed by newline or slash joins with next word
    text = re.sub(r'-\s*/?\s*\n\s*', '', text)   # hyphen + optional slash + newline
    text = re.sub(r'-\n\s*', '', text)            # hyphen + newline (no slash)
    text = text.replace('/', ' ')                  # remaining slashes are line-break markers
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def cer(reference, hypothesis):
    ref = normalize(reference)
    hyp = normalize(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    return char_distance(ref, hyp) / len(ref)


def wer(reference, hypothesis):
    ref_words = normalize(reference).split()
    hyp_words = normalize(hypothesis).split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    return word_distance(ref_words, hyp_words) / len(ref_words)


def build_goldstandard_map():
    """Return {base_name: Path} stripping the leading NNNN_ prefix."""
    mapping = {}
    for p in GOLDSTANDARD_DIR.glob("*.txt"):
        # filename: 0001_1950-01page_464.txt → key: 1950-01page_464
        key = re.sub(r'^\d+_', '', p.stem)
        mapping[key] = p
    return mapping


def main():
    with open(MANIFEST_JSON) as f:
        manifest = json.load(f)

    if not GOLDSTANDARD_DIR.exists():
        print(f"Error: gold-standard directory not found: {GOLDSTANDARD_DIR}")
        return

    goldstandard = build_goldstandard_map()
    print(f"Gold-standard files found: {len(goldstandard)}")
    print(f"Manifest entries: {len(manifest)}")

    results = []
    by_year = defaultdict(lambda: {'cer': [], 'wer': []})
    missing_ocr = missing_gs = 0

    for entry in manifest:
        base = entry['filename'].replace('.md', '')
        year = entry['year']

        ocr_path = OCR_DIR / f"{base}.txt"
        gs_path = goldstandard.get(base)

        if not ocr_path.exists():
            print(f"  MISSING OCR: {base}")
            missing_ocr += 1
            continue
        if gs_path is None:
            print(f"  MISSING gold-standard: {base}")
            missing_gs += 1
            continue

        ocr_text = ocr_path.read_text(encoding='utf-8')
        gs_text = gs_path.read_text(encoding='utf-8')

        c = cer(gs_text, ocr_text)
        w = wer(gs_text, ocr_text)

        results.append({
            'filename': entry['filename'],
            'year': year,
            'month': entry['month'],
            'page_num': entry['page_num'],
            'cer': round(c, 4),
            'wer': round(w, 4),
            'gs_chars': len(gs_text),
            'gs_words': len(gs_text.split()),
            'ocr_chars': len(ocr_text),
            'ocr_words': len(ocr_text.split()),
        })
        by_year[year]['cer'].append(c)
        by_year[year]['wer'].append(w)

        print(f"  {base}: CER={c:.2%}  WER={w:.2%}")

    if not results:
        print("\nNo evaluations completed.")
        return

    overall_cer = sum(r['cer'] for r in results) / len(results)
    overall_wer = sum(r['wer'] for r in results) / len(results)

    year_stats = {
        yr: {
            'count': len(v['cer']),
            'mean_cer': round(sum(v['cer']) / len(v['cer']), 4),
            'mean_wer': round(sum(v['wer']) / len(v['wer']), 4),
        }
        for yr, v in sorted(by_year.items())
    }

    summary = {
        'total_evaluated': len(results),
        'missing_ocr': missing_ocr,
        'missing_goldstandard': missing_gs,
        'overall_cer': round(overall_cer, 4),
        'overall_wer': round(overall_wer, 4),
        'by_year': year_stats,
        'individual_results': results,
    }

    with open(RESULTS_FILE, 'w') as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Pages evaluated : {len(results)}/{len(manifest)}")
    if missing_ocr:
        print(f"Missing OCR     : {missing_ocr}")
    if missing_gs:
        print(f"Missing gold-std: {missing_gs}")
    print(f"\nOverall CER: {overall_cer:.2%}")
    print(f"Overall WER: {overall_wer:.2%}")
    print("\nBy Year:")
    for yr, s in year_stats.items():
        print(f"  {yr} (n={s['count']:2d}): CER={s['mean_cer']:.2%}  WER={s['mean_wer']:.2%}")
    print(f"\nResults saved to: {RESULTS_FILE}")


if __name__ == '__main__':
    main()

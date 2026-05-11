#!/usr/bin/env python3
"""
Prepare OCR outputs for comparison with manual transcriptions.
Strips markdown formatting to create plain text versions.
"""

import json
import re
from pathlib import Path

# Configuration
MANIFEST_JSON = "ocr_evaluation_sample_50.json"
OUTPUT_DIR = Path("ocr_evaluation_comparison")

def strip_markdown(text):
    """
    Convert markdown to plain text for fair comparison.
    Removes headers, bold, italics, etc. but preserves actual content.
    """
    # Remove markdown code fences
    text = re.sub(r'```[\s\S]*?```', '', text)
    text = re.sub(r'`([^`]+)`', r'\1', text)

    # Remove headers (# ## ###)
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)

    # Remove bold/italic (**text** or __text__ or *text* or _text_)
    text = re.sub(r'\*\*([^\*]+)\*\*', r'\1', text)
    text = re.sub(r'__([^_]+)__', r'\1', text)
    text = re.sub(r'\*([^\*]+)\*', r'\1', text)
    text = re.sub(r'_([^_]+)_', r'\1', text)

    # Remove list markers (- * +)
    text = re.sub(r'^\s*[-\*\+]\s+', '', text, flags=re.MULTILINE)

    # Remove link formatting [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)

    # Remove image markers ![alt](url)
    text = re.sub(r'!\[([^\]]*)\]\([^\)]+\)', '', text)

    # Normalize whitespace
    text = re.sub(r'\n\n+', '\n\n', text)  # Max 2 consecutive newlines
    text = text.strip()

    return text

def main():
    # Load manifest
    with open(MANIFEST_JSON) as f:
        manifest = json.load(f)

    print(f"Loaded {len(manifest)} pages from {MANIFEST_JSON}")

    # Create output directory
    OUTPUT_DIR.mkdir(exist_ok=True)
    ocr_dir = OUTPUT_DIR / "ocr_plaintext"
    ocr_dir.mkdir(exist_ok=True)

    # Process each OCR output
    processed = 0
    missing = 0

    for entry in manifest:
        filename = entry['filename']
        base_name = filename.replace('.md', '')

        # Try sampled version first, then original
        ocr_path = Path(entry['ocr_markdown_sampled'])
        if not ocr_path.exists():
            ocr_path = Path(entry['ocr_markdown_original'])

        if not ocr_path.exists():
            print(f"Warning: OCR markdown not found: {filename}")
            missing += 1
            continue

        # Read and strip markdown
        with open(ocr_path, 'r', encoding='utf-8') as f:
            markdown_text = f.read()

        plain_text = strip_markdown(markdown_text)

        # Save plain text
        output_path = ocr_dir / f"{base_name}.txt"
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(plain_text)

        processed += 1

    print(f"\nProcessed {processed} OCR outputs")
    if missing > 0:
        print(f"Warning: {missing} files not found")

    print(f"\nOCR plain text saved to: {ocr_dir}/")
    print(f"\nNext steps:")
    print(f"1. Export your Transkribus transcriptions as .txt files")
    print(f"2. Place them in: {OUTPUT_DIR}/manual_transcriptions/")
    print(f"   (Use same base names as images, e.g., 1950-01page_155.txt)")
    print(f"3. Run: python evaluate_transcriptions.py")

if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""
Interactive annotation tool for extraction quality evaluation.

Displays page content + extractions, prompts for annotation values,
and saves progress automatically.

Usage:
    python evaluation/annotate_interactive.py --sample evaluation/extraction_sample.csv
"""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd


class Colors:
    """Terminal colors for better readability."""
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    END = '\033[0m'


def print_header(text):
    """Print colored header."""
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*80}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.BLUE}{text}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'='*80}{Colors.END}\n")


def print_section(title, content):
    """Print a labeled section."""
    print(f"{Colors.BOLD}{Colors.CYAN}{title}:{Colors.END}")
    print(content)
    print()


def find_page_file(page_name: str, output_folders: Path) -> Path:
    """Find the full path to a page file."""
    for year_dir in output_folders.glob('*'):
        if not year_dir.is_dir():
            continue
        for month_dir in year_dir.glob('*'):
            if not month_dir.is_dir():
                continue
            page_path = month_dir / page_name
            if page_path.exists():
                return page_path
    raise FileNotFoundError(f"Page not found: {page_name}")


def load_extractions(page_name: str, enriched_path: Path) -> list[dict]:
    """Load all music extractions from a specific page."""
    extractions = []
    with open(enriched_path, encoding='utf-8') as f:
        for line in f:
            if line.strip():
                record = json.loads(line)
                if record.get('source_file') == page_name:
                    extractions.append(record)
    return extractions


def display_page(page_path: Path, max_lines: int = 100):
    """Display page content with line numbers."""
    print_header(f"PAGE CONTENT: {page_path.name}")

    with open(page_path, encoding='utf-8', errors='replace') as f:
        lines = f.readlines()

    # Show all lines if short, otherwise truncate
    display_lines = lines if len(lines) <= max_lines else lines[:max_lines]

    for i, line in enumerate(display_lines, 1):
        # Highlight music-related keywords
        line_display = line.rstrip()
        if any(kw in line_display.upper() for kw in ['MUZIEK', 'MANA', 'GRAM']):
            line_display = f"{Colors.YELLOW}{line_display}{Colors.END}"

        print(f"{Colors.CYAN}{i:4d}{Colors.END} | {line_display}")

    if len(lines) > max_lines:
        print(f"\n{Colors.YELLOW}... ({len(lines) - max_lines} more lines, showing first {max_lines}){Colors.END}")

    print()


def display_extractions(extractions: list[dict]):
    """Display extracted music references."""
    print_header(f"EXTRACTED SONGS: {len(extractions)} total")

    if not extractions:
        print(f"{Colors.RED}No extractions found for this page.{Colors.END}\n")
        return

    for i, rec in enumerate(extractions, 1):
        print(f"{Colors.BOLD}{Colors.GREEN}[{i}] {rec.get('title', 'UNKNOWN')}{Colors.END}")

        # Artists
        artists = rec.get('artists')
        if isinstance(artists, list):
            artists_str = ', '.join(str(a) for a in artists if a)
        else:
            artists_str = str(artists) if artists else 'Unknown'
        print(f"    🎤 Artist: {artists_str}")

        # Label & catalog
        label = rec.get('label', 'Unknown')
        catno = rec.get('catalog_number', 'Unknown')
        print(f"    💿 Label: {label}  |  Cat#: {catno}")

        # Time
        time = rec.get('broadcast_time', 'Unknown')
        print(f"    🕐 Time: {time}")

        # Match status
        if rec.get('match_method') != 'none':
            match_score = rec.get('match_score', 0)
            print(f"    {Colors.GREEN}✓ Matched{Colors.END} (score: {match_score:.2f})")
        else:
            print(f"    {Colors.RED}✗ Not matched{Colors.END}")

        print()


def get_input(prompt: str, default: str = "", allow_empty: bool = False) -> str:
    """Get user input with default value."""
    if default:
        prompt_text = f"{prompt} [{default}]: "
    else:
        prompt_text = f"{prompt}: "

    while True:
        value = input(f"{Colors.BOLD}{prompt_text}{Colors.END}").strip()

        if not value and default:
            return default

        if not value and allow_empty:
            return ""

        if value:
            return value

        print(f"{Colors.RED}Please enter a value{Colors.END}")


def get_int_input(prompt: str, default: int = None, min_val: int = 0) -> int:
    """Get integer input with validation."""
    while True:
        value = get_input(prompt, str(default) if default is not None else "", allow_empty=True)

        if not value and default is not None:
            return default

        if not value:
            value = "0"

        try:
            num = int(value)
            if num < min_val:
                print(f"{Colors.RED}Value must be >= {min_val}{Colors.END}")
                continue
            return num
        except ValueError:
            print(f"{Colors.RED}Please enter a valid number{Colors.END}")


def annotate_page(row: pd.Series, extractions: list[dict]) -> dict:
    """Prompt user for annotations for a single page."""
    n_extracted = int(row['n_extracted'])

    print_section("METADATA", f"""
    Page: {row['page_name']}
    Date: {row['date']}
    Type: {row['doc_type']}
    System extracted: {n_extracted} songs
    Matched to Discogs: {row['n_matched']} songs ({row['match_rate']*100:.1f}%)
    """)

    print(f"{Colors.BOLD}Now let's annotate this page:{Colors.END}\n")

    # 1. Total songs on page
    print(f"{Colors.YELLOW}Q1: How many songs are ACTUALLY on this page?{Colors.END}")
    print("    (Count all music references you see, including ones system might have missed)")
    total_songs = get_int_input("Total songs on page", default=n_extracted)

    # 2. False positives
    print(f"\n{Colors.YELLOW}Q2: How many extracted items are NOT songs?{Colors.END}")
    print(f"    (System extracted {n_extracted} items - how many are wrong?)")
    print("    (Examples: news segments, programme names, duplicates)")
    false_positives = get_int_input("False positives", default=0, min_val=0)

    if false_positives > n_extracted:
        print(f"{Colors.RED}Warning: False positives can't exceed total extracted. Setting to {n_extracted}{Colors.END}")
        false_positives = n_extracted

    # 3. Field errors (only for true positives)
    true_positives = n_extracted - false_positives

    if true_positives > 0:
        print(f"\n{Colors.YELLOW}Q3: Field errors in the {true_positives} correctly identified songs:{Colors.END}")

        print(f"    {Colors.CYAN}Title errors:{Colors.END} How many songs have wrong/incomplete titles?")
        title_errors = get_int_input("Title errors", default=0, min_val=0)

        print(f"    {Colors.CYAN}Artist errors:{Colors.END} How many songs have wrong/incomplete artists?")
        artist_errors = get_int_input("Artist errors", default=0, min_val=0)

        print(f"    {Colors.CYAN}Label errors:{Colors.END} How many songs have wrong/incomplete labels?")
        label_errors = get_int_input("Label errors", default=0, min_val=0)
    else:
        print(f"\n{Colors.YELLOW}No true positives (all extractions were false), skipping field errors{Colors.END}")
        title_errors = 0
        artist_errors = 0
        label_errors = 0

    # 4. Notes
    print(f"\n{Colors.YELLOW}Q4: Any notes or observations?{Colors.END}")
    print("    (Optional - press Enter to skip)")
    notes = get_input("Notes", default="", allow_empty=True)

    return {
        'total_songs_on_page': total_songs,
        'false_positives': false_positives,
        'title_errors': title_errors,
        'artist_errors': artist_errors,
        'label_errors': label_errors,
        'notes': notes
    }


def show_summary(annotations: dict, n_extracted: int):
    """Show summary of annotations."""
    total = annotations['total_songs_on_page']
    fp = annotations['false_positives']
    tp = n_extracted - fp
    fn = max(0, total - tp)

    recall = tp / total if total > 0 else 0
    precision = tp / n_extracted if n_extracted > 0 else 0

    print_header("ANNOTATION SUMMARY")
    print(f"  Ground truth songs:     {total}")
    print(f"  System extracted:       {n_extracted}")
    print(f"  True positives:         {tp}")
    print(f"  False positives:        {fp}")
    print(f"  False negatives:        {fn}")
    print(f"  {Colors.GREEN}Recall:    {recall*100:.1f}%{Colors.END}")
    print(f"  {Colors.GREEN}Precision: {precision*100:.1f}%{Colors.END}")

    if tp > 0:
        title_acc = (tp - annotations['title_errors']) / tp
        artist_acc = (tp - annotations['artist_errors']) / tp
        label_acc = (tp - annotations['label_errors']) / tp
        print(f"\n  Field Accuracy:")
        print(f"    Title:  {title_acc*100:.1f}%")
        print(f"    Artist: {artist_acc*100:.1f}%")
        print(f"    Label:  {label_acc*100:.1f}%")

    if annotations['notes']:
        print(f"\n  Notes: {annotations['notes']}")
    print()


def save_progress(df: pd.DataFrame, output_path: Path):
    """Save annotated CSV."""
    df.to_csv(output_path, index=False)
    print(f"{Colors.GREEN}✓ Progress saved to {output_path}{Colors.END}")


def main():
    parser = argparse.ArgumentParser(description="Interactive annotation tool")
    parser.add_argument(
        '--sample',
        type=Path,
        default=Path('evaluation/extraction_sample.csv'),
        help='Path to sample CSV'
    )
    parser.add_argument(
        '--output',
        type=Path,
        help='Output path (default: {sample}_annotated.csv)'
    )
    parser.add_argument(
        '--enriched',
        type=Path,
        default=Path('assets/extraction/music_references_enriched.jsonl'),
        help='Path to enriched JSONL'
    )
    parser.add_argument(
        '--output-folders',
        type=Path,
        default=Path('output_folders'),
        help='Path to output_folders directory'
    )
    parser.add_argument(
        '--start',
        type=int,
        default=1,
        help='Start at this page number (1-indexed)'
    )
    args = parser.parse_args()

    if not args.sample.exists():
        print(f"{Colors.RED}ERROR: Sample file not found: {args.sample}{Colors.END}")
        sys.exit(1)

    # Determine output path
    if args.output:
        output_path = args.output
    else:
        output_path = args.sample.parent / (args.sample.stem + '_annotated.csv')

    # Load from annotated file if it exists, otherwise from sample
    if output_path.exists():
        print(f"Resuming from existing annotations: {output_path}")
        df = pd.read_csv(output_path, comment='#')
    else:
        print(f"Loading sample from {args.sample}...")
        df = pd.read_csv(args.sample, comment='#')
    total_pages = len(df)

    print(f"\n{Colors.BOLD}{Colors.GREEN}{'='*80}")
    print(f"INTERACTIVE ANNOTATION TOOL")
    print(f"{'='*80}{Colors.END}\n")
    print(f"Total pages: {total_pages}")
    print(f"Output: {output_path}")
    print(f"\n{Colors.YELLOW}Commands:{Colors.END}")
    print("  [Enter]  - Continue to next question")
    print("  'skip'   - Skip this page (save as is)")
    print("  'quit'   - Save and exit")
    print("  'back'   - Go to previous page")
    # If no explicit --start given, find the first unannotated page
    if args.start == 1 and 'total_songs_on_page' in df.columns:
        unannotated = df['total_songs_on_page'].isna()
        first_unannotated = int(unannotated.idxmax()) if unannotated.any() else total_pages
        current = first_unannotated
        if current > 0:
            print(f"{Colors.GREEN}Resuming from page {current + 1} of {total_pages} (first unannotated){Colors.END}")
    else:
        current = args.start - 1  # 0-indexed

    input("\nPress Enter to start...")

    while current < total_pages:
        row = df.iloc[current]
        page_num = current + 1

        # Clear screen (works on Unix/Linux/Mac)
        print("\033[2J\033[H")

        print(f"\n{Colors.BOLD}Page {page_num} of {total_pages}{Colors.END}")

        # Auto-skip already annotated pages (unless --start was used to revisit)
        if pd.notna(row.get('total_songs_on_page')):
            current += 1
            continue

        try:
            # Find and display page
            page_path = find_page_file(row['page_name'], args.output_folders)
            display_page(page_path, max_lines=50)

            # Load and display extractions
            extractions = load_extractions(row['page_name'], args.enriched)
            display_extractions(extractions)

            # Get annotations
            annotations = annotate_page(row, extractions)

            # Show summary
            show_summary(annotations, int(row['n_extracted']))

            # Confirm
            confirm = input(f"\n{Colors.BOLD}Save these annotations? (Y/n/redo): {Colors.END}").strip().lower()

            if confirm == 'n':
                print("Skipping...")
                current += 1
                continue

            if confirm == 'redo':
                continue  # Stay on same page

            # Ensure string columns stay as object dtype before assignment
            for str_col in ('notes',):
                if str_col in df.columns and df[str_col].dtype != object:
                    df[str_col] = df[str_col].astype(object)

            # Save to dataframe and write to disk immediately
            for key, value in annotations.items():
                df.at[df.index[current], key] = value
            save_progress(df, output_path)

            current += 1

        except FileNotFoundError as e:
            print(f"{Colors.RED}ERROR: {e}{Colors.END}")
            action = input("Skip this page? (y/N): ").strip().lower()
            if action == 'y':
                current += 1
            continue

        except KeyboardInterrupt:
            print(f"\n\n{Colors.YELLOW}Interrupted. Saving progress...{Colors.END}")
            save_progress(df, output_path)
            break

    # Final save
    print(f"\n{Colors.BOLD}Annotation session complete!{Colors.END}")
    save_progress(df, output_path)

    # Show statistics
    annotated = df['total_songs_on_page'].notna().sum()
    print(f"\nProgress: {annotated}/{total_pages} pages annotated ({annotated/total_pages*100:.1f}%)")
    print(f"\nTo resume later, run:")
    print(f"  python evaluation/annotate_interactive.py --start {annotated + 1}")


if __name__ == '__main__':
    main()

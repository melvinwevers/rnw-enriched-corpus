#!/bin/bash
#
# Wrapper script for OCR PDF processing
# Calls run_parser_simple.py with configurable parameters
#

set -euo pipefail

# Get script directory for relative paths
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Configuration - modify these as needed
INPUT_DIR="${INPUT_DIR:-$PROJECT_ROOT/kitlv_rnw_pdfs}"
OUTPUT_DIR="${OUTPUT_DIR:-$PROJECT_ROOT/output_folders}"
MODEL="${MODEL:-infly/Infinity-Parser-7B}"
DPI="${DPI:-200}"
MAX_NEW_TOKENS="${MAX_NEW_TOKENS:-4096}"
DEVICE="${DEVICE:-auto}"

# Validate input directory
if [ ! -d "$INPUT_DIR" ]; then
    echo "Error: Input directory does not exist: $INPUT_DIR"
    echo "Set INPUT_DIR environment variable or create the directory"
    exit 1
fi

# Create output directory if it doesn't exist
mkdir -p "$OUTPUT_DIR"

echo "=========================================="
echo "OCR Processing Configuration"
echo "=========================================="
echo "Input:  $INPUT_DIR"
echo "Output: $OUTPUT_DIR"
echo "Model:  $MODEL"
echo "Device: $DEVICE"
echo "DPI:    $DPI"
echo "=========================================="
echo ""

# Run the Python OCR script
# The script handles resume logic, progress tracking, and error handling
python3 "$SCRIPT_DIR/run_parser_simple.py" \
    --model "$MODEL" \
    --input "$INPUT_DIR" \
    --output "$OUTPUT_DIR" \
    --dpi "$DPI" \
    --max_new_tokens "$MAX_NEW_TOKENS" \
    --device "$DEVICE"

exit_code=$?

if [ $exit_code -eq 0 ]; then
    echo ""
    echo "All PDFs processed successfully"
else
    echo ""
    echo "Processing completed with some errors (exit code: $exit_code)"
    echo "Check ocr_processing.log for details"
fi

exit $exit_code

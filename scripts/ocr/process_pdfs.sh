#!/bin/bash

# Configuration
INPUT_DIR="/home/melvin/projects/INF-MLLM/Infinity-Parser/kitlv_rnw_pdfs/kitlv_rnw_pdfs"
OUTPUT_DIR="/home/melvin/projects/INF-MLLM/Infinity-Parser/output_folders"
MODEL="infly/Infinity-Parser-7B"
MAX_NUM_SEQS=64
GPU_MEM_UTIL=0.85

# Create output directory if it doesn't exist
mkdir -p "$OUTPUT_DIR"

# Log file
LOG_FILE="$OUTPUT_DIR/processing.log"
echo "Starting PDF processing at $(date)" | tee -a "$LOG_FILE"

# Counter for tracking progress
total_files=$(ls -1 "$INPUT_DIR"/*.pdf 2>/dev/null | wc -l)
current=0

# Iterate over each PDF file
for pdf_file in "$INPUT_DIR"/*.pdf; do
    # Check if file exists (in case no PDFs found)
    if [ ! -f "$pdf_file" ]; then
        echo "No PDF files found in $INPUT_DIR" | tee -a "$LOG_FILE"
        exit 1
    fi

    current=$((current + 1))
    filename=$(basename "$pdf_file")
    pdf_name="${filename%.pdf}"

    # Check if all pages of this PDF have already been processed
    expected_pages=$(pdfinfo "$pdf_file" 2>/dev/null | awk '/^Pages:/ {print $2}')
    processed_pages=$(ls "$OUTPUT_DIR/${pdf_name}page_"*.md 2>/dev/null | wc -l)

    if [ -n "$expected_pages" ] && [ "$processed_pages" -eq "$expected_pages" ]; then
        echo "" | tee -a "$LOG_FILE"
        echo "⏭️  Skipping $current/$total_files: $filename (all $expected_pages pages already processed)" | tee -a "$LOG_FILE"
        continue
    elif [ "$processed_pages" -gt 0 ]; then
        echo "" | tee -a "$LOG_FILE"
        echo "⚠️  Resuming $current/$total_files: $filename ($processed_pages/$expected_pages pages done, processing remainder)" | tee -a "$LOG_FILE"
    fi

    echo "" | tee -a "$LOG_FILE"
    echo "========================================" | tee -a "$LOG_FILE"
    echo "Processing file $current/$total_files: $filename" | tee -a "$LOG_FILE"
    echo "Started at: $(date)" | tee -a "$LOG_FILE"
    echo "========================================" | tee -a "$LOG_FILE"

    # Run parser command for single PDF
    parser \
        --model "$MODEL" \
        --input "$pdf_file" \
        --output "$OUTPUT_DIR" \
        --max_num_seqs "$MAX_NUM_SEQS" \
        --gpu_memory_utilization "$GPU_MEM_UTIL" \
        2>&1 | tee -a "$LOG_FILE"

    # Check if parser succeeded
    if [ $? -eq 0 ]; then
        echo "✓ Successfully processed: $filename" | tee -a "$LOG_FILE"
    else
        echo "✗ Failed to process: $filename" | tee -a "$LOG_FILE"
    fi

    echo "Completed at: $(date)" | tee -a "$LOG_FILE"
done

echo "" | tee -a "$LOG_FILE"
echo "========================================" | tee -a "$LOG_FILE"
echo "All processing complete at $(date)" | tee -a "$LOG_FILE"
echo "Processed $total_files PDF files" | tee -a "$LOG_FILE"
echo "========================================" | tee -a "$LOG_FILE"

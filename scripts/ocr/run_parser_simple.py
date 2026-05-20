#!/usr/bin/env python3
import torch
from transformers import Qwen2_5_VLForConditionalGeneration, AutoProcessor
from qwen_vl_utils import process_vision_info
from pdf2image import convert_from_path, pdfinfo_from_path
from pathlib import Path
import os
import argparse
import logging
from tqdm import tqdm
from typing import List, Optional
import sys

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('ocr_processing.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

# OCR Prompt
CONVERSION_PROMPT = r"""You are an AI assistant specialized in converting PDF images to Markdown format. Please follow these instructions for the conversion:

1. Text Processing:
- Accurately recognize all text content in the PDF image without guessing or inferring.
- Convert the recognized text into Markdown format.
- Maintain the original document structure, including headings, paragraphs, lists, etc.

2. Mathematical Formula Processing:
- Convert all mathematical formulas to LaTeX format.
- Enclose inline formulas with \( \). For example: This is an inline formula \( E = mc^2 \)
- Enclose block formulas with \\[ \\]. For example: \[ \frac{-b \pm \sqrt{b^2 - 4ac}}{2a} \]

3. Table Processing:
- Convert tables to HTML format.
- Wrap the entire table with <table> and </table>.

4. Figure Handling:
- Ignore figures content in the PDF image. Do not attempt to describe or convert images.

5. Output Format:
- Ensure the output Markdown document has a clear structure with appropriate line breaks between elements.
- For complex layouts, try to maintain the original document's structure and format as closely as possible.

Please strictly follow these guidelines to ensure accuracy and consistency in the conversion. Your task is to accurately convert the content of the PDF image into Markdown format without adding any extra explanations or comments."""


def get_device() -> str:
    """Auto-detect available device (CUDA, MPS, or CPU)."""
    if torch.cuda.is_available():
        device = "cuda"
        logger.info(f"Using CUDA device: {torch.cuda.get_device_name(0)}")
    elif torch.backends.mps.is_available():
        device = "mps"
        logger.info("Using Apple MPS device")
    else:
        device = "cpu"
        logger.warning("No GPU detected, using CPU (this will be slow)")
    return device


def get_processed_pages(output_path: Path, pdf_name: str) -> set:
    """Get set of already processed page numbers."""
    processed = set()
    if output_path.exists():
        for file in output_path.glob(f"{pdf_name}page_*.md"):
            try:
                # Extract page number from filename like "pdfnamepage_42.md"
                page_num = int(file.stem.replace(f"{pdf_name}page_", ""))
                processed.add(page_num)
            except (ValueError, IndexError):
                logger.warning(f"Could not parse page number from: {file.name}")
    return processed


def count_pdf_pages(pdf_path: str) -> Optional[int]:
    """Count pages in PDF using pdf2image. Returns None if fails."""
    try:
        info = pdfinfo_from_path(pdf_path)
        return info.get("Pages")
    except Exception as e:
        logger.debug(f"Could not get page count: {e}")
        return None


def process_pdf(
    pdf_path: str,
    output_dir: str,
    model,
    processor,
    device: str,
    max_new_tokens: int,
    dpi: int = 200
) -> bool:
    """Process a single PDF file. Returns True if successful."""
    pdf_name = Path(pdf_path).stem
    output_path = Path(output_dir) / pdf_name
    output_path.mkdir(parents=True, exist_ok=True)

    # Check for already processed pages
    processed_pages = get_processed_pages(output_path, pdf_name)
    expected_pages = count_pdf_pages(pdf_path)

    if expected_pages and len(processed_pages) == expected_pages:
        logger.info(f"Skipping {pdf_name}: all {expected_pages} pages already processed")
        return True
    elif processed_pages:
        logger.info(f"Resuming {pdf_name}: {len(processed_pages)}/{expected_pages or '?'} pages done")

    try:
        logger.info(f"Converting PDF to images (DPI={dpi}): {pdf_path}")
        images = convert_from_path(pdf_path, dpi=dpi)
        total_pages = len(images)
        logger.info(f"Converted {total_pages} pages")

        success_count = 0
        error_count = 0

        # Process each page
        for idx in tqdm(range(1, total_pages + 1), desc=f"Processing {pdf_name}"):
            # Skip if already processed
            if idx in processed_pages:
                success_count += 1
                continue

            output_file = output_path / f"{pdf_name}page_{idx}.md"

            try:
                img = images[idx - 1]  # 0-indexed list, 1-indexed page numbers

                messages = [
                    {
                        "role": "user",
                        "content": [
                            {"type": "image", "image": img},
                            {"type": "text", "text": CONVERSION_PROMPT},
                        ],
                    }
                ]

                text = processor.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True
                )
                image_inputs, video_inputs = process_vision_info(messages)
                inputs = processor(
                    text=[text],
                    images=image_inputs,
                    videos=video_inputs,
                    padding=True,
                    return_tensors="pt",
                )
                inputs = inputs.to(device)

                generated_ids = model.generate(**inputs, max_new_tokens=max_new_tokens)
                generated_ids_trimmed = [
                    out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
                ]
                output_text = processor.batch_decode(
                    generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
                )[0]

                # Save to file
                with open(output_file, "w", encoding="utf-8") as f:
                    f.write(output_text)

                success_count += 1

            except Exception as e:
                error_count += 1
                logger.error(f"Failed to process page {idx} of {pdf_name}: {e}")
                # Continue processing other pages
                continue

        if error_count == 0:
            logger.info(f"✅ Completed {pdf_name}: {success_count}/{total_pages} pages saved to {output_path}")
            return True
        else:
            logger.warning(f"⚠️  Completed {pdf_name} with errors: {success_count} succeeded, {error_count} failed")
            return False

    except Exception as e:
        logger.error(f"Failed to process PDF {pdf_name}: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Process PDFs to Markdown with OCR")
    parser.add_argument("--model", type=str, default="infly/Infinity-Parser-7B", help="Model path")
    parser.add_argument("--input", type=str, required=True, help="Input PDF file or directory")
    parser.add_argument("--output", type=str, default="output_folders", help="Output directory")
    parser.add_argument("--min_pixels", type=int, default=256 * 28 * 28, help="Minimum pixels for image processing")
    parser.add_argument("--max_pixels", type=int, default=2304 * 28 * 28, help="Maximum pixels for image processing")
    parser.add_argument("--max_new_tokens", type=int, default=4096, help="Maximum tokens to generate")
    parser.add_argument("--dpi", type=int, default=200, help="DPI for PDF to image conversion")
    parser.add_argument("--device", type=str, default="auto", help="Device to use (auto/cuda/mps/cpu)")
    args = parser.parse_args()

    # Determine device
    if args.device == "auto":
        device = get_device()
    else:
        device = args.device
        logger.info(f"Using specified device: {device}")

    # Load model and processor
    try:
        logger.info("Loading model and processor...")
        model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            args.model,
            torch_dtype=torch.bfloat16,
            device_map=device if device != "cpu" else "auto",
        )
        processor = AutoProcessor.from_pretrained(
            args.model,
            min_pixels=args.min_pixels,
            max_pixels=args.max_pixels
        )
        logger.info("Model and processor loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load model: {e}")
        sys.exit(1)

    # Collect PDF files
    pdf_files = []
    input_path = args.input

    if os.path.isfile(input_path) and input_path.lower().endswith('.pdf'):
        pdf_files.append(input_path)
    elif os.path.isdir(input_path):
        for filename in sorted(os.listdir(input_path)):
            if filename.lower().endswith('.pdf'):
                pdf_files.append(os.path.join(input_path, filename))
    else:
        logger.error(f"Input must be a PDF file or directory: {input_path}")
        sys.exit(1)

    logger.info(f"Found {len(pdf_files)} PDF file(s) to process")

    # Process each PDF file
    success_count = 0
    error_count = 0

    for pdf_idx, pdf_path in enumerate(pdf_files, 1):
        logger.info(f"\n{'='*60}")
        logger.info(f"Processing PDF {pdf_idx}/{len(pdf_files)}: {Path(pdf_path).name}")
        logger.info(f"{'='*60}")

        if process_pdf(
            pdf_path=pdf_path,
            output_dir=args.output,
            model=model,
            processor=processor,
            device=device,
            max_new_tokens=args.max_new_tokens,
            dpi=args.dpi
        ):
            success_count += 1
        else:
            error_count += 1

    # Summary
    logger.info(f"\n{'='*60}")
    logger.info(f"Processing complete!")
    logger.info(f"✅ Success: {success_count}/{len(pdf_files)} PDFs")
    if error_count > 0:
        logger.warning(f"Errors: {error_count}/{len(pdf_files)} PDFs")
    logger.info(f"Output directory: {args.output}")
    logger.info(f"{'='*60}")

    sys.exit(0 if error_count == 0 else 1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
import torch
from transformers import Qwen2_5_VLForConditionalGeneration, AutoProcessor
from qwen_vl_utils import process_vision_info
from pdf2image import convert_from_path
from pathlib import Path
import os
import argparse
from tqdm import tqdm

parser = argparse.ArgumentParser(description="Process PDFs to Markdown")
parser.add_argument("--model", type=str, default="infly/Infinity-Parser-7B", help="Model path")
parser.add_argument("--input", type=str, required=True, help="Input PDF file or directory")
parser.add_argument("--output", type=str, default="output_folders", help="Output directory")
parser.add_argument("--min_pixels", type=int, default=256 * 28 * 28, help="min_pixels")
parser.add_argument("--max_pixels", type=int, default=2304 * 28 * 28, help="max_pixels")
parser.add_argument("--max_new_tokens", type=int, default=4096, help="max_new_tokens")
args = parser.parse_args()

model_path = args.model
input_path = args.input
output_dir = args.output

prompt = """You are an AI assistant specialized in converting PDF images to Markdown format. Please follow these instructions for the conversion:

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

print("Loading model and processor...")
model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
    model_path,
    torch_dtype=torch.bfloat16,
    device_map="auto",
)

processor = AutoProcessor.from_pretrained(model_path, min_pixels=args.min_pixels, max_pixels=args.max_pixels)

# Collect PDF files
pdf_files = []
if os.path.isfile(input_path) and input_path.lower().endswith('.pdf'):
    pdf_files.append(input_path)
elif os.path.isdir(input_path):
    for filename in sorted(os.listdir(input_path)):
        if filename.lower().endswith('.pdf'):
            pdf_files.append(os.path.join(input_path, filename))
else:
    raise ValueError(f"Input must be a PDF file or directory: {input_path}")

print(f"Found {len(pdf_files)} PDF file(s) to process")

# Process each PDF file
for pdf_idx, pdf_path in enumerate(pdf_files, 1):
    print(f"\n{'='*60}")
    print(f"Processing PDF {pdf_idx}/{len(pdf_files)}: {Path(pdf_path).name}")
    print(f"{'='*60}")

    print(f"Converting PDF to images: {pdf_path}")
    images = convert_from_path(pdf_path, dpi=200)
    print(f"Converted {len(images)} pages")

    # Create output directory
    pdf_name = Path(pdf_path).stem
    output_path = Path(output_dir) / pdf_name
    output_path.mkdir(parents=True, exist_ok=True)

    # Process each page
    for idx, img in enumerate(tqdm(images, desc=f"Processing {pdf_name}"), 1):
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": img},
                    {"type": "text", "text": prompt},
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
        inputs = inputs.to("cuda")

        generated_ids = model.generate(**inputs, max_new_tokens=args.max_new_tokens)
        generated_ids_trimmed = [
            out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
        ]
        output_text = processor.batch_decode(
            generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )[0]

        # Save to file
        output_file = output_path / f"{pdf_name}page_{idx}.md"

        with open(output_file, "w", encoding="utf-8") as f:
            f.write(output_text)

    print(f"✅ Completed {pdf_name}: {len(images)} pages saved to {output_path}")

print(f"\n✅ Done! Processed {len(pdf_files)} PDF file(s). All outputs saved to {output_dir}")

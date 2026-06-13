from __future__ import annotations

import argparse
from pathlib import Path

from slide_text_extractor import extract_all_from_folder, format_results


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract embedded text from every PDF in a slides folder."
    )
    parser.add_argument(
        "--input",
        default="slides",
        help="Folder containing slideshow PDFs. Defaults to ./slides.",
    )
    parser.add_argument(
        "--output",
        default="extracted_text",
        help="Folder where .txt files will be written. Defaults to ./extracted_text.",
    )
    parser.add_argument(
        "--ocr",
        action="store_true",
        help="Also run OCR for scanned/image-only slides if tesseract is installed.",
    )
    args = parser.parse_args()

    input_dir = Path(args.input)
    output_dir = Path(args.output)
    results = extract_all_from_folder(input_dir, output_dir, include_ocr=args.ocr)

    if not results:
        print(f"No PDF files found in {input_dir.resolve()}")
        return 1

    print(format_results(results))
    print(f"\nWrote {len(results)} text file(s) to {output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


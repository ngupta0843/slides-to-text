from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
from typing import Iterable

import fitz


SUPPORTED_EXTENSIONS = {".pdf"}


@dataclass(frozen=True)
class ExtractionResult:
    source_pdf: Path
    output_file: Path
    title: str
    page_count: int
    char_count: int
    warning: str | None = None


def sanitize_filename(value: str, fallback: str = "untitled") -> str:
    cleaned = re.sub(r"\s+", " ", value).strip()
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", cleaned)
    cleaned = cleaned.strip(". ")
    cleaned = re.sub(r"\s+", "_", cleaned)
    return cleaned[:120] or fallback


def iter_pdf_files(input_dir: Path) -> list[Path]:
    if not input_dir.exists():
        return []
    return sorted(
        path
        for path in input_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def extract_all_from_folder(
    input_dir: Path,
    output_dir: Path,
    *,
    include_ocr: bool = False,
) -> list[ExtractionResult]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[ExtractionResult] = []
    used_names: set[str] = set()

    for pdf_path in iter_pdf_files(input_dir):
        result = extract_pdf(
            pdf_path,
            output_dir,
            include_ocr=include_ocr,
            used_output_names=used_names,
        )
        results.append(result)

    return results


def extract_pdf(
    pdf_path: Path,
    output_dir: Path,
    *,
    include_ocr: bool = False,
    used_output_names: set[str] | None = None,
) -> ExtractionResult:
    output_dir.mkdir(parents=True, exist_ok=True)
    used_output_names = used_output_names if used_output_names is not None else set()

    with fitz.open(pdf_path) as doc:
        page_count = doc.page_count
        title = infer_title(doc, pdf_path.stem)
        base_name = sanitize_filename(title, sanitize_filename(pdf_path.stem))
        output_name = unique_output_name(base_name, used_output_names)
        output_file = output_dir / f"{output_name}.txt"

        ocr_warning = None
        if include_ocr and not ocr_available():
            ocr_warning = (
                "OCR was requested, but tesseract is not installed. "
                "Only embedded PDF text was extracted."
            )
            include_ocr = False

        parts = [
            f"Title: {title}",
            f"Source PDF: {pdf_path.name}",
            f"Pages: {page_count}",
            "",
        ]

        total_chars = 0
        for page_index, page in enumerate(doc, start=1):
            text = page.get_text("text", sort=True).strip()
            if include_ocr:
                ocr_text = extract_ocr_text(page).strip()
                text = merge_text_blocks(text, ocr_text)

            total_chars += len(text)
            parts.extend(
                [
                    f"===== Slide {page_index} =====",
                    text if text else "[No embedded text found on this slide.]",
                    "",
                ]
            )

        output_file.write_text("\n".join(parts).rstrip() + "\n", encoding="utf-8")

    return ExtractionResult(
        source_pdf=pdf_path,
        output_file=output_file,
        title=title,
        page_count=page_count,
        char_count=total_chars,
        warning=ocr_warning,
    )


def infer_title(doc: fitz.Document, fallback: str) -> str:
    if doc.page_count == 0:
        return fallback

    page = doc[0]
    title_from_metadata = (doc.metadata or {}).get("title", "").strip()
    if title_from_metadata:
        return title_from_metadata

    lines = extract_first_page_lines(page)
    if not lines:
        text = page.get_text("text", sort=True).strip()
        first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
        return first_line or fallback

    page_height = max(page.rect.height, 1)
    candidates = []
    for line in lines:
        text = str(line["text"])
        if not text or len(text) > 160:
            continue
        top_bias = max(0, 1 - (line["y0"] / page_height))
        size_score = line["size"] * 2
        candidates.append((size_score + top_bias, line["y0"], text))

    if not candidates:
        return lines[0]["text"] or fallback

    _, _, title = sorted(candidates, key=lambda item: (-item[0], item[1]))[0]
    return title


def extract_first_page_lines(page: fitz.Page) -> list[dict[str, float | str]]:
    data = page.get_text("dict", sort=True)
    lines: list[dict[str, float | str]] = []

    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = " ".join(span.get("text", "").strip() for span in spans).strip()
            text = re.sub(r"\s+", " ", text)
            if not text:
                continue
            bbox = line.get("bbox", [0, 0, 0, 0])
            max_size = max((float(span.get("size", 0)) for span in spans), default=0)
            lines.append({"text": text, "size": max_size, "y0": float(bbox[1])})

    return lines


def unique_output_name(base_name: str, used_names: set[str]) -> str:
    candidate = base_name
    counter = 2
    while candidate.lower() in used_names:
        candidate = f"{base_name}_{counter}"
        counter += 1
    used_names.add(candidate.lower())
    return candidate


def merge_text_blocks(embedded_text: str, ocr_text: str) -> str:
    if not ocr_text:
        return embedded_text
    if not embedded_text:
        return ocr_text
    if normalize_text(ocr_text) in normalize_text(embedded_text):
        return embedded_text
    return f"{embedded_text}\n\n[OCR text]\n{ocr_text}"


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().lower()


def ocr_available() -> bool:
    return shutil.which("tesseract") is not None


def extract_ocr_text(page: fitz.Page) -> str:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return ""

    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    image = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)
    return pytesseract.image_to_string(image)


def format_results(results: Iterable[ExtractionResult]) -> str:
    lines = []
    for result in results:
        lines.append(
            f"{result.source_pdf.name} -> {result.output_file.name} "
            f"({result.page_count} pages, {result.char_count} chars)"
        )
        if result.warning:
            lines.append(f"  warning: {result.warning}")
    return "\n".join(lines)

# Slide Text Extractor

Extract embedded text from slideshow PDFs and write one `.txt` file per deck. Output files are named from the first slide title when the title can be detected.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Batch mode

Put PDFs in a folder named `slides`, then run:

```bash
python batch_extract.py
```

Text files are written to `extracted_text/`.

You can choose other folders:

```bash
python batch_extract.py --input path/to/slides --output path/to/text
```

## Web app

Run:

```bash
python app.py
```

Open `http://127.0.0.1:5000`, then upload PDFs or select a folder that contains PDFs.

## OCR note

By default, the extractor reads real text embedded in PDFs. If a slideshow is a scan or image-only export, install Tesseract and the optional Python OCR packages, then pass `--ocr` in batch mode or enable OCR in the web form.

```bash
brew install tesseract
python -m pip install pytesseract pillow
python batch_extract.py --ocr
```


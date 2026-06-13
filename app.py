from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
import zipfile

from flask import Flask, render_template, request, send_file
from werkzeug.utils import secure_filename

from slide_text_extractor import extract_all_from_folder


BASE_DIR = Path(__file__).resolve().parent
UPLOAD_ROOT = BASE_DIR / "uploads"
OUTPUT_ROOT = BASE_DIR / "extracted_text"
UPLOAD_ROOT.mkdir(exist_ok=True)
OUTPUT_ROOT.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024


@app.get("/")
def index():
    return render_template("index.html", results=None)


@app.post("/extract")
def extract():
    uploaded_files = request.files.getlist("pdfs")
    include_ocr = request.form.get("ocr") == "on"

    if not uploaded_files or all(not file.filename for file in uploaded_files):
        return render_template(
            "index.html",
            results=[],
            error="Upload one or more PDF files, or select a folder that contains PDFs.",
        )

    run_dir = Path(tempfile.mkdtemp(prefix="slides_", dir=UPLOAD_ROOT))
    input_dir = run_dir / "slides"
    output_dir = run_dir / "extracted_text"
    input_dir.mkdir(parents=True, exist_ok=True)

    saved_count = 0
    for uploaded_file in uploaded_files:
        if not uploaded_file.filename:
            continue
        filename = secure_filename(Path(uploaded_file.filename).name)
        if Path(filename).suffix.lower() != ".pdf":
            continue
        target = input_dir / filename
        uploaded_file.save(target)
        saved_count += 1

    if saved_count == 0:
        shutil.rmtree(run_dir, ignore_errors=True)
        return render_template(
            "index.html",
            results=[],
            error="No PDFs were found in that upload.",
        )

    results = extract_all_from_folder(input_dir, output_dir, include_ocr=include_ocr)
    zip_path = make_zip(output_dir, run_dir / "extracted_text.zip")

    return render_template(
        "index.html",
        results=results,
        zip_name=zip_path.name,
        zip_path=zip_path.relative_to(BASE_DIR).as_posix(),
        error=None,
    )


@app.get("/download/<path:relative_zip_path>")
def download(relative_zip_path: str):
    zip_path = (BASE_DIR / relative_zip_path).resolve()
    if not zip_path.is_file() or BASE_DIR not in zip_path.parents:
        return "File not found", 404
    return send_file(zip_path, as_attachment=True, download_name="extracted_text.zip")


def make_zip(source_dir: Path, zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source_dir.glob("*.txt")):
            archive.write(path, arcname=path.name)
    return zip_path


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

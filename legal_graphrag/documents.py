"""Turn an uploaded file into text, and make exports safe to open."""
import csv
import io

MAX_CHARS = 1_000_000


def extract(name, data):
    if data.startswith(b"%PDF"):
        from pypdf import PdfReader
        try:
            text = "\n\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        except Exception as e:
            raise ValueError(f"{name}: could not read this PDF.") from e
    else:
        text = data.decode("utf-8", "replace")
    text = text.replace("\r\n", "\n").replace("\x00", "")
    if len(text.strip()) < 100:
        raise ValueError(f"{name}: no readable text. Scanned PDFs need OCR first.")
    if len(text) > MAX_CHARS:
        raise ValueError(f"{name}: too long (over {MAX_CHARS:,} characters).")
    return text


def to_csv(rows):
    """CSV text. Cells that a spreadsheet would run as a formula are prefixed with a quote mark."""
    if not rows:
        return ""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:
        writer.writerow({k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v
                         for k, v in row.items()})
    return out.getvalue()

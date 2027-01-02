"""Turn an uploaded file into text, and make exports safe to open."""
import csv
import io
import zipfile

MAX_CHARS = 1_000_000


def word_text(data):
    """All paragraphs, table cells included. Tracked insertions are kept and tracked deletions dropped."""
    from docx import Document
    from docx.oxml.ns import qn

    if sum(i.file_size for i in zipfile.ZipFile(io.BytesIO(data)).infolist()) > 50 * MAX_CHARS:
        raise ValueError("too large when unpacked")
    marks = {qn("w:tab"): "\t", qn("w:br"): "\n"}
    return "\n\n".join("".join((n.text or "") if n.tag == qn("w:t") else marks.get(n.tag, "") for n in p.iter())
                       for p in Document(io.BytesIO(data)).element.body.iter(qn("w:p")))


def extract(name, data):
    if data.startswith(b"%PDF"):
        from pypdf import PdfReader
        try:
            text = "\n\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        except Exception as e:
            raise ValueError(f"{name}: could not read this PDF.") from e
    elif name.lower().endswith(".docx"):
        try:
            text = word_text(data)
        except Exception as e:
            raise ValueError(f"{name}: could not read this Word file.") from e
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

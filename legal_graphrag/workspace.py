"""Work across contracts: review tables, comparison, redlines and the due diligence report. No model is used."""
import difflib
import html
import io
import re

from . import clauses, graph

# preset question sets for the review table
WORKFLOWS = {
    "Due diligence": ["Assignment: can a party assign, including on a change of control?",
                      "Termination: when can a party terminate, and on what notice?",
                      "Liability: is it limited or capped?", "Intellectual property: who has right, title and ownership?"],
    "Commercial terms": ["What fees or royalties shall be paid?", "When is payment due?",
                         "What is the term, and does it renew?", "What written notice is required?"],
    "Disputes": ["Which governing law applies?", "Which courts or arbitration resolve a dispute?",
                 "Who shall indemnify whom?", "Which damages are excluded?"],
}
KEY_TERMS = {
    "Dates": r"\b(?:\d{1,2}(?:st|nd|rd|th)?\s+)?(?:January|February|March|April|May|June|July|August|September|October"
             r"|November|December)\s+(?:\d{1,2}(?:st|nd|rd|th)?,?\s+)?\d{4}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b",
    "Amounts": r"(?:US\$|\$|€|£|₹|\b(?:USD|EUR|GBP|INR)\s)\s?\d[\d,]*(?:\.\d+)?(?:\s(?:million|billion))?|\b\d+(?:\.\d+)?%",
    "Periods": r"\b(?:[a-z-]+\s+\(\d+\)|\d+)\s+(?:business\s+|calendar\s+)?(?:days?|months?|years?)\b",
}


def key_terms(text, limit=12):
    """{kind: distinct matches in order of appearance}. Pattern matching, so it misses other wordings."""
    return {kind: list(dict.fromkeys(" ".join(m.group().split()) for m in re.finditer(p, text, re.I)))[:limit]
            for kind, p in KEY_TERMS.items()}


def search(graphs, question, budget=8000):
    """[(contract name, passage index)] from every contract, sharing one character budget."""
    share = max(budget // max(len(graphs), 1), 800)
    return [(name, i) for name, g in graphs.items() for i, _ in graph.retrieve(g, question, share, follow_links=False)]


def top_passage(g, question):
    ranked = graph.rank(g, question)
    return " ".join(g.passage(ranked[0]).split()) if ranked else "No matching passage"


def diff(old, new):
    """[(old piece, new piece)] word by word; the two are equal where nothing changed."""
    a, b = (re.findall(r"\S+\s*|\s+", t) for t in (old, new))
    if len(a) + len(b) > 60_000:  # long documents are compared line by line to stay responsive
        a, b = old.splitlines(True), new.splitlines(True)
    return [("".join(a[i:j]), "".join(b[k:l]))
            for _, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()]


def add_edit(edits, span, wording):
    """Two clauses can flag the same passage, and additions share the end of the text: keep both wordings."""
    if span in edits:
        wording = edits[span] + "\n\n" + wording
    elif span[0] == span[1]:
        wording = "\n\n" + wording
    edits[span] = wording


def apply_edits(text, edits):
    """Redline pieces for {(start, end): replacement}. An empty span inserts. Overlapping edits are both kept."""
    pieces, at = [], 0
    for (start, end), new in sorted(edits.items()):
        start, end = max(start, at), max(end, at)
        pieces += [(text[at:start], text[at:start]), (text[start:end], new)]
        at = end
    return pieces + [(text[at:], text[at:])]


def redline_html(pieces):
    out = []
    for old, new in pieces:
        if old == new:
            out.append(html.escape(old))
        else:
            out.append((f"<del>{html.escape(old)}</del>" if old else "") + (f"<ins>{html.escape(new)}</ins>" if new else ""))
    return ("<style>.red{white-space:pre-wrap;line-height:1.65;overflow-wrap:anywhere}"
            ".red del{color:#c92a2a}.red ins{color:#1864ab}</style>"
            f'<div class="red">{"".join(out)}</div>')


def _clean(text):
    return re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", text)  # Word rejects the rest


def _save(doc):
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def redline_docx(pieces):
    """A Word file with tracked changes, so each edit can be accepted or rejected in Word."""
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    doc = Document()
    paragraph, change = doc.add_paragraph(), 0

    def add(text, tag=None):
        nonlocal paragraph, change
        for n, line in enumerate(_clean(text).split("\n")):
            if n:
                paragraph = doc.add_paragraph()
            if not line:
                continue
            run = OxmlElement("w:r")
            t = OxmlElement("w:delText" if tag == "w:del" else "w:t")
            t.set(qn("xml:space"), "preserve")
            t.text = line
            run.append(t)
            if tag:
                change += 1
                wrap = OxmlElement(tag)
                wrap.set(qn("w:id"), str(change))
                wrap.set(qn("w:author"), "Legal GraphRAG")
                wrap.append(run)
                run = wrap
            paragraph._p.append(run)

    for old, new in pieces:
        if old == new:
            add(old)
        else:
            add(old, "w:del")
            add(new, "w:ins")
    return _save(doc)


def text_docx(title, text):
    from docx import Document

    doc = Document()
    doc.add_heading(_clean(title), 0)
    for line in _clean(text).split("\n"):
        doc.add_paragraph(line)
    return _save(doc)


def report_docx(docs):
    """Due diligence report for {name: {"text", "findings", "decisions"}}."""
    from docx import Document

    doc = Document()
    doc.add_heading("Contract review report", 0)
    doc.add_paragraph("Automated first pass, not legal advice. Clause detection misses clauses and over-flags others. "
                      "A clause listed as not detected may still be in the contract.")
    for name, d in docs.items():
        doc.add_heading(_clean(name), 1)
        terms = key_terms(d["text"])
        for kind, values in terms.items():
            doc.add_paragraph(_clean(f"{kind}: {'; '.join(values) or 'none matched'}"))
        for f in d["findings"]:
            decision = d["decisions"].get(f["clause"], {"status": "Open", "note": ""})
            level = {"high": "High", "review": "Review", "unknown": "Not detected", "ok": "Detected"}[f["level"]]
            doc.add_heading(f"{f['clause']}: {level} ({decision['status']})", 2)
            for line in (f["note"], decision["note"] and f"Reviewer note: {decision['note']}"):
                if line:
                    doc.add_paragraph(_clean(line))
            for a, b in f["spans"][:3]:
                doc.add_paragraph(_clean(" ".join(d["text"][a:b].split())), style="Quote")
            if len(f["spans"]) > 3:
                doc.add_paragraph(f"{len(f['spans']) - 3} more passages are shown in the app.")
    missing = [c for c in clauses.RULES if docs and all(not f["spans"] for d in docs.values()
                                                       for f in d["findings"] if f["clause"] == c)]
    if missing:
        doc.add_heading("Not detected in any contract", 1)
        doc.add_paragraph(", ".join(missing))
    return _save(doc)

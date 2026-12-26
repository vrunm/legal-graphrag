"""Clause finder: one TF-IDF + logistic regression classifier per clause type, trained on CUAD."""
import json
import re
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "models" / "clauses.joblib"
RULES = json.loads((ROOT / "playbook.json").read_text())
LEVELS = ["high", "review", "unknown", "ok"]
MAX_CHARS = 700


def segments(text):
    """(start, end) offsets of paragraph-or-sentence sized pieces of text."""
    out = []
    for para in re.finditer(r"(?:[^\n]|\n(?![ \t]*\n))+", text):
        start, end = para.span()
        cuts = [start]
        last = start
        for m in re.finditer(r"(?<=[.;:])\s+(?=[A-Z(\d\"“])", para.group()):
            pos = start + m.end()
            if pos - cuts[-1] > MAX_CHARS and last > cuts[-1]:
                cuts.append(last)
            last = pos
        if end - cuts[-1] > MAX_CHARS and last > cuts[-1]:
            cuts.append(last)
        for a, b in zip(cuts, cuts[1:] + [end]):
            piece = text[a:b]
            a += len(piece) - len(piece.lstrip())
            b -= len(piece) - len(piece.rstrip())
            if b - a > 15:
                out.append((a, b))
    return out


def load_model(path=MODEL):
    # joblib files can run code when loaded: only load one built by train.py
    return joblib.load(path)


def find(text, bundle):
    """{clause: [(start, end)]} for the pieces of text above each clause's threshold."""
    vec, models = bundle
    spans = segments(text)
    if not spans:
        return {c: [] for c in models}
    X = vec.transform([text[a:b] for a, b in spans])
    out = {}
    for cat, (clf, threshold) in models.items():
        probs = clf.predict_proba(X)[:, 1]
        out[cat] = [span for span, p in zip(spans, probs) if p >= threshold]
    return out


def level_for(rule, found):
    """Green only when a protective clause was detected; a missed clause must never look safe."""
    if found == (rule["when"] == "found"):
        return rule["level"]
    return "ok" if found else "unknown"


def review(text, bundle):
    findings = []
    for cat, spans in find(text, bundle).items():
        rule = RULES[cat]
        level = level_for(rule, bool(spans))
        note = rule["note"] if level == rule["level"] else ""
        findings.append({"clause": cat, "level": level, "note": note, "spans": spans})
    return sorted(findings, key=lambda f: LEVELS.index(f["level"]))


# --- training and scoring ---------------------------------------------------

def load_cuad(path):
    """One (text, {clause: [(start, end)]}) per contract in a CUAD SQuAD-format file."""
    docs = []
    for doc in json.loads(Path(path).read_text())["data"]:
        para = doc["paragraphs"][0]
        gold = {c: [] for c in RULES}
        for qa in para["qas"]:
            cat = re.sub(r"_\d+$", "", qa["id"].split("__")[1])
            if cat in gold:
                gold[cat] += [(a["answer_start"], a["answer_start"] + len(a["text"])) for a in qa["answers"]]
        docs.append((para["context"], gold))
    return docs


def overlaps(a, b):
    return a[0] < b[1] and b[0] < a[1]


def train(docs):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold

    def classifier():
        return LogisticRegression(C=4, max_iter=2000, solver="liblinear")

    def best_threshold(y, p):
        def f1(t):
            hit = p >= t
            return 2 * (hit & (y == 1)).sum() / max(hit.sum() + y.sum(), 1)
        return float(max(np.arange(0.05, 0.9, 0.025), key=f1))

    spans = [segments(t) for t, _ in docs]
    texts = [t[a:b] for (t, _), s in zip(docs, spans) for a, b in s]
    groups = np.repeat(np.arange(len(docs)), [len(s) for s in spans])
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=60000, sublinear_tf=True)
    X = vec.fit_transform(texts)
    models = {}
    for cat in RULES:
        y = np.array([any(overlaps(seg, g) for g in gold[cat]) for (_, gold), s in zip(docs, spans) for seg in s], int)
        # threshold comes from out-of-fold predictions on training contracts only
        oof = np.zeros(len(y))
        for tr, va in GroupKFold(3).split(X, y, groups):
            oof[va] = classifier().fit(X[tr], y[tr]).predict_proba(X[va])[:, 1]
        models[cat] = (classifier().fit(X, y), best_threshold(y, oof))
    return vec, models


def scores(docs, bundle):
    """One row of test metrics per clause."""
    preds = [find(text, bundle) for text, _ in docs]
    rows = []
    for cat in RULES:
        gold_n = gold_hit = pred_n = pred_hit = tp = fp = fn = 0
        for (_, gold), pred in zip(docs, preds):
            g, p = gold[cat], pred[cat]
            gold_n += len(g)
            gold_hit += sum(any(overlaps(x, s) for s in p) for x in g)
            pred_n += len(p)
            pred_hit += sum(any(overlaps(s, x) for x in g) for s in p)
            tp += bool(g and p)
            fp += bool(p and not g)
            fn += bool(g and not p)
        pct = lambda a, b: round(100 * a / max(b, 1))
        rows.append({"clause": cat, "contracts": tp + fn, "span_recall": pct(gold_hit, gold_n),
                     "precision": pct(pred_hit, pred_n), "presence_precision": pct(tp, tp + fp),
                     "presence_recall": pct(tp, tp + fn)})
    return rows

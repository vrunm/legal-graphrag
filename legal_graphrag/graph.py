"""Contract graph: sections, cross-references and defined terms, built with text rules (no model).

Retrieval starts from a TF-IDF search and then follows links, inside a fixed character budget so it can be
compared fairly with plain search.
"""
import re
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer

from .clauses import segments

# A heading starts a line, follows the end of a sentence, or follows a wide gap (flattened contracts).
HEADING = re.compile(
    r"(?:^|\n|(?<=[.;:])[ \t]+|[ \t]{3,})[ \t]*"
    r"(?:(?:ARTICLE|Article|SECTION|Section)[ \t]+(?P<named>\d{1,2}(?:\.\d{1,2}){0,3})\.?"
    r"|(?P<dotted>\d{1,2}(?:\.\d{1,2}){1,3})\.?"
    r"|(?P<bare>\d{1,2})\.)"
    r"(?=[ \t]+[A-Z(\"“])")
REFERENCE = re.compile(
    r"\b(?:sections?|clauses?|articles?|paragraphs?)\s+(\d+(?:\.\d+)*(?:\s*(?:,|and|or|&)\s*\d+(?:\.\d+)*)*)", re.I)
EXTERNAL = re.compile(r"(?:\s*\([^()]{1,40}\))*\s+of\s+(?:the\s+|that\s+|an?\s+)?(?!(?:this|the|that|such)\b)(?:[A-Z][\w’'-]*\s+){1,5}(?:Agreement|Act|Code|Regulation)\b"
                      r"|(?:\([a-z0-9]+\))*\s+of\s+the\s+(?:Act|Code)\b")
DEFINED = re.compile(
    r"[\"“](?P<a>[A-Z][^\"“”\n]{1,50}?)[\"”]\s*(?:shall\s+)?(?:mean|means|refers?\s+to|has\s+the\s+meaning)\b"
    r"|\((?:the|each,?\s+an?|an?|hereinafter[^()\"“]{0,30}?)?\s*[\"“](?P<b>[A-Z][^\"“”\n]{1,50}?)[\"”]\)")
COMMON_TERM = 0.3  # a term used in more passages than this links everything, so it is not followed


@dataclass
class Graph:
    text: str
    passages: list      # [(start, end)]
    section_of: list    # section number or None, per passage
    sections: dict      # number -> [passage index]
    refs: list          # [(passage index, number, "resolved" | "unresolved" | "external")]
    definitions: dict   # term -> passage index that defines it
    uses: list          # [set of terms] per passage

    def passage(self, i):
        a, b = self.passages[i]
        return self.text[a:b]


def headings(text):
    """{number: offset}. A number seen twice (e.g. table of contents) keeps the occurrence with most text."""
    found = []
    for m in HEADING.finditer(text):
        group = m.lastgroup
        found.append((m.group(group), m.start(group)))
    best = {}
    for i, (number, start) in enumerate(found):
        length = (found[i + 1][1] if i + 1 < len(found) else len(text)) - start
        if number not in best or length > best[number][1]:
            best[number] = (start, length)
    return {n: s for n, (s, _) in best.items()}


def build(text):
    heads = headings(text)
    starts = sorted((s, n) for n, s in heads.items())
    passages, section_of = [], []
    for a, b in segments(text):
        cuts = [a] + [s for s, _ in starts if a < s < b] + [b]
        for x, y in zip(cuts, cuts[1:]):
            y = x + len(text[x:y].rstrip())
            if y - x > 15:
                before = [n for s, n in starts if s <= x + 8]
                passages.append((x, y))
                section_of.append(before[-1] if before else None)
    sections = {}
    for i, number in enumerate(section_of):
        if number:
            sections.setdefault(number, []).append(i)

    for number, members in list(sections.items()):
        parts = number.split(".")
        for depth in range(1, len(parts)):
            parent = ".".join(parts[:depth])
            if parent not in heads:  # "Section 10" when only 10.1 and 10.2 have headings
                sections.setdefault(parent, []).extend(members)

    refs, definitions = [], {}
    for i, (a, b) in enumerate(passages):
        piece = text[a:b]
        for m in REFERENCE.finditer(piece):
            external = bool(EXTERNAL.match(piece, m.end()))
            for number in re.findall(r"\d+(?:\.\d+)*", m.group(1)):
                if a + m.start() == heads.get(number) or number == section_of[i]:
                    continue
                status = "external" if external else "resolved" if number in sections else "unresolved"
                refs.append((i, number, status))
        for m in DEFINED.finditer(piece):
            definitions.setdefault(m.group("a") or m.group("b"), i)

    uses = [set() for _ in passages]
    for term, home in definitions.items():
        pattern = re.compile(rf"\b{re.escape(term)}\b")
        users = [i for i, (a, b) in enumerate(passages) if i != home and pattern.search(text, a, b)]
        if len(users) <= COMMON_TERM * len(passages):
            for i in users:
                uses[i].add(term)
    return Graph(text, passages, section_of, sections, refs, definitions, uses)


def rank(graph, question):
    """Passage indexes that share words with the question, best first."""
    if not graph.passages:
        return []
    vec = TfidfVectorizer(sublinear_tf=True, stop_words="english")
    try:
        X = vec.fit_transform([graph.passage(i) for i in range(len(graph.passages))])
    except ValueError:  # no usable words at all
        return []
    sims = (X @ vec.transform([question]).T).toarray().ravel()
    return [int(i) for i in sims.argsort()[::-1] if sims[i] > 0]


def name(graph, i):
    number = graph.section_of[i]
    return f"Section {number}" if number else f"passage {i + 1}"


def neighbours(graph, i):
    """[(passage index, why)] directly linked from passage i."""
    out = []
    for source, number, status in graph.refs:
        if source == i and status == "resolved":
            out += [(j, f"Section {number}, referenced by {name(graph, i)}") for j in graph.sections[number][:2]]
    for term in sorted(graph.uses[i])[:3]:
        out.append((graph.definitions[term], f"defines “{term}”, used in {name(graph, i)}"))
    return out


def retrieve(graph, question, budget=5000, follow_links=True):
    """[(passage index, why)] whose total length fits in budget characters."""
    chosen, used = {}, 0
    for seed in rank(graph, question):
        queue = [(seed, "found by search")]
        for i, why in queue:
            length = graph.passages[i][1] - graph.passages[i][0]
            if i not in chosen and used + length <= budget:
                chosen[i] = why
                used += length
            # follow links only from a search hit that is actually shown
            if i == seed and len(queue) == 1 and follow_links and seed in chosen:
                queue += neighbours(graph, seed)
        if budget - used < 100:
            break
    return list(chosen.items())


def to_dot(graph, i):
    """Graphviz source for the links into and out of one passage."""
    def q(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    centre = name(graph, i)
    edges = set()
    for source, number, status in graph.refs:
        if source == i:
            edges.add((centre, f"Section {number}" + ("" if status == "resolved" else f" ({status})"), "refers to"))
        elif status == "resolved" and i in graph.sections[number]:
            edges.add((name(graph, source), centre, "refers to"))
    for term in graph.uses[i]:
        edges.add((centre, f"“{term}”", "uses term"))
        edges.add((f"“{term}”", name(graph, graph.definitions[term]), "defined in"))
    for term, home in graph.definitions.items():
        if home == i:
            edges.add((f"“{term}”", centre, "defined in"))
    lines = ["digraph {", "rankdir=LR;", 'node [shape=box, style=rounded, fontname="sans-serif"];',
             'edge [fontname="sans-serif", fontsize=10];', f"{q(centre)} [style=\"rounded,filled\", fillcolor=\"#dbe4ff\"];"]
    lines += [f"{q(a)} -> {q(b)} [label={q(label)}];" for a, b, label in sorted(edges)]
    return "\n".join(lines + ["}"]), len(edges)

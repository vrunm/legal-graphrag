"""Legal GraphRAG: contract review, comparison and graph-based retrieval."""
import html
import json
import os

import streamlit as st

from legal_graphrag import clauses, documents, graph, llm

st.set_page_config(page_title="Legal GraphRAG", page_icon="⚖️", layout="wide")

SAMPLES = clauses.ROOT / "samples"
TITLE = {c: c.replace("Ip ", "IP ") for c in clauses.RULES}
METRICS = {"clause": "Clause", "contracts": "Contracts with it", "span_recall": "Span recall %",
           "precision": "Precision %", "presence_precision": "Presence precision %",
           "presence_recall": "Presence recall %"}
LABEL = {"high": "🔴 High", "review": "🟡 Review", "unknown": "⚪ Not detected", "ok": "🟢 Detected"}
MARK_CSS = ("<style>.doc{white-space:pre-wrap;line-height:1.65;font-size:0.93rem;overflow-wrap:anywhere}"
            ".doc mark{background:rgba(255,212,59,.35);color:inherit}"
            ".doc mark.focus{background:rgba(255,146,43,.6)}</style>")


@st.cache_resource
def model():
    return clauses.load_model()


def add(name, text):
    # held in this browser session only: nothing is written to disk or shared between visitors
    st.session_state.docs[name] = {"text": text, "findings": clauses.review(text, model()),
                                   "graph": None, "decisions": {}}


def get_graph(doc):
    if doc["graph"] is None:
        doc["graph"] = graph.build(doc["text"])
    return doc["graph"]


def highlighted(text, spans, focus=None, window=None):
    """Escaped HTML of text (or of the slice in window) with spans marked."""
    lo, hi = window or (0, len(text))
    out, at = [], lo
    for a, b in sorted(set(spans)):
        a, b = max(a, at), min(b, hi)
        if a >= b:
            continue
        cls = ' class="focus"' if focus and a < focus[1] and focus[0] < b else ""
        out += [html.escape(text[at:a]), f"<mark{cls}>{html.escape(text[a:b])}</mark>"]
        at = b
    out.append(html.escape(text[at:hi]))
    return f'{MARK_CSS}<div class="doc">{"".join(out)}</div>'


def api_key_available():
    if os.environ.get("ANTHROPIC_API_KEY"):
        return True
    try:
        os.environ["ANTHROPIC_API_KEY"] = st.secrets["ANTHROPIC_API_KEY"]
        return True
    except Exception:  # no secrets file, or no such entry
        return False


st.session_state.setdefault("docs", {})
docs = st.session_state.docs

with st.sidebar:
    st.title("⚖️ Legal GraphRAG")
    st.session_state.setdefault("uploader", 0)
    st.session_state.setdefault("seen", set())
    uploads = st.file_uploader("Add contracts", type=["pdf", "txt"], accept_multiple_files=True,
                               key=f"files-{st.session_state.uploader}")
    for f in uploads or []:
        if f.file_id in st.session_state.seen:
            continue
        if f.name in docs:
            st.warning("A contract with this name is already loaded. Rename the file to add it too.")
        else:
            st.session_state.seen.add(f.file_id)
            try:
                add(f.name, documents.extract(f.name, f.getvalue()))
            except ValueError as e:
                st.error(str(e))
    if st.button("Load sample contracts", width="stretch"):
        for path in sorted(SAMPLES.glob("*.txt")):
            add(path.name, path.read_text())
    if docs and st.button("Remove all contracts", width="stretch"):
        docs.clear()
        for key in [k for k in st.session_state if str(k).startswith(("s-", "n-"))]:
            del st.session_state[key]
        st.session_state.uploader += 1
        st.rerun()
    if docs:
        current = st.selectbox("Current contract", list(docs))
    st.divider()
    st.caption("First-pass aid, not legal advice. It misses clauses and over-flags others. "
               "Uploads are processed by whichever computer runs this app, so do not upload confidential "
               "contracts to a public deployment.")

if not docs:
    st.header("Review and compare contracts")
    st.write("Add contracts in the sidebar, or load the samples, to find key clauses, compare them across "
             "documents and trace what each clause depends on.")
    st.stop()

doc = docs[current]
portfolio, review_tab, ask_tab, graph_tab, accuracy = st.tabs(
    ["Portfolio", "Review", "Ask", "Graph", "Accuracy and limits"])

with portfolio:
    rows = []
    for name, d in docs.items():
        row = {"Contract": name,
               "High": sum(f["level"] == "high" for f in d["findings"]),
               "To review": sum(f["level"] == "review" for f in d["findings"])}
        by_clause = {f["clause"]: f for f in d["findings"]}
        for clause in clauses.RULES:
            f = by_clause[clause]
            row[TITLE[clause]] = f"{LABEL[f['level']]} ({len(f['spans'])})" if f["spans"] else LABEL[f["level"]]
        rows.append(row)
    c1, c2, c3 = st.columns(3)
    c1.metric("Contracts", len(rows))
    c2.metric("High-priority flags", sum(r["High"] for r in rows))
    c3.metric("Items to review", sum(r["To review"] for r in rows))
    query = st.text_input("Filter by file name")
    shown = [r for r in rows if query.lower() in r["Contract"].lower()]
    st.dataframe(shown, hide_index=True, width="stretch")
    st.download_button("Export CSV", documents.to_csv(shown), "portfolio.csv", "text/csv")

with review_tab:
    left, right = st.columns([3, 2], gap="large")
    text = doc["text"]
    found = {f["clause"]: f for f in doc["findings"] if f["spans"]}
    with right:
        st.subheader("Findings")
        for f in doc["findings"]:
            clause = f["clause"]
            with st.expander(f"{LABEL[f['level']]} · {TITLE[clause]}"):
                st.write(f["note"] or ("Detected." if f["spans"] else
                                       "Not detected. This can be a miss, so check the contract."))
                decision = doc["decisions"].setdefault(clause, {"status": "Open", "note": ""})
                # Streamlit forgets widgets that were not drawn, so restore them after switching contracts
                status_key, note_key = f"s-{current}-{clause}", f"n-{current}-{clause}"
                st.session_state.setdefault(status_key, decision["status"])
                st.session_state.setdefault(note_key, decision["note"])
                decision["status"] = st.radio("Status", ["Open", "Accepted", "Dismissed"], horizontal=True,
                                              key=status_key)
                decision["note"] = st.text_input("Reviewer note", key=note_key)
        st.download_button("Export review (CSV)", documents.to_csv(
            [{"contract": current, "clause": f["clause"], "level": f["level"], **doc["decisions"][f["clause"]],
              "passages": " | ".join(text[a:b] for a, b in f["spans"])} for f in doc["findings"]]),
            "review.csv", "text/csv")
    with left:
        st.subheader("Document")
        focus = None
        if found:
            a_col, b_col = st.columns([2, 1])
            clause = a_col.selectbox("Show passage for", list(found), format_func=TITLE.get)
            spans = found[clause]["spans"]
            n = b_col.selectbox("Passage", range(len(spans)), format_func=lambda i: f"{i + 1} of {len(spans)}")
            focus = spans[n]
            with st.container(border=True):
                st.html(highlighted(text, [focus], focus, (max(focus[0] - 300, 0), min(focus[1] + 300, len(text)))))
        with st.container(height=520, border=True):
            st.html(highlighted(text, [s for f in found.values() for s in f["spans"]], focus))

with ask_tab:
    st.write("Finds passages for your question. You can also follow cross-references and defined terms from them.")
    question = st.text_input("Question", placeholder="Is liability capped, and what are the exceptions?")
    follow = st.toggle("Follow graph links", value=False,
                       help="Adds linked sections and definitions. In our small test this did not beat plain search.")
    if question:
        g = get_graph(doc)
        hits = graph.retrieve(g, question, follow_links=follow)
        if not hits:
            st.info("No passage shares words with that question. Try the contract's own wording.")
        elif not api_key_available():
            st.caption("Written answers are off: no `ANTHROPIC_API_KEY` is configured.")
        elif st.checkbox("Send these passages to Anthropic's API for a written answer (30-day retention applies)"):
            if st.button("Answer", type="primary"):
                try:
                    with st.spinner("Writing…"):
                        result = llm.ask(question, g, hits)
                    for part in result["parts"]:
                        st.text(part["text"])
                        if not part["citations"]:
                            st.caption("No source given")
                        for c in part["citations"]:
                            mark = "✓ matches the contract" if c["verified"] else "✗ does not match the contract"
                            with st.expander(f"Source ({mark})"):
                                st.text(c["quote"])
                    if result["truncated"]:
                        st.warning("The answer was cut off.")
                except llm.AnswerError as e:
                    st.error(str(e))
        for i, why in hits:
            number = g.section_of[i]
            with st.container(border=True):
                st.text((f"Section {number} · " if number else "") + why)  # plain text: may quote the contract
                st.text(g.passage(i))

with graph_tab:
    g = get_graph(doc)
    counts = {s: sum(r[2] == s for r in g.refs) for s in ("resolved", "unresolved", "external")}
    for col, (label, value) in zip(st.columns(4), [("Sections", len(g.sections)), ("Defined terms", len(g.definitions)),
                                                   ("References resolved", counts["resolved"]),
                                                   ("Unresolved / external", counts["unresolved"] + counts["external"])]):
        col.metric(label, value)
    if g.sections:
        number = st.selectbox("Section", list(g.sections), format_func=lambda n: f"Section {n}")
        i = st.selectbox("Passage in section", g.sections[number],
                         format_func=lambda j: g.passage(j)[:80].replace("\n", " "))
        dot, edges = graph.to_dot(g, i)
        if edges:
            st.graphviz_chart(dot, width="stretch")
        else:
            st.info("This passage has no links.")
        st.text(g.passage(i))
    else:
        st.info("No numbered sections were recognised in this document.")

with accuracy:
    report_path = clauses.ROOT / "models" / "scores.json"
    report = json.loads(report_path.read_text())
    st.subheader("Clause finder")
    st.write(f"Scored on {report['test_contracts']} CUAD contracts that were not used in training. Percentages. "
             "A highlight counts as correct if it overlaps a lawyer-marked passage, so these are lenient.")
    st.dataframe([{METRICS[k]: TITLE.get(v, v) for k, v in row.items()} for row in report["clauses"]],
                 hide_index=True, width="stretch")
    st.subheader("Graph")
    refs = report["graph"]["references"]
    a, b, c = st.columns(3)
    a.metric("Contracts with 3+ sections", report["graph"]["contracts_with_3_or_more_sections"])
    b.metric("Internal references resolved", f"{refs['resolved'] / max(refs['resolved'] + refs['unresolved'], 1):.0%}")
    c.metric("References to other documents", refs["external"])
    st.write("Needed passages found on 18 questions about the sample contracts, plain search against following "
             "links. **Following links did not do better**, so it is off by default. The questions were written by "
             "the assistant that built the app and are not lawyer-checked.")
    retrieval = json.loads((clauses.ROOT / "models" / "retrieval.json").read_text())
    st.dataframe([{"Setting": k, "Found, links matter": v["found_when_links_matter"],
                   "Found, other questions": v["found_otherwise"], "Average characters": v["average_characters"]}
                  for k, v in retrieval.items()], hide_index=True, width="stretch")
    st.subheader("Limits")
    st.markdown("- Eight clause types, English only, trained on mostly US contracts.\n"
                "- Accuracy on PDF uploads and on Indian or European contracts is unmeasured.\n"
                "- It does not judge whether a clause is lawful or enforceable.")

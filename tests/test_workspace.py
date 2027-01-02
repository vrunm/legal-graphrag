import io
import types

from docx import Document

from legal_graphrag import clauses, documents, graph, llm, workspace

OLD = "1. Fees. The fee is $5,000 payable within thirty (30) days of 1 March 2026.\n\n2. Law. The law of Ohio applies."
NEW = OLD.replace("$5,000", "$7,500")


def accepted(data):
    return documents.word_text(data).replace("\n\n", "\n")


def test_redline_reads_back_as_the_revised_text_and_keeps_the_original_as_deletions():
    data = workspace.redline_docx(workspace.diff(OLD, NEW))
    assert "$7,500" in accepted(data) and "$5,000" not in accepted(data)
    body = Document(io.BytesIO(data)).element.xml
    assert "w:del " in body and "$5,000" in body and "w:ins " in body


def test_word_upload_includes_table_cells():
    doc = Document()
    doc.add_paragraph("This Agreement is made between the Supplier and the Customer for the services below.")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "The total liability of each party is limited to the fees."
    out = io.BytesIO()
    doc.save(out)
    assert "limited to the fees" in documents.extract("a.docx", out.getvalue())


def test_edits_replace_and_insert():
    span = (OLD.index("The law"), len(OLD))
    pieces = workspace.apply_edits(OLD, {span: "The law of Delaware applies.", (len(OLD), len(OLD)): "\nAdded."})
    assert "".join(new for _, new in pieces).endswith("The law of Delaware applies.\nAdded.")
    assert "".join(old for old, _ in pieces) == OLD


def test_two_edits_on_one_passage_are_both_kept():
    edits = {}
    for wording in ("First.", "Second."):
        workspace.add_edit(edits, (0, 8), wording)
    assert "".join(new for _, new in workspace.apply_edits(OLD, edits)).startswith("First.\n\nSecond.")


def test_key_terms_and_search_across_contracts():
    terms = workspace.key_terms(OLD)
    assert terms["Amounts"] == ["$5,000"] and terms["Dates"] == ["1 March 2026"]
    assert terms["Periods"] == ["thirty (30) days"]
    graphs = {"a": graph.build(OLD), "b": graph.build(NEW)}
    assert {name for name, _ in workspace.search(graphs, "fee payable")} == {"a", "b"}


def test_every_rule_has_wording_and_the_report_lists_each_contract():
    assert all(r["preferred"] for r in clauses.RULES.values())
    finding = {"clause": "Governing Law", "level": "ok", "note": "", "spans": [(0, 20)]}
    data = workspace.report_docx({"first.txt": {"text": OLD, "findings": [finding], "decisions": {}}})
    assert "first.txt" in accepted(data) and "Governing Law: Detected (Open)" in accepted(data)


def test_citations_from_several_contracts_point_at_the_right_one():
    graphs = {"a": graph.build(OLD), "b": graph.build(NEW)}
    sources = [(n, graphs[n], 0) for n in graphs]
    quote = graphs["b"].passage(0)[:20]
    cite = types.SimpleNamespace(document_index=1, start_char_index=0, end_char_index=20, cited_text=quote)
    message = types.SimpleNamespace(stop_reason="end_turn", content=[
        types.SimpleNamespace(type="text", text="Yes.", citations=[cite])])
    sent = {}

    class Stream:
        def __enter__(self):
            return types.SimpleNamespace(get_final_message=lambda: message)

        def __exit__(self, *a):
            return False

    def stream(**kwargs):
        sent.update(kwargs)
        return Stream()

    client = types.SimpleNamespace(beta=types.SimpleNamespace(messages=types.SimpleNamespace(stream=stream)))
    found = llm.ask_sources("fee?", sources, client)["parts"][0]["citations"][0]
    assert found["source"] == "b" and found["verified"]
    message.content = []
    llm.write("Summarise", [("a", OLD)], client)
    assert sent["max_tokens"] == 64000 and sent["system"] == llm.WRITE_SYSTEM and sent["messages"][0]["content"][0]["source"]["data"] == OLD

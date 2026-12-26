import types

from legal_graphrag import clauses, documents, graph, llm

CONTRACT = """1. Definitions. "Claims" shall mean any demand or action brought by a third party against either side.

2. Term. This Agreement starts on signature and continues for three years unless ended earlier.

10.1 Liability Cap. Subject to Section 10.2, the total liability of each side shall not exceed the fees paid.

10.2 Exceptions. The cap does not apply to Claims arising from fraud or wilful misconduct by a party.

11. Other. Section 7.2 of the Supply Agreement continues to apply, and Section 99 is reserved.
"""


def test_segments_are_offsets_into_the_text():
    spans = clauses.segments(CONTRACT)
    assert spans and all(CONTRACT[a:b] == CONTRACT[a:b].strip() for a, b in spans)


def test_graph_resolves_references_and_terms():
    g = graph.build(CONTRACT)
    assert {"1", "2", "10.1", "10.2", "11"} <= set(g.sections)
    assert {(n, s) for _, n, s in g.refs} == {("10.2", "resolved"), ("7.2", "external"), ("99", "unresolved")}
    assert "Claims" in g.definitions


def test_flattened_headings_are_found():
    flat = "10.9 Liability. Each side is liable.   10.10 Limitation of Damages. No indirect loss is payable."
    assert set(graph.headings(flat)) == {"10.9", "10.10"}


def test_links_add_the_exception_and_respect_the_budget():
    g = graph.build(CONTRACT)
    cap = "total liability shall not exceed fees"
    linked = [g.section_of[i] for i, _ in graph.retrieve(g, cap, budget=400)]
    assert "10.2" in linked
    assert sum(b - a for a, b in (g.passages[i] for i, _ in graph.retrieve(g, cap, budget=150))) <= 150


def test_a_missed_clause_is_never_green():
    for rule in clauses.RULES.values():
        assert clauses.level_for(rule, False) != "ok"


def test_model_reviews_a_sample():
    text = next((clauses.ROOT / "samples").glob("*.txt")).read_text()
    findings = clauses.review(text, clauses.load_model())
    assert len(findings) == len(clauses.RULES) and any(f["spans"] for f in findings)


def test_export_blocks_formulas_and_empty_files_are_rejected():
    assert "'=1+1" in documents.to_csv([{"a": "=1+1"}])
    try:
        documents.extract("x.txt", b"   ")
    except ValueError:
        return
    raise AssertionError("empty file accepted")


def test_citations_are_checked_against_the_contract():
    import pytest
    pytest.importorskip("anthropic")
    g = graph.build(CONTRACT)
    hits = graph.retrieve(g, "liability cap")
    passage = g.passage(hits[0][0])
    cite = types.SimpleNamespace(document_index=0, start_char_index=0, end_char_index=10, cited_text=passage[:10])
    bad = types.SimpleNamespace(document_index=0, start_char_index=0, end_char_index=10, cited_text="not there!")
    message = types.SimpleNamespace(stop_reason="end_turn", content=[
        types.SimpleNamespace(type="text", text="Capped.", citations=[cite, bad])])

    class Stream:
        def __enter__(self):
            return types.SimpleNamespace(get_final_message=lambda: message)

        def __exit__(self, *a):
            return False

    client = types.SimpleNamespace(beta=types.SimpleNamespace(messages=types.SimpleNamespace(stream=lambda **k: Stream())))
    result = llm.ask("Is it capped?", g, hits, client)
    assert [c["verified"] for c in result["parts"][0]["citations"]] == [True, False]


def test_this_agreement_is_internal_and_parents_resolve():
    text = ("10.1 Fees. Fees are due monthly under Section 12 of the Agreement and are payable in full.\n\n"
            "12.1 Audit. Books may be audited once a year as described in Section 10 of this Agreement.")
    g = graph.build(text)
    assert {(n, s) for _, n, s in g.refs} == {("12", "resolved"), ("10", "resolved")}


def test_sdk_accepts_the_parameters_we_send():
    import inspect

    import pytest
    anthropic = pytest.importorskip("anthropic")
    params = inspect.signature(anthropic.Anthropic(api_key="test").beta.messages.stream).parameters
    assert {"fallbacks", "betas", "output_config", "system", "messages"} <= set(params)

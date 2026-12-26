"""Compare plain search with search that follows graph links, at the same text budget. Usage: python evaluate.py"""
import json
import re

from eval.questions import QUESTIONS
from legal_graphrag import clauses, graph

results = {}
graphs = {}
for budget in (2500, 5000):
    for links in (False, True):
        total = {True: [0, 0], False: [0, 0]}  # needs links -> [found, needed]
        chars = 0
        for name, question, snippets, needs_links in QUESTIONS:
            if name not in graphs:
                graphs[name] = graph.build((clauses.ROOT / "samples" / f"{name}.txt").read_text())
            g = graphs[name]
            hits = [g.passages[i] for i, _ in graph.retrieve(g, question, budget, follow_links=links)]
            chars += sum(b - a for a, b in hits)
            for snippet in snippets:
                found = re.search(r"\s+".join(map(re.escape, snippet.split())), g.text)  # any spacing
                assert found, f"snippet not in {name}: {snippet}"
                total[needs_links][0] += any(a < found.end() and found.start() < b for a, b in hits)
                total[needs_links][1] += 1
        results[f"{budget} characters, {'with links' if links else 'plain search'}"] = {
            "found_when_links_matter": f"{total[True][0]}/{total[True][1]}",
            "found_otherwise": f"{total[False][0]}/{total[False][1]}",
            "average_characters": round(chars / len(QUESTIONS))}
(clauses.ROOT / "models" / "retrieval.json").write_text(json.dumps(results, indent=1))
print(json.dumps(results, indent=1))

"""Train the clause finder and score it. Usage: python train.py path/to/cuad_data_folder"""
import json
import sys
from pathlib import Path

import joblib

from legal_graphrag import clauses, graph

data = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
bundle = clauses.train(clauses.load_cuad(data / "train_separate_questions.json"))
clauses.MODEL.parent.mkdir(exist_ok=True)
joblib.dump(bundle, clauses.MODEL, compress=3)

test = clauses.load_cuad(data / "test.json")
counts = {"resolved": 0, "unresolved": 0, "external": 0}
with_sections = 0
for text, _ in test:
    g = graph.build(text)
    with_sections += len(g.sections) >= 3
    for *_, status in g.refs:
        counts[status] += 1
report = {"test_contracts": len(test), "clauses": clauses.scores(test, bundle),
          "graph": {"contracts_with_3_or_more_sections": with_sections, "references": counts}}
(clauses.MODEL.parent / "scores.json").write_text(json.dumps(report, indent=1))
print(json.dumps(report, indent=1))

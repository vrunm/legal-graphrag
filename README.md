# Legal GraphRAG

**Contract intelligence for first-pass review: portfolio comparison, clause analysis and source-checked answers.**

[![CI](https://github.com/vrunm/legal-graphrag/actions/workflows/ci.yml/badge.svg)](https://github.com/vrunm/legal-graphrag/actions/workflows/ci.yml)

Legal GraphRAG gives legal and commercial teams one workspace to triage a set of contracts, inspect the language
behind each flag, record a decision and trace what a clause depends on. Clause detection and search run inside the
app, with no external model. Written answers from Claude are optional and opt-in.

It supports a lawyer's review and does not replace it. **It is not legal advice.** It misses clauses and
over-flags others.

**[Open the live app](https://legal-graphrag-fjtad4tfdwruyikmyze7j5.streamlit.app/)**. Try it with the sample contracts, and do not upload confidential ones.

![Portfolio view comparing six sample contracts](docs/images/portfolio.png)

## Capabilities

### Portfolio analysis
See every contract side by side, with high-priority flags and items to review counted across the set. Filter by file
name and export to CSV. Found in the **Portfolio** tab.

### Clause review
Read highlighted passages next to their findings, mark each one accepted or dismissed, add reviewer notes and
export the review. Found in the **Review** tab.

![Review view with a highlighted passage and findings](docs/images/review.png)

### Source-checked answers
Ask a question and get the relevant passages. With an API key configured, Claude can write an answer from them,
and each quoted source is compared with the contract text. A matching quotation does not make the conclusion
correct. Found in the **Ask** tab.

### Reference tracing
Follow numbered sections, cross-references and defined terms into and out of any passage. Found in the **Graph**
tab.

![Graph view showing a cross-reference between two sections](docs/images/graph.png)

### Coverage and playbook
Eight clause types: uncapped liability, cap on liability, renewal term, termination for convenience,
anti-assignment, non-compete, IP ownership assignment and governing law. Flag levels and reviewer guidance are
set in [`playbook.json`](playbook.json), so you can adapt them to your own positions.

### Work across contracts

**Review table.** One row per contract and one column per question. Start from a preset set (due diligence,
commercial terms or disputes) or write your own, up to eight columns, and export to CSV. Without an API key a cell
is the passage that shares the most words with the question, not an answer. With a key it is a written answer,
marked `✓` when every quotation matches the contract. Found in the **Table** tab.

**Questions across contracts.** Turn on *Search all contracts* in the **Ask** tab. Each passage is labelled with its
contract and section.

**Due diligence report.** A Word report on every loaded contract: dates, amounts and periods matched by pattern, the
result for each clause type, up to three flagged passages, and reviewer decisions and notes. Found in the
**Portfolio** tab.

### Compare and redline

**Version comparison.** Pick an original and a revised contract in the **Compare** tab. Changes are shown word by
word (line by line for very long documents) and download as Word tracked changes.

![Compare view showing a changed fee in a sample contract and an edited copy of it](docs/images/compare.png)

**Playbook redline.** Replace a flagged passage with the sample wording in `playbook.json`, editing it first if you
like, or add wording when no liability cap or governing-law clause is detected. **That wording is generic and no
lawyer has reviewed it.** Word files are rebuilt from plain text, so the original formatting is lost.

### Summarise, draft and translate

With an API key, the **Draft** tab sends the whole of one contract to Claude to summarise it, draft a clause in its
style, write an issues memo or translate it. You can change the instruction. Quotations are checked against the
text and the result downloads as a Word file. It can be wrong, including translations.

## Review workflow

1. **Load** PDF, Word or text contracts, or the six samples.
2. **Triage** the portfolio by flags.
3. **Review** each finding against the highlighted language.
4. **Investigate** with questions and reference tracing.
5. **Export** the portfolio, and each contract's review, as CSV. Decisions are not saved after the session ends.

## Architecture

```mermaid
flowchart LR
    A[PDF, Word or text contract] --> B[Text extraction]
    B --> C[Clause classifiers]
    C --> D[Playbook flags]
    D --> E[Portfolio and Review]
    B --> F[Contract graph]
    F --> G[Passage search]
    F --> J[Graph view]
    G --> H[Ask]
    H -. opt-in .-> I[Claude API]
```

| Component | Approach |
|---|---|
| Clause finder | TF-IDF and logistic regression, one classifier per clause, trained on 408 CUAD contracts |
| Contract graph | Text rules for numbered sections, cross-references and defined terms. No model or database |
| Retrieval | TF-IDF search within a fixed text budget, with optional link following |
| Written answers | Claude (`claude-opus-5-6`) answers from the retrieved passages, with citations |

## Data handling

| Topic | Behaviour |
|---|---|
| Storage | Held in the app server's memory for your session. The app does not write them to disk or share them between visitors |
| Processing | Uploads are processed by whichever computer hosts the app |
| External calls | Nothing goes to Anthropic until you tick a consent box and choose the action. Ask and Table send matching passages and your question. Draft sends the whole current contract |
| Retention | The model used requires 30-day data retention by Anthropic |
| Fallback | A declined request may be retried on another Claude model |
| Exports | CSV cells that a spreadsheet would run as a formula are neutralised |

**Do not upload confidential contracts to a public deployment.** The app has no sign-in, roles, audit log,
permanent storage or security certification.

## Deployment

**Locally:**

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py --server.address 127.0.0.1
```

**Streamlit Community Cloud:** sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub,
create an app from this repository, choose `streamlit_app.py` and Python 3.12.

To turn on written answers, set `ANTHROPIC_API_KEY` (on Streamlit Cloud, in the app's Secrets).
**Anyone who can open a deployed app with your key can spend it**, so keep such an app private.

## Measured performance

Scored on 102 CUAD contracts not used in training. Percentages. The app shows these scores in its **Accuracy and limits** tab.

| Clause | Contracts with it | Span recall | Precision | Presence precision | Presence recall |
|---|---|---|---|---|---|
| Uncapped Liability | 13 | 81 | 45 | 52 | 100 |
| Cap On Liability | 44 | 73 | 80 | 93 | 91 |
| Renewal Term | 26 | 87 | 75 | 89 | 96 |
| Termination For Convenience | 29 | 61 | 52 | 66 | 72 |
| Anti-Assignment | 72 | 74 | 72 | 97 | 92 |
| Non-Compete | 23 | 83 | 51 | 72 | 91 |
| Ip Ownership Assignment | 23 | 52 | 53 | 73 | 83 |
| Governing Law | 83 | 92 | 92 | 100 | 94 |

Span recall is the share of lawyer-marked passages highlighted. A highlight counts as correct if it overlaps one.

**Graph parser, same 102 contracts:** 85 have at least three recognised sections. Of the references to the
contract's own sections, 2,081 resolved and 296 did not (88% resolved). 67 were treated as pointing elsewhere.
Whether the resolved links are correct has not been checked by hand.

### Graph-assisted retrieval: no measured gain

Needed passages found on 18 questions about the sample contracts, with the same text budget (`python evaluate.py`):

| Budget | Method | Questions that depend on a link | Other questions |
|---|---|---|---|
| 2,500 characters | Plain search | 12/18 | 6/9 |
| 2,500 characters | Following links | 12/18 | 4/9 |
| 5,000 characters | Plain search | 14/18 | 6/9 |
| 5,000 characters | Following links | 14/18 | 6/9 |

The counts are passages needed, not questions. Linked text takes room that other search hits would have used.
So plain search is the default and the graph is mainly a way to browse a contract. The question set is small,
written by the AI assistant that built the app after it had seen the parser's output, and not lawyer-checked.

## Scope and limitations

- English only, trained on mostly US contracts. Indian and European contracts and PDF input are unmeasured.
- Scanned PDFs need OCR first.
- It does not judge whether a clause is lawful or enforceable.
- The playbook rules and sample wording have not been reviewed by a lawyer.
- Table, comparison, drafting and report output are unmeasured. The accuracy figures above cover clause finding only.
- Word uploads lose automatic list numbering, headers, footers and footnotes, which can hide section references.

## Development

```bash
python train.py path/to/cuad/data   # retrain; data from github.com/TheAtticusProject/cuad (data.zip)
pytest
```

`models/clauses.joblib` is tied to the scikit-learn version in `requirements.txt`. Loading a joblib file can run
code, so only load one you trained.

## Data

[CUAD v1](https://github.com/TheAtticusProject/cuad) by The Atticus Project,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The contracts in `samples/` are unchanged CUAD test
contracts, and the model in `models/` was trained on CUAD.

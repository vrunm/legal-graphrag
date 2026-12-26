# Legal GraphRAG

A Streamlit app for a first pass over commercial contracts: find key clauses, compare them across documents,
and retrieve passages by following the links inside a contract.

**It is not legal advice.** It misses clauses and over-flags others.

## What it does

| Tab | What you get |
|---|---|
| Portfolio | One row per contract, one column per clause, with CSV export |
| Review | Highlighted passages, accept or dismiss each finding, notes, CSV export |
| Ask | Passages for your question, plus the sections and definitions they refer to |
| Graph | The links into and out of one passage |
| Accuracy and limits | Measured scores |

Clause types: uncapped liability, cap on liability, renewal term, termination for convenience, anti-assignment,
non-compete, IP ownership assignment and governing law. What gets flagged is set in `playbook.json`.

## How it works

1. **Clause finder:** TF-IDF and logistic regression, one classifier per clause, trained on 408 CUAD contracts.
2. **Graph:** text rules find numbered sections, cross-references and defined terms. No model or database.
3. **Retrieval:** TF-IDF search within a fixed text budget, with an optional switch to follow links.
4. **Written answers (optional):** Claude answers from the retrieved passages. Each quoted source is checked
   against the contract. A correct quotation does not make the conclusion correct.

## Run it

**Streamlit Community Cloud:** sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub,
create an app from this repository, choose `streamlit_app.py` and Python 3.12.

**Locally:**

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py --server.address 127.0.0.1
```

To turn on written answers, set `ANTHROPIC_API_KEY` (on Streamlit Cloud, in the app's Secrets).
**Anyone who can open a deployed app with your key can spend it**, so keep such an app private.
The model used, `claude-opus-5-6`, requires 30-day data retention. A declined request may be retried
on another Claude model.

## Results

Scored on 102 CUAD contracts not used in training. Percentages.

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

### Does the graph help? Not in this test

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

## Limits

- English only, trained on mostly US contracts. Indian and European contracts and PDF input are unmeasured.
- Scanned PDFs need OCR first.
- Not an enterprise platform: no sign-in, roles, audit log, permanent storage, Word add-in, security
  certification or lawyer-reviewed rules.
- A hosted app processes uploads on the host's servers. Do not upload confidential contracts to a public one.

## Develop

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

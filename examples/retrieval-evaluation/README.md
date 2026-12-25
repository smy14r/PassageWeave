# Expanded retrieval evaluation

This development corpus contains **16 documents, 48 default chunks, and 40
labeled questions**. It complements the original eight-document
[search playground](../search-cases/README.md), which remains unchanged.

## What makes it harder?

The documents cover related technical topics with important distinctions:

- Live backups, restore rehearsals, point-in-time recovery, and schema repair.
- Deployment switchback versus recovery of data dropped by a migration.
- Cache expiration, memory eviction, invalidation, and stampede protection.
- Queue retries, quarantine, duplicate delivery, and idempotent processing.
- Authentication versus authorization; credential rotation versus redaction.
- Request tracing versus metric cardinality.
- Readiness versus liveness; individual timeouts versus overall deadlines.
- Rate-limiter bursts versus client retry delays; offsets versus cursors.

The [questions](queries.json) include natural-language paraphrases, six short
technical-term queries, and two questions requiring multiple passages.
Every substantive section is labeled by at least one question. Document-title
chunks remain searchable distractors, but are not labeled as sufficient answers.
There are no no-evidence questions because Recall/MRR require relevant labels.

The texts are compact synthetic documentation, not exhaustive operating guides.
The labels identify the intended evidence for each question; they do not make
retrieved passages or generated interpretations automatically correct.

## Build and evaluate

Run from the project root after installing PassageWeave with
`.venv/bin/python -m pip install -e .`. Model provisioning is
explicit; it can be skipped if the pinned model is already available:

```sh
.venv/bin/python -m passageweave setup-model
.venv/bin/python -m passageweave index examples/retrieval-evaluation/documents --semantic --index-dir .passageweave/expanded-semantic
.venv/bin/python -m passageweave evaluate examples/retrieval-evaluation/queries.json --index-dir .passageweave/expanded-semantic --k 5
```

Index only [documents/](documents/), not this guide. Use the default
1500-character chunk setting: labels match exact source ranges. The expanded
index lives separately from both the original playground and normal indexes.

For stricter first-result evaluation or a detailed machine-readable report:

```sh
.venv/bin/python -m passageweave evaluate examples/retrieval-evaluation/queries.json --index-dir .passageweave/expanded-semantic --k 1
.venv/bin/python -m passageweave evaluate examples/retrieval-evaluation/queries.json --index-dir .passageweave/expanded-semantic --k 5 --json
```

Both modes use one pinned generation's passages. Stored corpus hashes and exact
label boundaries are checked before scoring. The evaluator does not rebuild,
download a model, or modify documents. Old/failed index generations are retained;
automatic cleanup is not implemented.

The evaluator now also reports hybrid results using equal-weight reciprocal
rank fusion (constant 60, 20 candidates per method or k if larger), on the same
generation. Existing keyword and semantic tokenization/ranking are unchanged;
no stemming is used. To try the combined ranking directly:

```sh
.venv/bin/python -m passageweave search "How do I avoid doing the same job twice when a queue sends it again?" --mode hybrid --index-dir .passageweave/expanded-semantic --limit 5
```

## Initial observed baseline
 ̑
The first run with the pinned MiniLM model and the existing default keyword
settings produced the following scores. Labels were authored before evaluation
and were not revised to improve these results.

| Mode | Recall@1 | MRR@1 | Recall@5 | MRR@5 |
| --- | --- | --- | --- | --- |
| Keyword | 0.8250 | 0.8500 | 0.9500 | 0.9000 |
| Semantic | 0.8000 | 0.8250 | 0.9750 | 0.8958 |

Semantic retrieval found more labeled evidence within five results, while
keyword retrieval placed the first relevant passage slightly higher on average.
Neither method wins every question.

At k=5, keyword retrieval missed `before-deletion` and `avoid-double-effect`;
semantic retrieval missed `exact-issuer-audience`. Use JSON output to inspect
the competing passages rather than infer reasons from aggregate scores alone.

Recall@1 can be smaller than MRR@1 because a question with two relevant
passages receives only 0.5 recall for retrieving one, but reciprocal rank 1.
Approximate semantic rankings can vary across builds/environments; rerun to
measure the current generation and retain JSON if comparing later changes.

These are **development** measurements on a small synthetic corpus. They do
not establish production quality, statistical significance, or a latency target.
A larger representative real corpus and independently authored held-out
questions are still needed. Do not tune using this set and call the same
questions a held-out benchmark.

## Hybrid comparison

With the same 40 labels, generation, and unchanged keyword/semantic behavior,
the implemented hybrid search produced:

| Mode | Recall@5 | MRR@5 |
| --- | --- | --- |
| Keyword | 0.9500 | 0.9000 |
| Semantic | 0.9750 | 0.8958 |
| Hybrid | 1.0000 | 0.9187 |

The original ten-question playground remained at Recall@5 1.0000 and MRR@5
0.9500 for all three modes. These development results do not guarantee better
ranking for every query. For `avoid-double-effect`, semantic ranked the intended
passage first but hybrid ranked it fourth; keyword missed it within five.
A shorter paraphrase, "How do I avoid doing the same job twice?", did not
retrieve that passage within hybrid's top three in a separate smoke check.
No labels or query-specific substitutions were changed to improve scores.

## Validation

```sh
.venv/bin/python -m unittest -v tests.test_evaluation tests.test_examples
```

The expanded-dataset test checks exact file/query/chunk counts, hashes, label
boundaries, full substantive-section coverage, and the two multi-passage
questions. The original playground tests remain unchanged.

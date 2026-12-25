# Hybrid retrieval scale playground

This original synthetic development corpus contains **150 Markdown files across
30 topics and 160 labeled questions**. It is separate from the existing
[16-document evaluation](../retrieval-evaluation/README.md); neither that corpus
nor its labels are changed.

## Corpus design

Each topic has five distinct pages: a guide, reference, troubleshooting note,
decision note, and FAQ. Related pages are deliberate ranking distractors, not
copies of the same answer. Topics span databases, storage, messaging, HTTP,
identity, platform operations, delivery, observability, development, filesystems,
Unicode, documentation, and data processing.

Ten presentation patterns exercise prose, bullets, tables, JSON fences,
blockquotes, ordered lists, inline markup with links, nested headings, setext
headings, and long diagnostic fences. Fixtures also include front-matter-like
metadata, HTML comments, UTF-8 text, uppercase `.MD` extensions, nested folders,
and relative links. Long invented diagnostic samples exceed the default chunk
character target and exercise token-safe embedding windows.

There is one question for each page's evidence contract and ten additional
questions requiring two passages across related topics. Reference questions
include exact identifiers; other questions use natural-language descriptions.
The [labels](queries.json) were authored before retrieval was run. Source hashes
and exact passage boundaries bind evaluation to these files and the default
1500-character chunk setting. Introductory and related-reading chunks remain
searchable but are not labeled as sufficient evidence.

The documents describe fictional engineering examples, including invented
configuration names and values. They are retrieval fixtures, not authoritative
operating procedures. Format variety and more files do not make this an
independent or production-representative benchmark. The documents and questions
share an author, and most pages are short. Do not tune on these questions and
then present them as held-out results. No-evidence questions are excluded
because the existing Recall/MRR evaluator requires relevant labels.

## Build and evaluate

From the project root, using the existing environment and provisioned model.
After migrating to the `src/` layout, install the package once with
`.venv/bin/python -m pip install -e .`:

```sh
.venv/bin/python -m passageweave index examples/hybrid-scale/documents --semantic --index-dir .passageweave/hybrid-scale
.venv/bin/python -m passageweave evaluate examples/hybrid-scale/queries.json --index-dir .passageweave/hybrid-scale --k 1
.venv/bin/python -m passageweave evaluate examples/hybrid-scale/queries.json --index-dir .passageweave/hybrid-scale --k 5
```

If the pinned local model is missing, provision it explicitly with
`.venv/bin/python -m passageweave setup-model` first. Index only
[documents/](documents/), not this guide. Do not override `--max-chars`: different
chunk boundaries require relabeling.

All three retrieval modes use the same generation. Add `--json` to inspect
per-query scores, retrieved passages, and retrieval settings. Source edits
require a rebuild and updated hashes/labels. Old index generations are retained,
so repeated builds increase disk usage.

Try an individual hybrid query:

```sh
.venv/bin/python -m passageweave search "Why does a completed queue task reappear after a worker crash?" --mode hybrid --index-dir .passageweave/hybrid-scale --limit 5
```

## Initial observed baseline

The first real-model build produced **525 chunks and 571 vector windows**.
The extra windows include oversized diagnostic blocks. Evaluation used the
pinned MiniLM model, the default chunk settings, and unchanged retrieval
behavior. Both cutoffs used generation
`1b47d7e6b8904ff8b7bf1694a8fd67d8`; questions and labels were not revised after
seeing rankings.

| Mode | Recall@1 | MRR@1 | Recall@5 | MRR@5 |
| --- | --- | --- | --- | --- |
| Keyword | 0.6750 | 0.7000 | 0.9219 | 0.7939 |
| Semantic | 0.7781 | 0.7937 | 0.9531 | 0.8624 |
| Hybrid | 0.7781 | 0.8063 | 0.9719 | 0.8820 |

At k=5, keyword found no labeled evidence for 11 questions, semantic for six,
and hybrid for four. Hybrid missed `redis-cache-guide`, `queue-delivery-guide`,
`log-redaction-guide`, and `unicode-search-troubleshooting`, and retrieved only
one of the two labeled passages for `trace-and-metrics`.

Hybrid improved the aggregate scores but not every question. For
`unicode-search-troubleshooting`, semantic placed the evidence first while
hybrid missed it in the top five. For `http-retries-troubleshooting`, semantic
placed it first and hybrid fifth. Inspect the returned competing passages
before attributing these failures to a particular component.

Recall is averaged over questions, including partial credit for multi-passage
questions. MRR records only the first relevant passage, so it can exceed
Recall@1. Approximate vector rankings may vary across builds or environments;
rerun on the current generation before comparing changes. These measurements
are development retrieval scores, not answer-faithfulness or latency guarantees.

## Validation

```sh
.venv/bin/python -m unittest -v tests.test_examples tests.test_evaluation tests.test_hybrid
```

Corpus checks verify file discovery, unique content, fingerprints, exact source
ranges, evidence coverage, relative links, presentation diversity, oversized
blocks, and multi-passage questions. Ranking quality is measured by the real
model evaluation rather than asserted as a guaranteed test threshold.

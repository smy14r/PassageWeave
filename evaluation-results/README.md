# Archived evaluation evidence

These are unchanged JSON records from experiments run before DocPilot was
renamed to PassageWeave. Keeping their original names, hashes, paths and schema
identifiers preserves the history rather than presenting old runs as new ones.

## Final development results

| Corpus | Cases | Results and factual review |
| --- | --- | --- |
| Typer | 24 | [Results](held-out/reports/20261225T171752Z-0ef4c846/results.json), [review](held-out/reports/20261225T171752Z-0ef4c846/review.json) |
| Synthetic stress | 4 | [Results](rag-stress/reports/20261225T172232Z-18b8fe28/results.json), [review](rag-stress/reports/20261225T172232Z-18b8fe28/review.json) |

All 28 statuses matched expectations, but statuses are not factual accuracy.
The Typer review found 47 supported and five partially supported claims; only
15 of 18 positives fully covered their required facts. All four stress cases
passed evidence review. Human factual adjudication remains pending, and
`--verify-answer` remains experimental.

Earlier successful and failed runs, the relevance controls and the A/B
diagnostic are retained for comparison. The [original Typer review](held-out/reports/20261224T161442Z-74da3615/review.json)
is historical and has not been overwritten.

## Reproduction boundaries

- Absolute paths and implementation hashes refer to the original local runs.
  They are not paths into this repository or fingerprints of renamed code.
- Generated SQLite/ChromaDB indexes and model files are intentionally excluded.
  Provision models explicitly and build new indexes before a new experiment.
- Original datasets remain unchanged and retain their old implementation pins.
  Guarded runners reject stale pins; do not bypass those checks.
- The newly derived `answer-cases-passageweave.json` descriptors in the Typer and
  stress example folders pin the renamed code while preserving all original
  cases, labels, corpus, model and effective settings. They have not been run
  live and do not change the archived scores.
- JSON schema identifiers and the synthetic `DOC_PILOT_INJECTION_MARKER` are
  retained deliberately. Changing them would break compatibility or alter
  frozen evaluation inputs.

These are development experiments, not independent held-out certification or
a guarantee of production accuracy.

## Migration verification

The renamed package passed all 175 automated tests, including real embedding
and fresh-process offline checks using an explicitly provisioned existing
MiniLM cache. A clean checkout skips the real embedding test class until
`setup-model` has been run. No model files are shipped.

The renamed CLI passed ingestion, keyword/semantic/hybrid retrieval, document
update/reindex and immutable-snapshot smoke checks. An offline wheel build and
owned-documentation link checks also passed. These checks do not constitute a
new live answer evaluation.

One semantic-search test failed on the first pre-rename baseline and passed
when isolated; the final renamed suite passed. The retrieval algorithm was not
changed to hide that intermittent failure.

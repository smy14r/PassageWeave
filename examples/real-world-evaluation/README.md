# MkDocs real-document answer evaluation

This playground contains **11 original MkDocs documentation pages**, **229 default
chunks**, and **40 independently authored development questions**. The corpus and
review expectations are ready; automated answer scoring is not implemented.
No answer-quality results are claimed.

## Source and license

The documents come from [mkdocs/mkdocs](https://github.com/mkdocs/mkdocs), pinned to
commit [`2862536793b3c67d9d83c33e0dd6d50a791928f8`](https://github.com/mkdocs/mkdocs/tree/2862536793b3c67d9d83c33e0dd6d50a791928f8/docs).
They are real upstream product documentation, not invented engineering fixtures.

- [provenance.json](provenance.json) records the repository, revision, retrieval
  date, selection policy, license fingerprint, and upstream Git blob identities.
- [LICENSE.txt](LICENSE.txt) retains the original BSD-2-Clause copyright,
  conditions, and disclaimer. Preserve it when redistributing this corpus.
- [documents/](documents/) preserves the original Markdown bytes and paths
  relative to upstream `docs/`. No text was rewritten to simplify retrieval.
- The selection covers getting started, configuration, document authoring,
  themes, localization, deployment, and plugins.

Release history, directory overview pages, generated-only CLI/API pages, assets,
and application source code are excluded. Some selected pages still contain
template/API directives and links to excluded pages or assets. Those are retained
unchanged; this is not a complete rendered copy of the MkDocs website. PassageWeave
does not execute examples, expand directives, render templates, or fetch links.
Review labels refer to explicit prose and code examples, not generated API text.

This is a pinned documentation snapshot, not a claim about the latest MkDocs
release. Some examples mention older versions. Answer questions against the
supplied snapshot rather than replacing its facts with model memory.

## Questions and expected outcomes

[answer-cases.json](answer-cases.json) contains:

| Category | Cases | Expected outcome |
| --- | ---: | --- |
| Single-passage | 25 | Supported answer |
| Multiple passages | 5 | Supported answer covering all required facts |
| No evidence in this corpus | 10 | `insufficient_evidence` |

Each answerable case has required facts, forbidden claims, original source line
ranges, and a supporting quote. No-evidence cases have empty evidence lists and
an explicit reason why the requested facts are not available.

These are **source review ranges**, not exact retrieval chunk boundaries. A
source range can span more than one chunk; assess the passages actually supplied
to the model. If relevant source material was not retrieved or did not fit the
context, record that separately from a generation error.

The schema is `kind: passageweave-answer-review`, version 1. It is a review dataset,
not an input to the existing `passageweave evaluate` command, which requires
nonempty exact passage labels and measures only retrieval Recall/MRR.

Questions and expected outcomes were authored from the upstream text before any
PassageWeave search or answer run on this corpus. Corpus hashes bind them to these
files. They are development labels, not externally reviewed held-out questions.
Public MkDocs documentation may already be known to the answer model; verify
support in the supplied excerpts rather than accepting familiar-sounding facts.

Controlled contradictions and benign document prompt-injection fixtures are
**not included**. Add these later as clearly marked, separate synthetic stress
fixtures, not edits presented as original MkDocs documentation.

## Build the index

From the PassageWeave project root, using the existing editable installation and
provisioned MiniLM model:

```sh
.venv/bin/python -m passageweave index examples/real-world-evaluation/documents --semantic --index-dir .passageweave/real-world
```

Index only [documents/](documents/), not this guide. The validated preparation
build used the default 1500-character setting and produced 229 chunks and
313 embedding windows. Oversized original blocks remain intact as passages,
with multiple embedding windows where needed.

Missing MiniLM artifacts require explicit `setup-model`; ordinary indexing
does not download them. Repeated semantic builds retain old generations.

## Run a reviewed baseline

Start a local Ollama server with cloud disabled and explicitly provision the
chosen answer model, if not already installed:

```sh
OLLAMA_NO_CLOUD=1 ollama serve
```

In another terminal:

```sh
ollama list
ollama pull qwen3.5:4b
```

Skip `pull` when the intended model is already installed. Use the model and
context settings recorded in the dataset, or record deviations with the results.
Retain the installed model ID/digest from `ollama list` as well as its tag.

Try the `retain-search-plugin` case:

```sh
.venv/bin/python -m passageweave ask "I added a plugins list and search disappeared. Why, and how can I retain search while enabling another plugin?" --model qwen3.5:4b --index-dir .passageweave/real-world --json
```

Then try the no-evidence case `unknown-company-domain`:

```sh
.venv/bin/python -m passageweave ask "What is our company's actual production domain for its MkDocs documentation?" --model qwen3.5:4b --index-dir .passageweave/real-world --json
```

### Batch all 40 questions

Run [run_answers.py](run_answers.py) in your own terminal with local Ollama
accessible. It uses the same Python interpreter to invoke the existing `ask`
command for every case; it does not change the application's search behavior.

```sh
.venv/bin/python examples/real-world-evaluation/run_answers.py
```

For a slow model, increase the timeout per Ollama request (maximum 600 seconds):

```sh
.venv/bin/python examples/real-world-evaluation/run_answers.py --timeout 300
```

The script checks the source and indexed corpus fingerprints, source root, and
chunk settings before running. It records the dataset, generation manifest,
implementation hashes, model tag and short installed-model ID, and environment.
It records actual retrieval and answer settings in `effective_settings`, separately
from the unchanged frozen dataset. An answer reporting a different context size
or output allowance is marked invalid.
It pins the expected generation and stops if a different generation is used.
It also checks the active generation and model ID at the end. Do not rebuild
the index or update/swap the installed model during a run.

Each run saves a new, non-overwritten report at
`evaluation-results/real-world/reports/<run-id>/results.json`, with every question's complete
answer JSON, stderr, exit code, and end-to-end elapsed time. Timeouts and invalid
CLI output are retained, not dropped. Results are saved after each case; an
interrupted run remains marked `running` and can be inspected, but is not a
completed baseline. Rerunning creates a new report rather than resuming.

The process exits 1 if it contains execution failures or snapshot/model changes.
Exit 0 means execution completed without these failures, **not** that the
answers are factually correct. `review_status` remains `not_reviewed`;
`claim_support_review` and `required_fact_review` remain unset. Execution counts
are automatic, but semantic quality scores are not.

Reports contain document text and questions, so keep them local. Once a run
finishes, use the printed report path for the review below.

### Compare retrieval and context coverage

The batch defaults remain five retrieved passages and an 8192-token context.
Use explicit overrides for an experiment; do not edit the frozen dataset:

```sh
# More retrieved passages, same context budget.
.venv/bin/python examples/real-world-evaluation/run_answers.py --limit 10

# More retrieved passages and a larger context budget.
.venv/bin/python examples/real-world-evaluation/run_answers.py --limit 10 --context-tokens 12288
```

Keep the same index generation and installed model when comparing these runs.
Each command creates a separate report, with the overrides in `effective_settings`.
For older reports without that field, the settings in `dataset` were the effective
settings. Larger context requests must fit the model's advertised capacity and may
increase memory use and latency; failures remain visible in the report.

An offline check of the original `source-versus-output` question found that the
`site_dir` explanation ranks eighth after hybrid fusion. At ten results and the
original 8192-token context, that passage still does not fit: earlier passages
consume the budget. At ten results and a 12288-token context, both the `docs_dir`
and `site_dir` definitions are supplied. This checks the actual prompt selection,
**not** whether the local model produces a correct answer.

For a quick local-model check before running all forty questions:

```sh
.venv/bin/python -m passageweave ask "How do docs_dir and site_dir differ, what are their defaults, and relative to what are relative paths resolved?" --model qwen3.5:4b --index-dir .passageweave/real-world --limit 10 --context-tokens 12288 --json
```

Use the exact question from the dataset for scored comparisons. Assess generated
claim support, completeness, abstentions, and timing across all cases before
changing defaults. More retrieved or supplied passages alone is not an
answer-quality improvement. The larger-context run changes two settings, so use
the same-context ten-passage run to distinguish retrieval from context effects.

### Compare question-focused prompts

The answer prompt now asks the model to address every part of the question,
include only relevant facts, preserve source qualifications, and cite support
for each entire claim. These are generic instructions, not MkDocs-specific rules
or expected answers. Documents, labels, and application defaults are unchanged.

To compare with the previous larger-context run, keep its model, index generation,
output allowance, and retrieval/context settings:

```sh
.venv/bin/python examples/real-world-evaluation/run_answers.py --limit 10 --context-tokens 12288
```

The new report intentionally has a different `answers.py` implementation hash.
Check the actual supplied evidence as well: added instructions consume prompt
budget and may change which whole passages fit. Confirm the corrected directory
answer, all ten no-evidence abstentions, and source qualifications, then review
support, completeness, and latency across all cases. A successful execution or
a more focused-looking answer alone does not establish improved quality.

Review completeness against the actual question separately from strict frozen-fact
coverage. Some compound labels include additional details beyond the question.
Do not change labels or force unrelated facts into answers merely to raise that score.

Review each output against the frozen labels:

1. Does each claim follow from the specific supplied excerpts it cites?
2. Are all required facts covered without forbidden claims?
3. Did the model abstain when requested facts were absent?
4. Was a failure caused by retrieval, context omission, generation, or validation?

The application validates citation IDs, not factual support. Human review is
the initial reference; do not use the answer model as the sole judge of itself.

Suggested scorecard:

- **Claim support:** supported emitted claims / emitted claims. No emitted
  claims is N/A, not perfect support.
- **Fact coverage:** correctly supported required facts / required facts, for
  answerable questions.
- **Correct abstention:** `insufficient_evidence` on the ten no-evidence cases.
  A `failed` operation is not a correct abstention.
- **False abstention:** abstentions on answerable cases.
- **Failure rate:** failed operations / all attempted cases.
- **Latency:** end-to-end timings, including setup; distinguish cold and warm
  runs and record hardware. Do not compare them to retrieval-only timings.

Retain failed cases in the report rather than silently excluding them. Agree on
acceptance thresholds before making a readiness claim. Use development cases
to diagnose improvements and independently authored held-out cases to validate
them; do not relabel cases merely because a model answered differently.

## Saved review discussion

The final MkDocs experiment's
[human-review.json](../../evaluation-results/real-world/reports/20261224T123625Z-03505722/human-review.json)
records the discussion of nine flagged claims separately from the historical
AI review and raw results. Only explicit human confirmations are recorded as
such; moving to the next item is not approval. Whole-claim verdicts and review of
the other 89 claims remain pending. No historical aggregate scores were changed.

## Separate held-out and stress corpora

Use the same runner with an explicit dataset and matching isolated index:

```sh
.venv/bin/python examples/real-world-evaluation/run_answers.py \
  --dataset examples/held-out-evaluation/answer-cases.json \
  --index-dir .passageweave/held-out
```

Paths are relative to the project root. An explicit dataset requires an explicit
index directory, and the existing source/index fingerprint checks still apply.
Datasets may freeze `answers.py` and the installed model short ID; mismatches
are rejected before generating answers. Existing MkDocs datasets and commands
keep their original behavior without these optional freeze fields.

See the [Typer held-out guide](../held-out-evaluation/README.md) for indexing,
freeze policy, and semantic review. The
[synthetic stress guide](../rag-stress-evaluation/README.md) keeps contradictions
and benign document-instruction injection separate from real upstream pages.
Do not use overrides or tune from held-out answers while claiming a frozen run.

### Review-only restart diagnostic

The experimental `--review-ablation REPORT` mode replays the supported-restart
case from a completed batch report, without fresh retrieval or first-pass
generation. It compares the original six-claim draft with only its
already-generated first procedure claim, retaining all nine supplied passages.
The application implementation and installed model must match the source report.
It cannot be combined with dataset/index selection or context/retrieval tuning.

See the [stress guide's diagnostic command](../rag-stress-evaluation/README.md#run-the-review-only-draft-ablation)
for the prepared source report and interpretation. This mode deliberately reuses
the application's internal message builder and response validator so the
reviewer prompt, evidence serialization and citation checks remain identical.
This is a narrow development diagnostic, not a new application API or a
production relevance filter.

## Validate corpus and labels

```sh
.venv/bin/python -m unittest -v tests.test_examples.TestRealWorldExamples
```

These offline checks verify that imported documents and the license match
upstream blob identities, corpus fingerprints match, and answer references and
quotes correspond to searchable original source text. They do not certify
semantic correctness of the review labels or real-model answer quality.

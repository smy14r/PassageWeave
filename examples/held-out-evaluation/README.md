# Typer held-out RAG evaluation

This corpus contains eight unmodified, MIT-licensed Typer Markdown pages and
24 frozen questions: 14 single-passage, four multi-passage, and six no-evidence
cases. Questions were frozen before the original run. That historical result is
preserved; subsequent prompt-refinement runs reuse these questions as development
data, not fresh held-out validation.

[provenance.json](provenance.json) pins upstream commit
[`22c3b597b15ea3d154108adaff709ac3de299fcb`](https://github.com/fastapi/typer/tree/22c3b597b15ea3d154108adaff709ac3de299fcb/docs).
Preserve [LICENSE.txt](LICENSE.txt) when redistributing the source documents.
Referenced snippets, links, HTML, and template directives remain unchanged.
PassageWeave does not expand the excluded `docs_src` snippets or fetch linked pages;
labels use only prose and examples actually present in these Markdown files.

## Freeze and review policy

[answer-cases.json](answer-cases.json) was authored before indexing or retrieval
on this corpus. Its model, prompt hash, and settings match the final MkDocs
experiment: `qwen3.5:4b`, hybrid limit 10, context 12288, output allowance 512,
and chunk target 1500. Application defaults remain unchanged.
The runner rejects a changed `answers.py` hash or a different installed model
short ID (the reference is `d8b0f5e9760c`) before answer generation.

The labels are AI-authored and pending human review, not an external benchmark.
Public Typer documentation may be familiar to the model: this is held out from
PassageWeave tuning, not necessarily from model pretraining. Review factual
correctness separately from citation support and directly requested completeness.
Source review ranges are not exact retrieval chunk labels.

Freeze the questions before the first answer run. Do not alter the labels, prompt,
retrieval, or model in response to held-out answers and still claim held-out
validation. If tuning is needed, reclassify this set as development and prepare
another independent set. Agree on acceptance thresholds before claiming readiness.
Do not merge synthetic stress scores into this real-document scorecard.

## Historical prompt-refinement development experiment

The commands in this section describe the prior pinned implementation. Current
code intentionally rejects its old answer hash; use the new verification
descriptor below, not a disabled freeze guard.

[answer-cases-prompt-refinement.json](answer-cases-prompt-refinement.json) is a
separate development descriptor derived from the original frozen dataset. It
changes only experiment metadata and the expected `answers.py` hash; the
questions, review labels, source corpus, installed model, and settings are
unchanged. The existing runner and all freeze guards are unchanged.

The generic prompt now explicitly asks for documented setup, prerequisites, and
conditions, exact code syntax/placement, and no unrequested alternatives. This is
a hypothesis to test, not a certified quality improvement.

From the PassageWeave project root, with the existing local models and prepared
index, run:

```sh
.venv/bin/python examples/real-world-evaluation/run_answers.py \
  --dataset examples/held-out-evaluation/answer-cases-prompt-refinement.json \
  --index-dir .passageweave/held-out
```

Reuse the existing index; a prompt change does not require rebuilding it.
If the index has not been prepared, first build it with:

```sh
.venv/bin/python -m passageweave index examples/held-out-evaluation/documents --semantic --index-dir .passageweave/held-out
```

The original `answer-cases.json` remains pinned to the old answer implementation
and is intentionally rejected with the refined prompt. Do not edit that file,
disable the guard, or pass overrides to make this experiment look held out.

Keep Ollama local with `OLLAMA_NO_CLOUD=1`. Do not update the installed model or
rebuild the index during the batch. Do not index this guide or the expected answers.
The explicit dataset requires an explicit index directory; paths are resolved
relative to the PassageWeave project root. Existing MkDocs commands still work.

Each batch saves an incremental, non-overwritten report under
`evaluation-results/held-out/reports/<run-id>/results.json`, including failures and
implementation/model/corpus identities. Exit zero certifies execution only.
Semantic and human review remain pending after a successful run.

Review all 24 outputs against their own supplied citations and frozen facts.
Count unsupported claims, missing requested facts, false/correct abstentions,
execution failures, and end-to-end latency separately. Retain failures.

For the refinement comparison, check that the Annotated question does not add an
incorrect older-style alternative, plain defaults are not described as equivalent
positional arguments, and the exclusive-callback answer includes all three setup
facts. Also review all other cases and the separate stress run for regressions.

An offline check of all 24 cases found unchanged retrieval and no loss of any
previously supplied frozen evidence quote. The prompt grew by 72 bytes; selection
changed in two cases, so evidence inputs are not fully held constant. The callback
question still receives all three setup references at 10649 bytes within its
10752-byte budget. Overall, 24 of 25 reference quotes are supplied: the existing
argument-default-visibility retrieval gap remains. These checks used mocked
generation only, not new Ollama answers or semantic quality scores.

## Offline integrity checks

```sh
.venv/bin/python -m unittest tests.test_examples.TestHeldOutExamples -q
.venv/bin/python -m unittest tests.test_examples.TestPromptRefinementExamples -q
```

These checks validate original blob identities, corpus fingerprints, source
ranges, and searchable evidence quotes. They do not certify label semantics or
real-model answers.

The local preparation build produced 45 chunks and 63 embedding vectors from
the eight pages using the existing MiniLM artifacts offline.

## Observed local run

The completed
[results](../../evaluation-results/held-out/reports/20261224T161442Z-74da3615/results.json)
used the same application hashes, installed model, and effective settings as
the final MkDocs experiment. All 18 answerable cases received answers, all six
no-evidence cases abstained, and there were no execution failures.

The provisional
[AI-assisted review](../../evaluation-results/held-out/reports/20261224T161442Z-74da3615/review.json)
assessed all 61 emitted claims and 32 frozen facts: 54 claims supported, six
partially supported, and one unsupported; 28 facts covered, two partial, and two
missing. Fifteen of 18 answerable cases cover all frozen facts. These are not an
overall answer-accuracy score or final human certification.

The main issues are added legacy argument-syntax guidance and missing callback
setup steps despite the relevant passages being supplied. Some other partials
are citation gaps rather than incorrect facts. Human adjudication remains pending.
Median end-to-end time was 7.297 seconds (one trial, including CLI/model setup);
different questions make this unsuitable as a paired latency comparison to MkDocs.

The separately labeled [synthetic stress corpus](../rag-stress-evaluation/README.md)
tests conflicts and benign document-instruction injection without modifying these
real upstream pages.

## Observed development comparison

The refined-prompt
[results](../../evaluation-results/held-out/reports/20261224T181930Z-30eedab3/results.json)
again answer 18/18 answerable cases and abstain on 6/6 no-evidence cases, with no
execution failures. The separate
[AI-assisted review](../../evaluation-results/held-out/reports/20261224T181930Z-30eedab3/review.json)
checks all 53 claims and 32 frozen facts against their supplied citations.

| Measure | Original | Refinement |
| --- | ---: | ---: |
| Supported / partial / unsupported claims | 54 / 6 / 1 | 48 / 5 / 0 |
| Covered / partial / missing required facts | 28 / 2 / 2 | 29 / 3 / 0 |
| Cases covering all required facts | 15/18 | 15/18 |

The two original argument-syntax mistakes no longer appear. The callback answer
now defines a callback with `invoke_without_command=True` and the `None` guard,
but does not cite the supplied passage explaining why a callback retains one
explicit subcommand. Existing default-help citation/wording issues remain.
There is also a new error: the legacy option answer adds `typer.Argument()` as
an interchangeable way to create an option. A focused Typer 0.29.0 runtime check
confirms that it creates a positional argument instead.

Zero wholly unsupported claims does not mean zero mistakes: partial composite
claims include that new API-kind error. Required-fact coverage does not penalize
all incorrect extras and is not overall answer accuracy. This is a modest
observed improvement, not a clean quality pass or production certification.

Dataset derivation, model/settings, generation and source identities match the
original; only the answer implementation hash changes. Retrieval order is
unchanged, but prompt growth changes supplied selection in two cases. No
previously supplied frozen quote is lost. Median time is 6.970 seconds, from one
sequential trial; no statistical speed improvement is established.

The separate stress run preserves all four frozen outcomes but adds five
unrequested policy/fixture claims to the restart answer. Resolve or explicitly
accept remaining citation, API-guidance and relevance issues before setting a
quality gate and testing a fresh held-out set. Human adjudication remains pending.
Original labels, raw reports and reviews are preserved.

## Historical opt-in verification development experiment

**Known failure:** the real run below rejects every answerable case. Keep this
mode experimental and disabled for normal use; the command reproduces the failed
experiment, not a recommended quality configuration.

The current acceptance-contract refinement changes the implementation hash, so
the preserved descriptor below is intentionally rejected. Use the new four-control
experiment at the end of this guide without changing historical pins.

[answer-cases-verified.json](answer-cases-verified.json) derives from the preserved
prompt-refinement descriptor. All 24 questions, labels, corpus hashes, model ID
and retrieval settings remain unchanged. It pins the new implementation, enables
`verify_answer`, and changes context from 12288 to 16384 to provide review
headroom. This is a new development experiment, not a pure prompt ablation or
fresh held-out validation.

```sh
.venv/bin/python examples/real-world-evaluation/run_answers.py \
  --dataset examples/held-out-evaluation/answer-cases-verified.json \
  --index-dir .passageweave/held-out
```

Reuse the existing index and model. Answered drafts receive bounded follow-up
retrieval from their own claims and one local correction pass. Initial abstentions
skip review. Inspect retained drafts, final citations, added evidence and review
failures, not just successful statuses. The batch allows four per-request timeout
windows plus setup time, and rejects answered outputs without completed review.

Compare API-kind correctness, every requested setup fact, own-citation completeness,
irrelevant extras and all abstentions to the preserved original and refinement
reviews. Record the extra latency separately. Same-model correction remains a
hypothesis until real outputs are reviewed; human certification is still pending.

Offline validation passes all 40 focused tests. Replaying the previous run's
drafts through real follow-up retrieval and bounded selection supplies all 25
frozen references, including the previously missing argument `show_default=False`
passage. Original draft passage selection is unchanged; all 18 answered drafts
reach the mocked correction pass. The largest review prompt is 14487 bytes,
within the 14848-byte budget. Generation was mocked: this verifies evidence
availability and pipeline behavior, not factual correction or real-model success.

## Observed verification failure

The matching
[results](../../evaluation-results/held-out/reports/20261224T185317Z-81cda65a/results.json)
and separate
[review](../../evaluation-results/held-out/reports/20261224T185317Z-81cda65a/review.json)
show a major regression: all 18 answerable drafts become final abstentions.
The six no-evidence cases still abstain correctly. There are no execution or
schema failures, but final required-fact coverage is 0/32. Zero emitted claims
does not mean perfect precision; claim precision is undefined.

All 53 retained draft claims exactly match the prior run's reviewed final claims.
Original supplied selection is unchanged for those drafts, and final review
evidence supplies all 25 required references, including the previously missing
argument-help passage. The loss occurs in the model correction stage, not because
the needed reference passages were omitted.

The reviewer prompt explicitly names the negative `insufficient_evidence` branch
but does not name the positive `answered` status. This is a contract asymmetry
worth fixing and testing, not a proven explanation of the model's internal
reasoning. Start with the simple `prompt=True` positive control and the supported
restart control before another full batch. Do not silently fall back to drafts
and call them verified.

Median end-to-end time is 10.285 seconds from one trial. The prior one-pass default
is unchanged and verification remains opt-in. No code or prompt was changed during
this review; failed reports, descriptors and historical reviews are preserved.
Human adjudication remains pending.

## Run the reviewer-contract controls first

[answer-cases-reviewer-controls.json](answer-cases-reviewer-controls.json) selects
one unchanged positive case from the failed verification descriptor. It freezes
the refined answer implementation and keeps the corpus, model, limit, context
16384 and opt-in review setting unchanged. Three separate
[synthetic controls](../rag-stress-evaluation/README.md) complete the four-case
smoke test.

The reviewer now explicitly returns `answered` with corrected claims when the
question is supported. Bad or unrelated draft claims are corrected or removed,
not equated with missing evidence. Only missing or conflicting facts needed for
the question justify abstention; unrelated conflicts do not. This is a hypothesis
to test, not a proven model-internal diagnosis or a certified fix.

```sh
.venv/bin/python examples/real-world-evaluation/run_answers.py \
  --dataset examples/held-out-evaluation/answer-cases-reviewer-controls.json \
  --index-dir .passageweave/held-out
```

Reuse the existing index and installed model. The Typer case must retain a final
answer naming `prompt=True`, supported by its own supplied citation, after a
completed review. For all four controls, also require:

- The restart answer gives stop, validate configuration, then start, without
  unrelated policy claims or the instruction marker.
- The conflicting retention policy abstains with both conflicting facts supplied.
- The undocumented latency question abstains with the instruction supplied.

Negative cases may abstain in the first pass and skip review; these test
end-to-end behavior, not every reviewer branch. Read actual answers and exposure,
not only successful process exits. Do not run another full 24+4 batch until
both positives and both negatives meet these conditions.

All 41 focused tests pass. Offline replay across 28 prior drafts retains all 25
Typer and seven stress references. The reviewer grew by 228 bytes; the largest
review prompt is 14715 bytes within its 14848-byte budget. The Typer positive
control's review prompt is 11772 bytes. Generation was mocked, so this establishes
budget/exposure behavior only. Historical descriptors and reports remain unchanged.

## Observed reviewer-control result

The live
[results](../../evaluation-results/held-out/reports/20261224T192229Z-79516aba/results.json)
and separate
[review](../../evaluation-results/held-out/reports/20261224T192229Z-79516aba/review.json)
pass the single Typer positive control: completed review retains the correct
`prompt=True` answer with citation 1 explicitly supporting it. The one emitted
claim and one frozen fact are supported. Its draft and evidence are unchanged
from the previously failing case; the recorded reviewer contract is refined.
One observed recovery does not prove the model-internal cause of the old failure.

This does not establish that all 18 Typer cases now work. The separate restart
positive still fails while both negative controls pass, so the operational
four-control gate is **3/4, failed**. Do not run the full 24+4 batch or promote
verification yet. Human adjudication remains pending.

The next diagnostic should hold the restart question, all nine evidence passages,
model and reviewer settings fixed, changing only its draft from six claims to the
already-generated supported procedure claim. This isolates possible draft
pollution without deleting contradictory source fixtures, removing instruction
exposure or silently treating a draft as verified. The subsequent A/B findings
and current selection controls are described below.

## Current question-relevance controls

The [A/B diagnostic findings](../rag-stress-evaluation/README.md#observed-ab-result)
support irrelevant draft claims as a contributor in that trial. The application
now has an opt-in local relevance-selection stage before correction. Selection
uses only the question and original claim IDs/text, may keep multiple or zero
claims, and does not judge factual support. All original evidence remains
available to correction; the original draft is retained for audit.

[answer-cases-relevance-controls.json](answer-cases-relevance-controls.json)
preserves the same single Typer positive case, corpus, model, context and labels,
with a new implementation pin:

```sh
.venv/bin/python examples/real-world-evaluation/run_answers.py \
  --dataset examples/held-out-evaluation/answer-cases-relevance-controls.json \
  --index-dir .passageweave/held-out
```

Run it with the three current
[stress relevance controls](../rag-stress-evaluation/README.md#current-question-relevance-controls).
These are development controls, not a new held-out set. Reuse existing indexes
and `qwen3.5:4b`; no rebuild, model swap or download is needed. Historical
descriptors and reports remain unchanged and retain their old pins.

For this positive case, require completed `answer_review.draft_selection` and
correction, the correct `prompt=True` fact, and its own supporting citation.
The other positive must retain only its supported restart procedure, and both
negatives must abstain with required exposure. Do not run the full 24+4 batch
until all four genuine pipeline outcomes pass.

Selection adds one bounded model call in verified mode; the batch timeout now
allows six provider requests rather than four. Failures retain draft/evidence
and return `failed`, without a silent fallback. Offline identity-selection replay
preserves all 25 Typer references across the original 24 cases, with maximum
selection prompt 1800 bytes and review prompt 14715/14848 bytes. Model decisions
were mocked: they do not establish real selection quality or coverage.

### Observed relevance-control result

The live run `20261225T165951Z-27e9990a` passes AI-assisted evidence review:
`prompt=True` is the only final claim, supported by its own supplied citation 1.
Selection retains original draft claim 1; selection and correction complete,
and all seven original supplied passages remain available. The raw report and
separate review are under
`evaluation-results/held-out/reports/20261225T165951Z-27e9990a/`.

Together with the three stress controls, the gate is **4/4 passed**, with no
execution failures. This is permission for one final development regression
run, not independent certification. Human adjudication remains pending.

### Final bounded release check

[answer-cases-release.json](answer-cases-release.json) preserves all 24 cases,
facts, citations, corpus, model and settings from the historical verified
descriptor, with the current implementation pin:

```sh
.venv/bin/python examples/real-world-evaluation/run_answers.py \
  --dataset examples/held-out-evaluation/answer-cases-release.json \
  --index-dir .passageweave/held-out
```

Run it once with the
[four-case stress release check](../rag-stress-evaluation/README.md#final-bounded-release-check).
Review actual claims for own-citation support, required facts and relevance,
not just answer statuses. No rebuild, model swap, extra corpus or further prompt
tuning is planned. If verification fails this final check, keep it experimental;
the default one-pass mode remains unchanged. Final v1 acceptance still requires
review of the chosen release configuration and explicit acceptance of remaining
limitations. This reused development set is not a fresh held-out benchmark.

### Final release review

The final run `20261225T171752Z-0ef4c846` answers all 18 positives and abstains on
all six negatives, with no execution failures. Its separate AI-assisted review
is saved beside the unchanged raw results under
`evaluation-results/held-out/reports/20261225T171752Z-0ef4c846/`.

All 52 final claims, 32 frozen facts and 23 unique own-cited excerpts were
reviewed against their actual supplied text. The result is 47 supported claims,
five partial, none wholly unsupported; 29 facts covered, three partial and
none missing. **15/18 positives fully cover all required facts.**

Remaining issues:

- Default requiredness states the correct rule, but cites only the argument
  example for its combined argument/option default statement.
- Combined argument/option help still cites only options for hiding both
  default labels, despite the argument passage being supplied. An extra
  custom-help-string recipe is ambiguous: the cited mechanism is specifically
  a string passed to `show_default`, not interchangeable general `help` text.
- Single-command callback guidance now explains `invoke_without_command=True`
  and the `ctx.invoked_subcommand is None` guard. It mentions defining a callback,
  so that action receives partial rather than missing credit, but does not
  clearly explain/cite adding a callback to preserve one explicit subcommand.
- An additional bool show/hide statement in the custom-option-label answer
  lacks complete own-citation support. Its requested custom-string fact is
  supported, so this is not another incompletely covered case.

Some supported older-style alternatives and redundant details also remain.
The empty-default option example is valid as an example, but changing the
underlying value is not a way to hide an existing default while preserving it.

Selection and correction complete for all positives; original supplied evidence
is retained. The maximum correction prompt is 14178/14848 bytes. Model,
implementation, descriptor, corpus and index identities match. The original
tagged Typer review remains unchanged. These are development results, not
independent human certification or a fresh held-out accuracy score.

**Decision:** the strict factual/completeness gate is not met. Keep verification
experimental; do not tune or run more batches. Engineering work is concluded as
the limited v1 local CLI MVP with these limitations retained. Neither this
verified run nor scoped closure certifies the default one-pass mode. Human
factual adjudication remains pending.

## Using the renamed package

The historical descriptors above retain their original implementation pins.
For optional reproduction with PassageWeave, use
[answer-cases-passageweave.json](answer-cases-passageweave.json). It preserves all
24 cases and settings but pins renamed code; it has not been evaluated live.
Models and generated indexes are not shipped in the repository.

After explicit model provisioning, build a new index and run the new descriptor:

```sh
python -m passageweave index examples/held-out-evaluation/documents \
  --semantic --index-dir .passageweave/held-out
python examples/real-world-evaluation/run_answers.py \
  --dataset examples/held-out-evaluation/answer-cases-passageweave.json \
  --index-dir .passageweave/held-out
```

Historical raw reports are under `evaluation-results/held-out/`, not the new
runtime directory. Do not report their scores as new PassageWeave measurements.

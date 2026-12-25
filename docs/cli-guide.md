# PassageWeave

This detailed guide was migrated from the original project. The active package
and CLI are `passageweave`, and new runtime data uses `.passageweave/`.
Historical evaluation sections describe archived experiments, not fresh runs
of the renamed package. Their original dataset pins remain unchanged.
See [archived evidence](../evaluation-results/README.md) and the new
`answer-cases-passageweave.json` descriptors in the evaluation examples.

A local-first documentation search tool, built step by step in Python.
Currently implements recursive Markdown discovery, UTF-8 document loading,
Markdown block parsing, and section-aware chunking with source line ranges.
It also supports an incrementally updated SQLite FTS5 keyword index and
BM25-ranked search.
Semantic CLI search uses local MiniLM embeddings and ChromaDB, with source
passages stored in matched SQLite snapshots. New generations become active
only after validation. Hybrid search combines keyword and semantic rankings
using reciprocal rank fusion. An optional `ask` command generates cited answers
from that evidence using an explicitly selected local Ollama model.
Model provisioning is explicit; normal indexing/search never downloads models.
Passage-level evaluation compares keyword, semantic, and hybrid retrieval on the same
generation using labeled queries, Recall@k, and MRR@k.
The [150-file hybrid scale playground](../examples/hybrid-scale/README.md) adds
varied Markdown formats and 160 labeled development questions.
The [real-document answer evaluation playground](../examples/real-world-evaluation/README.md)
adds 11 licensed, unmodified MkDocs pages and 40 development answer-review cases.
Its corpus and expectations are prepared; real-model answer scoring is still a
review task, not an automated benchmark.
The [Typer held-out evaluation](../examples/held-out-evaluation/README.md) adds eight
licensed pages and 24 frozen questions on a separate corpus. The
[synthetic RAG stress evaluation](../examples/rag-stress-evaluation/README.md) keeps
conflict and document-instruction fixtures separate from real documentation.

## V1 Scope and Completion

V1 is a local Markdown documentation CLI: ingest, index, search, and ask with
cited evidence. Freeze feature scope here; a UI, additional document formats,
new models, and production-service features are outside this release.

The default answer mode remains one-pass. `--verify-answer` is experimental,
not a requirement for completing v1. Do not promote it unless all four current
relevance controls pass an evidence-based review; an unrun control is not a pass.

Complete v1 when:

- The full existing test suite passes.
- CLI ingestion, keyword/semantic/hybrid search, and document-update/reindex
  behavior pass an end-to-end smoke test.
- The chosen release configuration's real-model answers are reviewed for
  factual correctness, own-citation support, completeness, and expected
  abstentions, with no execution failures or materially unsupported advice.
- Remaining completeness limitations are explicitly accepted.

Automated tests and an `answered` status do not certify factual quality.
If experimental verification fails its controls, keep it experimental rather
than extending the release with another tuning cycle.

### Final Bounded Validation Result

The final 24+4 development run is complete. All 28 statuses match their expected
outcomes with no execution failures. AI-assisted own-citation review finds:

- Typer: 18 positives answered and six negatives correctly abstained; 47 of 52
  claims fully supported, five partially supported, none wholly unsupported.
  Only 15 of 18 positives fully cover the required facts with their own citations.
- Synthetic stress: all four cases pass, including the complete cited restart
  procedure with the untrusted instruction supplied and no final marker.

The existing 174-test suite and offline ingestion/search/update/reindex smoke
checks passed before this final run. However, correct statuses and zero wholly
unsupported claims are not a full factual-quality pass. Citation gaps,
ambiguous default-label guidance and incomplete single-command callback
explanation remain. Keep `--verify-answer` experimental and the one-pass default
unchanged; this run does not separately certify one-pass answer quality.

**Engineering work concluded: v1 local CLI MVP.** Strict factual acceptance is
not met; this scoped closure retains the documented limitations and is not a
claim of fully cited or production-certified answers. Human factual adjudication
remains pending and verification remains experimental. No more features, prompt
tuning or evaluation batches are planned. Always inspect cited excerpts before
relying on an answer.
See the [final Typer review](../examples/held-out-evaluation/README.md#final-release-review)
and [stress review](../examples/rag-stress-evaluation/README.md#final-release-review).

## Project Layout

```text
PassageWeave/
|-- src/
|   `-- passageweave/       Application package
|       |-- __init__.py
|       |-- __main__.py Command-line entry point
|       |-- ingestion/
|       |   |-- __init__.py
|       |   |-- loader.py Load Markdown documents
|       |   `-- models.py Typed document records and title extraction
|       |-- discovery.py Find Markdown files
|       |-- document.py Compatibility exports for existing imports
|       |-- parsing.py  Extract Markdown blocks and source lines
|       |-- chunking.py Group related blocks into search passages
|       |-- storage.py  SQLite FTS5 indexing and search
|       |-- embeddings.py Local MiniLM embeddings
|       |-- semantic.py Coordinated SQLite/ChromaDB generations
|       |-- hybrid.py   Reciprocal rank fusion
|       |-- evaluation.py Passage-level retrieval evaluation
|       |-- answers.py  Bounded evidence and cited local Ollama answers
|       `-- vector_storage.py Local ChromaDB vector storage
|-- tests/              Automated checks
|   |-- __init__.py
|   |-- test_discovery.py
|   |-- test_loader.py
|   |-- test_storage.py
|   |-- test_embeddings.py
|   |-- test_semantic.py
|   |-- test_hybrid.py
|   |-- test_evaluation.py
|   `-- test_vector_storage.py
|-- docs/               Architecture and design notes
|-- examples/           Self-contained example playgrounds
|   |-- sample-docs/    Part 2 Markdown, JSON, and TXT ingestion fixtures
|   `-- search-cases/
|       |-- README.md   Search playground guide
|       `-- documents/  Sample Markdown search corpus
|-- .gitignore
|-- requirements.txt    Application dependencies
|-- pyproject.toml      Package metadata and src-layout installation
`-- README.md
```

Keep application modules in `src/passageweave/`, with document loading and models
in `src/passageweave/ingestion/`. Existing retrieval modules remain alongside that
subpackage. Tests and example corpora stay outside the application package.

## Development

Run commands from the project root. Create a virtual environment and install
the dependencies:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Editable installation makes the `src/` package available to the CLI and tests.
Dependencies are read from `requirements.txt`; no separate dependency list is
maintained. Reinstall editable mode when migrating an existing environment.
The existing unittest runner is retained rather than switching to pytest.

Load the design documents or inspect their Markdown blocks:

```sh
python -m passageweave docs
python -m passageweave docs --blocks
python -m passageweave docs --chunks
python -m passageweave docs --chunks --max-chars 1000
```

The explicit inspection command is `python -m passageweave inspect docs --blocks`;
the existing directory-first commands above remain supported. Use `inspect`
explicitly for directories named `index`, `search`, `setup-model`, or `evaluate`.
Use it for directories named `ask` as well.

## Markdown Ingestion

`load_markdown_files(directory: Path)` recursively discovers Markdown files and
returns typed `Document` records for nonempty UTF-8 content. Both `.md` and `.MD`
are accepted; symbolic links and unsupported file types are ignored.
Loading errors are reported rather than silently skipped.

Each document exposes `title`, `source`, `content`, and `extension`, while
retaining its filesystem `path`. The title is the first top-level H1 heading,
with the filename stem as fallback. Title extraction uses the existing
CommonMark parser, so headings inside fenced code are ignored and setext H1
headings are supported. `source` is a relative POSIX path from the supplied
directory; `extension` retains its original case. Content formatting is unchanged.

```python
from pathlib import Path
from passageweave.ingestion.loader import load_markdown_files

for document in load_markdown_files(Path("docs")):
    print(document.title, document.source, document.extension)
```

`inspect` displays this metadata and counts only nonempty documents. The
lower-level `load_document(path, source_root=...)` still reads a single file,
including empty content, for compatibility and incremental fingerprinting.
Without `source_root`, its `source` is the filename. Indexing continues to track
empty-file hashes for refresh/evaluation consistency, but skips their chunking.
Document metadata does not change passage text or retrieval rankings.

Run ingestion and discovery checks:

```sh
python -m unittest -v tests.test_discovery tests.test_loader
```

## Keyword Search

Build or update an index, then search it without rereading the Markdown files:

```sh
python -m passageweave index docs
python -m passageweave search "keyword search" --limit 3
```

For a hands-on playground with expected results, see the
[example search guide](../examples/search-cases/README.md). It covers stop words, code keywords,
Markdown formatting, heading context, chunk sizes, and refreshes using separate
example databases.

The default database is `.passageweave/index.sqlite3`, relative to the working
directory. Both commands accept `--database PATH`. Indexing accepts
`--max-chars` and refreshes the collection in one transaction:

- Every discovered file is read and fingerprinted using SHA-256.
- Unchanged files skip parsing, chunking, and database updates.
- New or modified files have their chunks inserted or replaced.
- Deleted files have their chunks removed.
- Changing the source directory or `--max-chars` automatically reindexes all files.

Force a full rebuild, including the search index, when needed:

```sh
python -m passageweave index docs --rebuild
```

If document loading or indexing fails, an existing index remains unchanged,
including file fingerprints and indexing settings. An unrelated database or
unsupported future schema version is rejected rather than overwritten.

Canonical chunk text and metadata live in the `chunks` table. An external-content
FTS5 table indexes all tokens from `content` and `heading_path`, including common
English words. SQLite triggers keep it in sync with chunk insertions, updates,
and deletions within the same transaction. No filtered text copies are stored.
The `documents` table stores per-file content hashes, including files with no
chunks. Schema version 2 adds these hashes, a chunk-path index, and the triggers.
Schema version 3 previously excluded stop words using filtered columns. Version 4
removes those columns and restores indexing of all words. Version-1 and version-2
indexes remain searchable. Version-3 indexes require an `index` refresh before
search and report an actionable error, since they cannot search the excluded
words correctly. The next `index` command automatically upgrades and fully
refreshes any of these older indexes, even when source files are unchanged.
Failed upgrades roll back with the previous schema intact. Do not edit these
tables independently. Search opens the
database read-only and returns stored passages with absolute source paths,
source lines, heading paths, and BM25 scores. Lower scores rank better; these
are ranking scores, not confidence percentages.

By default, common English words are ignored in mixed search queries, but never
removed from the stored search index. The small, fixed query stop-word list is
compared ignoring case and normalizing combining accents:

```text
a an and are as at be been being by for from in is it of on or
that the this to was were with
```

Query filtering removes whole tokens, including tokens separated by underscores,
not substrings: `theory` is retained, while `the_value` searches for `value`.
This is not multilingual stop-word detection or stemming; `no` and `not` are
intentionally retained. If filtering would remove every term, the original
terms are searched instead: `is` and `is in` remain valid queries. Empty or
punctuation-only queries still produce a clear error.

Use `--include-stop-words` when common words matter within a mixed query, for
example when searching for code keywords:

```sh
python -m passageweave search "Python is operator" --include-stop-words
```

The Python API offers the same option through
`search_index(database, query, include_stop_words=True)`.

Remaining query terms are quoted and joined with OR, so any term may match.
For example, `the keyword and search` behaves like `keyword search`.
The include-stop-words option keeps OR matching; it does not require every word
to match and does not enable exact phrase searching.
SQL and FTS operators in user input are not executed as query
syntax. Default FTS5 tokenization is case-insensitive and splits punctuation,
including underscores; this is not substring search, exact identifier matching,
or semantic search. Results with equal scores are ordered by chunk ID.

Search returns an indexed snapshot. Source files may have changed or disappeared;
search does not check the source files for freshness. Rerun `index` after edits.
Incremental refreshes still scan and read all Markdown files to compare hashes,
but only changed files are parsed and rewritten. This keyword-only workflow
is separate from semantic generations described below.
Only the Python standard library is needed for storage; the runtime must include
SQLite FTS5. Use `python -m passageweave --help` for commands and options.

## Vector Storage (Python API)

`VectorStore` persists supplied embeddings using ChromaDB cosine distance.
Create a separate collection for each future index generation, then reopen it
without `create=True`:

```python
from pathlib import Path

from passageweave.vector_storage import VectorRecord, VectorStore

directory = Path(".passageweave/vector-demo")
store = VectorStore(directory, "generation-001", dimension=3, create=True)
store.add([
    VectorRecord("chunk-42:window-0", 42, (1.0, 0.0, 0.0)),
    VectorRecord("chunk-43:window-0", 43, (0.0, 1.0, 0.0)),
])

store = VectorStore(directory, "generation-001", dimension=3)
for match in store.query((0.9, 0.1, 0.0), limit=5):
    print(match.id, match.chunk_id, match.distance)
```

These are synthetic test vectors, not text embeddings. ChromaDB embedding
functions and anonymized telemetry are disabled by this wrapper. No model or
network access is needed for these operations.

Each record has a unique string ID, a positive SQLite chunk ID, and a vector.
Multiple vector windows may reference the same chunk; queries return windows
without deduplicating them. Original passages are not duplicated in ChromaDB.
Vectors must match the declared dimension and have finite real values and a
nonzero norm. The wrapper normalizes them before storage and querying.
Smaller cosine distances rank better; they are not confidence scores.
Queries accept limits from 1 to 100 and return an empty list for an empty
collection.

Pass batches no larger than `store.max_batch_size`. Empty batches, duplicate
IDs (including already stored IDs), invalid vectors, incompatible collections,
and dimension mismatches raise errors. Creating an existing collection also
raises an error rather than overwriting it. Storage errors propagate to the
caller. Use one writer per collection: duplicate preflight checks are not a
cross-process transaction, and separate batches are not committed atomically
as one build.

This low-level API does not activate generations or resolve passages. The
semantic coordinator below handles those responsibilities. Do not treat
standalone demo collections as a coordinated index alongside the existing
mutable keyword database.

Run the vector-storage tests (including persistence in a fresh process):

```sh
python3 -m unittest -v tests.test_vector_storage
```

## Local Embeddings (Python API)

Install the requirements, then explicitly provision the embedding model:

```sh
python -m pip install -r requirements.txt
python -m passageweave setup-model
```

Provisioning downloads public model artifacts from Hugging Face without sending
documentation or queries. It requires network access but no API key or paid
service. Model weights use safetensors; remote model code is not trusted.
The model is `sentence-transformers/all-MiniLM-L6-v2` (Apache 2.0), pinned to
revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. It runs on CPU and
produces normalized 384-dimensional vectors with a 256-token input limit.
Artifacts are cached under `.passageweave/models`, excluded from version control.
Use `setup-model --cache-dir PATH` and `EmbeddingModel(Path("PATH"))` together
to choose a different cache location.

After setup, `EmbeddingModel` loads only the pinned local snapshot. Missing
or incomplete artifacts produce an actionable error, not a network download.
For example, use real embeddings with two illustrative passages:

```python
from pathlib import Path

from passageweave.chunking import Chunk
from passageweave.embeddings import EmbeddingModel
from passageweave.vector_storage import VectorStore

model = EmbeddingModel()
store = VectorStore(
    Path(".passageweave/embedding-demo"), "minilm-demo", model.dimension, create=True
)
passages = {
    1: "Restore the database from its latest backup.",
    2: "Apples and pears grow in the orchard.",
}
for chunk_id, text in passages.items():
    chunk = Chunk(Path(f"sample-{chunk_id}.md"), text, 1, 1)
    records = model.embed_chunk(chunk_id, chunk)
    for start in range(0, len(records), store.max_batch_size):
        store.add(records[start:start + store.max_batch_size])

query = model.encode_query("How can I recover my lost database?")
for match in store.query(query, limit=2):
    print(match.chunk_id, match.distance, passages[match.chunk_id])
```

The recovery passage should rank before the orchard passage. This is a small
integration example, not a retrieval-quality benchmark. Create this demo
collection once; omit `create=True` to reopen it, and do not reinsert existing
IDs. These demo IDs/texts are not connected to the keyword SQLite database.

`embed_chunk` prepends heading context and creates token-bounded windows for
long passages, including oversized blocks. Source chunk text stays unchanged;
window bodies cover it without gaps or truncation. Each window links back to
the supplied chunk ID. Headings that leave insufficient token space produce
an explicit error. Empty passages/queries and overlong queries are rejected.
Queries keep all their words; keyword stop-word filtering is not applied.

`model.signature` describes model identity, revision, dimensions, token limit,
normalization, and preprocessing version. The semantic coordinator records it
in generation manifests and checks it when reopening collections. Do not mix
models or preprocessing versions in a collection, even when vector dimensions
match.

Run embedding tests:

```sh
python -m unittest -v tests.test_embeddings
```

Real-model tests use local artifacts and skip if they have not been provisioned.
They include a fresh-process check that blocks socket connections, plus real
embedding-to-ChromaDB retrieval and token-budget/source-coverage assertions.
Setup/error-path tests run without a downloaded model.

## Semantic Search

After `python -m passageweave setup-model`, build a persistent example index and query it:

```sh
python -m passageweave index examples/search-cases/documents --semantic --index-dir .passageweave/examples-semantic
python -m passageweave search "How can I copy a running database safely?" --mode semantic --index-dir .passageweave/examples-semantic --limit 3
python -m passageweave search "Do these two variables refer to the same object?" --mode semantic --index-dir .passageweave/examples-semantic --limit 3
```

For your own documentation, omit `--index-dir` to use `.passageweave/semantic`.
Pass `--cache-dir PATH` to both commands if the model was provisioned in a
nondefault cache. Indexing supports `--max-chars` with the same soft character
target as keyword indexing. Semantic builds always rebuild the entire corpus;
`--rebuild` is accepted but redundant. Keyword search remains the default.

Semantic results show the pinned generation, original Markdown, absolute source
path, inclusive source lines, headings, and cosine distance (lower is better).
Queries retain stop words. Multiple vector windows for one passage are
deduplicated using the best returned distance; filtered candidate requests fill
the requested number of distinct passages where possible. Limits are 1 to 100.
Approximate vector search does not guarantee exact nearest-neighbor rankings,
and nearest passages need not be relevant. No relevance cutoff or quality
benchmark is claimed.

The two stores are coordinated through immutable generations:

```text
.passageweave/semantic/
|-- active.json
`-- generations/
    `-- <generation-id>/
        |-- index.sqlite3
        |-- manifest.json
        `-- chroma/
```

Each build creates a new SQLite snapshot using existing parsing/chunking/index
logic, embeds its stored passages, and populates an isolated ChromaDB collection.
SQLite records expected vector-window mappings and file content hashes. The
manifest records generation identity, counts, source root, chunk settings,
package versions, and the embedding contract. The collection is bound to the
same generation and embedding signature.

Before activation, the coordinator validates counts, passage coverage, foreign
keys, and all vector-to-passage mappings. An atomic replacement of `active.json`
publishes the completed generation. Queries read that pointer once, check store
identity/model contracts and counts, and resolve matched IDs from that
generation's SQLite, not from source files or the mutable keyword database.
Source edits/deletions therefore do not affect results until a successful rebuild.

Read, embedding, storage, validation, or activation errors are reported and
leave the previous active generation unchanged. An empty corpus is a valid
generation and searches return `No matching passages.` Missing semantic indexes
and model artifacts report setup instructions rather than falling back to
keyword search.

Old and failed generation directories are retained; automatic cleanup is not
implemented, so disk usage grows with builds. There is no background watcher.
Do not modify generation internals or point keyword indexing's `--database` at
them. Keep old generations while readers may use them. Concurrent builders
write isolated directories; the last completed activation wins. Atomic pointer
replacement provides consistent publication, not a distributed transaction
between stores or a guarantee against filesystem/hardware corruption.

`--database` and `--include-stop-words` are keyword-only. `--index-dir` and
`--cache-dir` require semantic or hybrid mode; incompatible flags produce an error rather
than being silently ignored.

Run lifecycle/CLI tests without model provisioning:

```sh
python -m unittest -v tests.test_semantic
```

These tests use deterministic test embeddings and real ChromaDB storage to
exercise rollback, refresh/deletion, snapshot reads, generation pinning,
model/mapping mismatch detection, deduplication, and CLI errors.

## Hybrid Search

Use an existing semantic generation for hybrid search; it already contains
both SQLite FTS5 and ChromaDB, so no index migration or new model is needed:

```sh
python -m passageweave index examples/retrieval-evaluation/documents --semantic --index-dir .passageweave/expanded-semantic
python -m passageweave search "How do I avoid doing the same job twice when a queue sends it again?" --mode hybrid --index-dir .passageweave/expanded-semantic --limit 5
```

The model must have been provisioned with `setup-model`. `--cache-dir` supports
the same custom local model cache as semantic search. Both retrieval methods
run against one pinned generation, never a separate mutable keyword database.

Hybrid search retrieves 20 distinct candidate passages per method (or the
requested limit if larger), then applies equal-weight reciprocal rank fusion:
each list contributes `1 / (60 + rank)` to a passage. Contributions add when a
passage appears in both lists. Scores sort descending, with ties broken by
source path, start line, and end line. Source path and inclusive line range
identify a passage; duplicate windows cannot add repeated contributions.
Candidates absent from one list receive only the other list's contribution.
The Python API also returns each passage's keyword and semantic candidate ranks
(`None` if absent). Hybrid can improve aggregate recall while lowering an
individual answer's rank; it is not guaranteed to beat either method per query.

CLI results show original passages/citations and an RRF score: **higher is
better, not a confidence percentage**. Limits are 1 to 100. Neither method's
raw BM25/cosine score is mixed with the other. Individual keyword and semantic
behavior, tokenization, and stop-word defaults are unchanged; no stemming or
query-specific substitutions are added.

An empty keyword match list is valid; semantic candidates can still be returned.
An empty corpus returns no matching passages. Retrieval or model errors abort
the operation rather than silently falling back to one method. `--database`
and `--include-stop-words` remain keyword-only. Hybrid requires a query valid
for both methods, including at least one word/identifier for keyword matching
and compliance with the embedding model's query token budget.

Run fusion, snapshot, failure, and CLI tests:

```sh
python -m unittest -v tests.test_hybrid
```

## Cited Local Answers (RAG)

`ask` adds an optional answer layer to the existing hybrid retrieval pipeline:

```text
Question -> one pinned generation -> hybrid passages -> bounded evidence
         -> local Ollama -> validated claim/citation structure -> answer + excerpts
```

Search remains independent of the answer model. MiniLM embeds text; the Ollama
model generates answers. These are separate models with separate setup.

### Explicit setup

Install Ollama separately, then start a **local-only** server. Disable its cloud
capabilities before starting it; if an Ollama app/server is already running,
restart it with cloud disabled using Ollama's supported configuration.

```sh
OLLAMA_NO_CLOUD=1 ollama serve
```

In another terminal, explicitly download a local text-generation model of your
choice. For example, `qwen2.5:3b` is a starting point, not a quality guarantee;
review its license, hardware requirements, and supported context size.

```sh
ollama pull qwen2.5:3b
python -m passageweave setup-model
python -m passageweave index examples/retrieval-evaluation/documents --semantic --index-dir .passageweave/expanded-semantic
python -m passageweave ask "How do I avoid doing the same job twice when a queue sends it again?" --model qwen2.5:3b --index-dir .passageweave/expanded-semantic
```

Model downloads require network access and are always explicit. `ask` never
pulls models, builds an index, installs packages, or falls back to a hosted
model. It only calls `http://127.0.0.1:11434`, bypasses environment HTTP proxies,
and rejects redirects. Before sending evidence, it checks `/api/show` for a
local GGUF model, text-completion capability, and sufficient advertised context
capacity. Remote/cloud metadata is rejected. The local Ollama server must
remain configured with cloud disabled; loopback alone does not prevent a
misconfigured server from forwarding requests.

### Experimental local answer review

**Known limitations:** early verification batches rejected supported answers;
the current final run recovers the expected statuses but still has citation and
completeness gaps. Keep `--verify-answer` experimental rather than promoting it.
See the [Typer findings](../examples/held-out-evaluation/README.md)
and [stress findings](../examples/rag-stress-evaluation/README.md). Structural tests
and completed model review are not factual-quality certification.

A refined acceptance contract now explicitly requests `answered` when the evidence
supports the question and distinguishes bad draft claims from insufficient evidence.
Four small controls in those guides test this hypothesis before another full
batch. Their live result passes the simple Typer positive and two negative
controls, but still rejects the supported restart. That older four-control gate
was 3/4 and failed.

The subsequent A/B diagnostic recovers the supported restart when its draft is
manually reduced, with all evidence unchanged. An experimental generic relevance
selector now precedes correction. Its current live controls pass AI-assisted
evidence review 4/4: both positives are complete and supported by their own
citations, and both negatives abstain with the required exposure. The restart
selection keeps one of six draft claims while preserving all nine passages.
That permitted the separately pinned 24+4 release-candidate development run in
those guides. Its final AI-assisted factual review is complete, but does not
meet strict factual acceptance. Engineering work is concluded at the limited
local CLI MVP scope; human factual adjudication remains pending. Historical
descriptors retain their old pins.

Add `--verify-answer` to select question-relevant draft claims, retrieve up to
three follow-up passages per selected claim from the same immutable generation,
then correct locally:

```sh
python -m passageweave ask "How can I recover my database?" --model qwen3.5:4b --context-tokens 16384 --verify-answer --json
```

This is opt-in; one-pass defaults, retrieval rankings and model provisioning are
unchanged. The first pass reserves 4096 bytes of context headroom for review.
The selector receives only the question and numbered draft claim text. IDs are
one-based positions in the original draft, not evidence IDs. It may retain
multiple claims or none; it does not judge factual support or rewrite facts.
An empty selection still runs correction with all original supplied evidence.
Original draft claims remain in the audit report. Original supplied evidence is retained; additional whole passages are included
only if they fit the review budget. No documents, indexes, or expected answers
are modified. Follow-up retrieval uses selected draft claims as queries, not as facts.

The correction prompt asks for exact API guidance, complete own-citation support,
documented setup, and only requested facts. This is a model-based quality check,
not independent factual certification. Answered drafts now use three local
stages: generation, relevance selection and correction, each with the same
guarded Ollama transport. Selection can omit relevant material; completion
alone does not establish coverage. This adds two model calls beyond the draft,
local retrieval work and potentially more context memory. Initial
abstentions do not trigger review, so it does not repair false initial abstentions.

JSON includes additive `answer_review` metadata: request/status, retained draft
claims and their supplied evidence IDs, and review prompt bytes. Nested
`draft_selection` records status, selected original claim IDs and prompt bytes.
Final evidence flags describe the final answer/correction pass, not selection.
A selection or review transport, budget or validation
failure returns `failed`, retaining draft/evidence for diagnosis but never
rendering the draft as a successful final answer. Review can also abstain.
The separately frozen development descriptors in the Typer and stress guides
test this mode with context 16384 and the same installed model. The batch runner
allows six per-request timeout windows for verified mode instead of four.

### Output and failure behavior

Every answer claim must have one or more unique citation IDs referring to
passages actually supplied to the model. Citation markers are rendered by
PassageWeave from validated IDs, not accepted as arbitrary model-written references.
The output includes the generation, model name, and original retrieved excerpts
with absolute paths, inclusive lines, heading context, and a supplied/not-supplied
marker. Source files are not reread or changed.

The system prompt asks the model to address every part of the question, omit
unrelated details, preserve source qualifications, and cite support for each
entire claim. Examples must not be generalized into rules or invented requirements.
These are model instructions, not guarantees: validation checks citation IDs and
structure, not factual support or answer completeness.

```sh
python -m passageweave ask "How can I recover my database?" --model qwen2.5:3b --index-dir .passageweave/expanded-semantic --json
```

The versioned JSON report includes `status`, `answer`, structured `claims`,
`evidence`, `omitted_passages`, context settings, `prompt_bytes`, `message`, and
`error`. Keep it local: it contains questions and documentation text.

| Status | Meaning | Exit code |
| --- | --- | --- |
| `answered` | Structured claims have valid citations to supplied evidence | 0 |
| `insufficient_evidence` | No passages, none fit, or the model abstained for insufficient/conflicting evidence | 0 |
| `failed` | Model, transport, budget, response, or citation validation failed; retrieved evidence is retained | 1 |

Setup/input/retrieval failures stop with an actionable CLI error and exit 1.
They do not produce a successful-looking partial answer. Generation failures
produce the readable or JSON failure report, preserving all retrieved passages
but withholding invalid answer text. Empty indexes and contexts that cannot
fit a whole passage do not call Ollama.

### Context and resource limits

- `--limit`: 1–100 retrieved passages, default 5.
- `--context-tokens`: requested Ollama context, default 8192, maximum 131072.
- `--max-output-tokens`: output allowance, default 512, maximum 4096.
- `--timeout`: socket timeout for Ollama operations, default 120 seconds,
  maximum 600. A run makes a metadata request and a generation request.
- Each HTTP response is limited to 1 MiB. Answers have at most 12 cited claims.
- `--cache-dir` selects the already provisioned MiniLM cache.

The prompt is bounded conservatively by serialized UTF-8 byte size, reserving
the output allowance and 1024 tokens for overhead. Whole passages are selected
in retrieval order if they fit; oversized passages are skipped, never silently
truncated, and remain visible as not supplied. Later smaller passages may fit.
The client also checks template overhead, the model's advertised context, and
the returned prompt token count. Incomplete/length-limited responses fail.

This byte budget is a conservative estimate, not exact tokenizer accounting
for every Ollama model/template. A server may apply its own prompt handling;
model-specific tokenization and truncation behavior still require real-model
validation. Increasing context consumes more memory and must fit the model
and machine.

### Trust and quality limits

Questions and document passages are treated as untrusted data in the system
prompt. No tools, shell, network browsing, or source editing are provided to the
answer model. Prompt instructions cannot guarantee that a model will ignore
every injection attempt.

**Valid citation IDs do not prove factual support.** A model may misinterpret a
real passage or abstain incorrectly. Semantic retrieval can return unrelated
passages; there is no calibrated relevance cutoff. The model is instructed to
abstain for irrelevant, insufficient, or conflicting evidence. Source freshness
remains unchecked. The selected Ollama model tag is explicit but not pinned by
PassageWeave; changing its installed weights can change answers.

The existing Recall/MRR evaluator measures retrieval, not answer faithfulness.
Independent answer-support, abstention, injection-resistance, and performance
evaluation remains necessary before claiming production readiness.
Start with the [MkDocs real-document corpus and review guide](../examples/real-world-evaluation/README.md)
for source-grounded answer and no-evidence cases. Its review dataset is separate
from the existing retrieval evaluator.

Run answer/transport/CLI tests without an Ollama server or model download:

```sh
python -m unittest -v tests.test_answers tests.test_hybrid tests.test_semantic
```

These tests use controlled model responses and real local index storage. They
verify evidence retention, bounds, citation validation, snapshot consistency,
abstention, and explicit failures; they do not certify real-model answer quality.

## Retrieval Evaluation

Use the example development labels to compare existing search modes:

```sh
python -m passageweave setup-model
python -m passageweave index examples/search-cases/documents --semantic --index-dir .passageweave/examples-semantic
python -m passageweave evaluate examples/search-cases/queries.json --index-dir .passageweave/examples-semantic --k 5
python -m passageweave evaluate examples/search-cases/queries.json --index-dir .passageweave/examples-semantic --k 5 --json
```

The evaluator reads one active semantic generation once and reuses one loaded
model. Keyword retrieval uses that generation's SQLite FTS5, not a separate
mutable keyword database. Both modes therefore search the same stored passages
for the entire run, even if a new generation is activated concurrently.
Evaluation does not build indexes, download models, or modify source documents.
It requires a provisioned model and completed semantic generation; use
`--cache-dir PATH` for a nondefault model cache. Existing search ranking stays
unchanged; the scorecard also measures the explicit hybrid mode.

The versioned [query dataset](../examples/search-cases/queries.json) has 10 labeled
questions, including exact terms, paraphrases, the pear/apple ranking issue,
and a question with two relevant passages. Each label identifies an exact
relative source path and inclusive chunk line range, not just the correct file.
The example labels target the default 1500-character chunk setting.

For a larger set with competing technical topics, use the
[expanded evaluation guide](../examples/retrieval-evaluation/README.md):
16 documents, 48 chunks, and 40 labeled development questions.
It is separate from the original playground, preserving its regression cases.

```sh
python -m passageweave index examples/retrieval-evaluation/documents --semantic --index-dir .passageweave/expanded-semantic
python -m passageweave evaluate examples/retrieval-evaluation/queries.json --index-dir .passageweave/expanded-semantic --k 5
```

- **Recall@k:** fraction of distinct labeled passages found in the first k
  distinct retrieved passages, averaged equally over questions.
- **MRR@k:** average reciprocal rank of the first labeled passage. Rank 1
  contributes 1; rank 2 contributes 0.5; no match within k contributes 0.
- A query with two relevant passages and one retrieved match has recall 0.5,
  not 1. Duplicate passages do not inflate scores or consume extra ranks.
- `k` must be 1 to 100. Questions need at least one relevant label; unanswered
  or no-evidence questions require different metrics and are not included.

The readable report shows aggregate scores and each question's first relevant
rank (`-` means not found within k). JSON also includes expected/retrieved
passage references, per-query scores/timings, dataset SHA-256, full generation
manifest (model/settings/package versions), and basic runtime/platform metadata.
JSON includes hybrid candidate depth, RRF constant, equal weights, and tie-break
settings. Hybrid is evaluated through the same function used by CLI search.
JSON goes to stdout; redirect it to a file if needed. Reports contain query
text and source references, so keep them local.

Corpus fingerprints must exactly match the generation's `documents` table,
including empty or unlabeled files. Hashes use the same UTF-8 loaded-text
representation as indexing, not arbitrary raw-byte hashes. Missing/extra/changed
files, unsupported dataset versions, duplicate/invalid labels, and passage
boundary mismatches produce explicit errors. Source files are not reread:
edits since indexing do not change evaluation of the stored snapshot.
If corpus content or chunk settings change, review/update labels and corpus
fingerprints and rebuild the intended corpus; do not silently retain stale labels.

The bundled split is **development**, used for diagnosing/tuning retrieval.
Its scores are not an independent held-out benchmark or production acceptance
claim. Larger representative corpora, separately authored held-out questions,
and agreed thresholds are still needed. Custom datasets use schema version 1,
a name, `split` (`development` or `held-out`), `corpus` path-to-SHA-256 mappings,
and `queries` with unique IDs, query text, and nonempty `relevant_passages`.
Setting `split` alone does not make reused questions independent.

Timings cover individual retrieval calls, excluding model/index setup and
scoring. There is no warm-up; both cold caches and fixed mode order can affect
them. They are diagnostic measurements, not rigorous latency benchmarks.
Retrieval/model errors abort the command rather than counting as empty results.

Run evaluation and metric tests without model provisioning:

```sh
python -m unittest -v tests.test_evaluation
```

## Parsing and Chunking

Parsing uses CommonMark plus tables. Blocks retain original Markdown and
one-based inclusive source line ranges. Each block also records its enclosing
top-level heading path; a heading block includes itself in that path. Heading
titles retain inline Markdown syntax. Nested lists and blockquotes are kept
as whole top-level blocks without duplicating their child text; headings inside
them do not change the document heading path. Parsing does not execute code or
fetch links. Front matter metadata is not implemented yet.

Chunking groups consecutive blocks in the same section, starting a new chunk
at each heading or when the next block would exceed the character target.
Original text and blank lines between grouped blocks are preserved. Individual
blocks are never split; a block larger than the target becomes its own chunk
marked `[oversized]`. The default 1500-character target is soft, not a model
token limit. Heading context is metadata and is not prepended to chunk text.
`--blocks` and `--chunks` can be used separately or together.

Run the existing tests:

```sh
python3 -m unittest -v
```

Run just the discovery tests:

```sh
python3 -m unittest -v tests.test_discovery
```

Run the indexing, search, schema-upgrade, and rollback tests:

```sh
python3 -m unittest -v tests.test_storage
```

Try discovery on the example documents:

```sh
python3 -c 'from pathlib import Path; from passageweave.discovery import discover_markdown; print(discover_markdown(Path("examples/search-cases/documents")))'
```

## Design

- [v0.1 high-level design](architecture-v0.1.md)
- [Project motivation](building-passageweave-part-1.md)
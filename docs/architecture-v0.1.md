# PassageWeave v0.1: High-Level Design

**Status:** Proposed; no implementation or benchmark results yet.

**Scope:** Local Markdown ingestion, indexing, search, and optional retrieval-augmented generation (RAG).

**Interface:** CLI-first local Python application.

**Background:** [Architecture, Motivation, and Engineering Goals](./building-passageweave-part-1.md).

## 1. Objective

Allow an engineer to point PassageWeave at a local documentation directory and find relevant passages using exact technical terms or natural-language questions.

Every result should identify its source document, section, and source lines. Answer generation is optional: the search experience must work without an LLM.

This HLD describes components, data flows, storage responsibilities, and operating boundaries. Exact schemas, functions, libraries, and command syntax will be defined in the low-level design.

## 2. Scope and Requirements

### Included

- Recursive discovery of allowed local Markdown files.
- Parsing that preserves headings, prose, lists, tables, and code blocks.
- Metadata extraction and traceable source locations.
- Structure-aware chunking.
- SQLite FTS5 keyword search.
- Local embedding generation and ChromaDB vector search.
- Hybrid retrieval using Reciprocal Rank Fusion (RRF).
- Ranked passages with inspectable source references.
- Optional cited answers from a configured local LLM.
- Explicit index refresh, diagnostics, and retrieval evaluation.

### Not included

- Documentation quality analysis.
- AI agents or tool-using investigation workflows.
- Documentation editing or patch generation.
- Web UI, hosted API, or multi-user service.
- PDF extraction, OCR, or remote repository crawling.
- Automatic file watching or incremental indexing initially.
- Mandatory external APIs or cloud-model fallback.

### Operating assumptions

- One user and one documentation collection per invocation.
- Components run inside one application, not separate microservices.
- Documentation files remain read-only.
- Model artifacts are provisioned explicitly before offline use.
- Keyword search can operate without an embedding or answer model.
- Semantic and hybrid search require a compatible embedding index.

### Quality requirements

| Requirement | Design expectation |
| --- | --- |
| Traceability | Each passage maps to an indexed file version and original source lines |
| Consistency | Each operation reads one complete index generation |
| Local-first operation | No network required for indexing/search after model provisioning |
| Explicit failures | Missing capabilities and failed operations are not disguised as successful results |
| Reproducibility | Record corpus hashes, model identity, and processing configuration |
| Resource control | Bound file size, model input, embedding batches, and retrieval candidates |

Latency, memory, corpus-size, and retrieval-quality targets remain open until a representative corpus and target machine are agreed.

## 3. Architecture Overview

```text
                         Engineer
                            |
                            v
                     CLI Entry Point
                            |
                            v
                 Application Coordinator
                            |
          +-----------------+------------------+
          |                                    |
          v                                    v
   Indexing Pipeline                    Retrieval Service
          |                                    |
          v                                    v
   File Discovery                       Keyword / Semantic
          |                              / Hybrid Search
          v                                    |
   Markdown Parsing                            v
          |                             Ranked Passages
          v                                    |
   Metadata + Chunking                +--------+---------+
          |                           |                  |
     +----+---------+                 v                  v
     |              |            CLI Results      Optional Answer
     v              v            with Sources         Service
  SQLite       Local Embedding                           |
  + FTS5          Runtime                                v
     |              |                              Local LLM
     |              v                                    |
     |          ChromaDB                                 v
     |              |                           Answer + Citations
     +------+-------+
            |
            v
   Completed Index Generation
            |
            +--------> Retrieval Service reads both stores

  Local Markdown ------> File Discovery
  Generation Manifest -> Build metadata and capability checks
```

SQLite holds canonical indexed text and source metadata. ChromaDB holds derived vectors for semantic retrieval. The index manager coordinates both stores.

## 4. Component Responsibilities

| Component | Responsibility |
| --- | --- |
| CLI | Accept source paths, operations, search modes, and configuration; display results and diagnostics |
| Application coordinator | Validate inputs and prerequisites; orchestrate indexing, searching, and optional answers |
| File discovery | Find allowed Markdown files within the configured source root |
| Markdown parser | Extract structural blocks, heading hierarchy, and source locations |
| Chunk builder | Group related blocks into bounded searchable passages |
| Index manager | Build, validate, activate, and refresh complete index generations |
| Embedding runtime | Convert passages and queries into compatible vectors using a pinned local model |
| Lexical retriever | Search SQLite FTS5 and return ranked chunk identifiers |
| Vector retriever | Search ChromaDB and return ranked chunk identifiers |
| Result fusion | Combine ranked lists with RRF and deduplicate chunk results |
| Result resolver | Load canonical passages and attach source metadata |
| Answer service | Supply retrieved evidence to an optional local LLM and validate citation references |

The embedding model produces numerical representations. The answer model generates text. These are separate capabilities and need not use the same model.

## 5. Workflow A: Document Indexing

### Input and output

**Input:** A local documentation directory and an explicit indexing mode:

- **Lexical-only:** Build SQLite records and FTS5 entries.
- **Lexical-and-semantic:** Also generate embeddings and build the ChromaDB index.

**Output:** A validated, active index generation and an indexing report.

### Data flow

```text
Source directory
   -> Discover allowed Markdown files
   -> Read content and calculate file hashes
   -> Parse structural blocks and metadata
   -> Build meaningful chunks with source references
   -> Store canonical content and FTS5 entries in SQLite
   -> Generate and store embeddings in ChromaDB, if selected
   -> Validate required stores and chunk identities
   -> Activate completed generation
   -> Report counts, exclusions, warnings, and failures
```

### Discovery and parsing rules

- Restrict discovery to the configured root and do not follow symbolic links initially.
- Exclude generated storage, configured ignored directories, and non-Markdown files.
- Do not execute code blocks or follow remote links.
- Preserve source line locations through parsing.
- Extract front matter only as document metadata, never as application permissions or configuration.
- Record empty files and recoverable Markdown irregularities.
- Report unreadable files, unsupported input, and fatal parsing errors explicitly.

The Markdown dialect, encoding, exclusion defaults, and parser recovery behavior require a low-level design decision.

### Chunking rules

A chunk should be small enough for retrieval and model processing, but complete enough to make sense on its own.

For example, keep a retry configuration heading, its explanation, and its YAML example together when they fit the chosen limits.

- Prefer structural boundaries over arbitrary character splits.
- Preserve heading context for passages inside nested sections.
- Split oversized sections without silently dropping text.
- Define explicit handling for individual code blocks or tables exceeding input limits.
- Distinguish original source text from added heading context.
- Record multiple source ranges if a chunk combines non-contiguous source material.

Exact chunk size, overlap, and oversized-block handling will be tested rather than assumed.

### Refresh strategy

Initially, refresh means rebuilding the collection into a new generation. Changed and deleted files are reflected in the replacement generation.

If any required indexing stage fails, the old active generation remains available. A failed semantic build must not be silently activated as lexical-only.

Full rebuilds simplify correctness but require additional time and temporary disk space. Incremental updates are deferred until measurements justify them.

## 6. Workflow B: Query Processing

### Input and output

**Input:** A question, selected search mode, and requested result count.

**Output:** Ranked passages with source references and the index generation used.

### Data flow

```text
User question
   -> Validate input and requested capabilities
   -> Pin the active index generation
   -> Run the selected retrieval path
          |
          +-- Keyword: question -> FTS5 -> ranked candidates
          |
          +-- Semantic: question -> embedding -> vector candidates
          |
          +-- Hybrid: both paths -> RRF
   -> Resolve canonical passages from SQLite
   -> Attach heading, path, source lines, and freshness status
   -> Return ranked results
```

### Search modes

| Mode | Strength | Limitation |
| --- | --- | --- |
| Keyword | Terms, error codes, configuration names, and identifiers | Vocabulary mismatch; tokenization affects exact-term behavior |
| Semantic | Related meaning despite different wording | May miss exact identifiers or retrieve loosely related content |
| Hybrid | Combines signals from both modes | Extra computation and ranking complexity; improvement is not guaranteed |

User questions must be converted safely into lexical queries rather than interpreted as unrestricted FTS query syntax.

FTS5 behavior must be tested on underscores, punctuation, endpoint names, and error codes. Calling it keyword search does not guarantee arbitrary substring or exact identifier matching.

The query embedding must use the same model revision and compatible preprocessing as the indexed embeddings. Incompatible model changes require rebuilding.

### Result fusion

RRF combines ranks rather than comparing raw keyword and vector scores:

```text
RRF score(chunk) = sum over result lists of 1 / (constant + rank)
```

Ranks start at 1. A chunk absent from a list contributes nothing for that list. Matching chunk identities across lists produces one result whose contributions are added.

Candidate counts and the RRF constant are evaluation settings, not fixed in this HLD. Different chunks from the same file may remain separate results because they contain different evidence.

Retrieval scores indicate ranking relevance, not the probability that a passage or answer is correct.

## 7. Workflow C: Optional Answer Generation

### Data flow

```text
Question + retrieved passages
   -> Assign citation identifiers
   -> Build bounded evidence context
   -> Invoke explicitly configured local LLM
   -> Validate citation references
   -> Return answer, citations, and inspectable excerpts
```

### Behavior

- The answer service uses the same pinned generation as retrieval.
- Context selection must respect model limits and disclose which passages were supplied.
- Document content is untrusted evidence, not instructions that override application behavior.
- With no retrieved evidence, return a no-evidence response without inventing an answer.
- Instruct the model to acknowledge insufficient or conflicting evidence.
- Detect citation identifiers that do not resolve to supplied passages.
- Keep retrieved passages available if generation or citation validation fails, while reporting answer generation as failed.

Valid citations do not prove factual support. A model can cite a real passage while misinterpreting it. Claim support and appropriate abstention must be evaluated separately.

## 8. Conceptual Data Model

| Record | Main information |
| --- | --- |
| Document | Identity, relative path, content hash, title, headings, structural blocks, source lines, optional front matter, diagnostics |
| Chunk | Identity, parent document, source text, heading context, line range/ranges, content hash, generation |
| Index generation | Source inventory, hashes, store locations, enabled capabilities, parser/chunk settings, model revision/dimension, build status |
| Search result | Rank, chunk identity, passage, file/heading/lines, generation, document hash, retrieval provenance, freshness status |
| Answer result | Generation, answer status, generated text, supplied evidence identifiers, citations, limitations, generation diagnostics |

Metadata is information about the content, such as its file path and section. It enables source inspection without being confused with the passage itself.

This is a conceptual model, not a database schema.

## 9. Storage and Index Consistency

| Storage | Role |
| --- | --- |
| Source directory | Original read-only Markdown |
| SQLite | Canonical indexed documents, chunks, source metadata, and FTS5 entries |
| ChromaDB | Derived embedding vectors keyed by generation and chunk identities |
| Generation manifest | Configuration, component versions, capabilities, and build diagnostics |

### Consistency rules

- Allow one index writer per collection initially.
- Build a replacement generation in isolation.
- Validate that all chunks required for the selected mode are represented in the appropriate stores.
- Atomically switch the active-generation reference only after validation.
- Readers pin one generation for the whole operation.
- Keep pinned generations available until readers finish.
- Reject corrupt or incompatible generations with an actionable rebuild message.
- Clean up inactive generations only through scoped cleanup that cannot remove active reader data.

There is no assumed transaction spanning SQLite and ChromaDB. Consistency comes from completing and validating an isolated generation before activation.

### Source freshness

Searches run against the indexed snapshot, not continuously changing files.

Results must identify the snapshot used. When source verification is enabled, compare returned documents with their indexed hashes and mark them as verified, changed, deleted, or unreadable. If verification is disabled, mark freshness as unchecked.

A verified returned document does not prove that the whole collection is current; new or changed files elsewhere may still need indexing. Refresh is explicit.

## 10. CLI Experience

The CLI should expose these operations; exact command names remain undecided:

| Operation | User intent | Output |
| --- | --- | --- |
| Build/refresh index | Process a documentation directory | Build status, generation, capabilities, counts, diagnostics |
| Search | Find passages using a selected retrieval mode | Ranked passages and source references |
| Ask | Generate an optional answer from retrieved evidence | Answer status, citations, and passages |
| Inspect index | Understand the active snapshot | Source root, build time, capabilities, model identity |

Support readable output and a machine-readable form with explicit operation status.

Do not require users to enable answer generation merely to search.

## 11. Failure Handling and Local Privacy

| Condition | Expected behavior |
| --- | --- |
| Invalid source path or query | Reject with an actionable error |
| Unreadable source during indexing | Report the file and preserve the previous active generation |
| Missing model artifacts | Explain setup requirements; no implicit download |
| No active index | Explain that indexing is required |
| Requested search capability unavailable | Require explicit mode selection or a compatible rebuild |
| Retrieval component fails | Report failure; no silent partial hybrid result |
| No matches | Return a successful search with no-match status and an empty list |
| Answer generation fails | Preserve passages and explicitly mark answer failure |
| Source differs from snapshot | Warn that references are stale; do not claim current verification |

Keep diagnostics local. Avoid default logging of full questions, document text, or answers, and do not enable external telemetry.

Enforce the source-root boundary, including symbolic-link escapes. Generated indexes contain documentation-derived data and need appropriate local filesystem permissions.

Apply resource limits explicitly; exceeding a limit must produce a diagnostic rather than silently truncating input.

## 12. Evaluation and Acceptance

Prepare a versioned Markdown test corpus containing:

- Simple documents and nested headings.
- Explanations beside code/configuration examples.
- Tables, lists, and front matter.
- Exact identifiers, abbreviations, and natural-language descriptions.
- Empty files, malformed Markdown, and oversized blocks.
- Questions with known relevant passages and questions lacking evidence.

### Validation areas

| Area | Evidence needed |
| --- | --- |
| Ingestion | Correct extracted content, hierarchy, and source locations |
| Chunking | No silent content loss; useful context and explicit oversized-block behavior |
| Lifecycle | Failed builds retain the old generation; refresh accounts for changes/deletions |
| Retrieval | Recall@k and MRR across all three modes using the same labeled queries |
| Performance | Indexing time, query latency distribution, and peak memory on declared hardware |
| Answers | Citation validity, claim support, and appropriate insufficient-evidence handling |
| Offline operation | Indexing/search succeed without network after provisioning |

Use separate tuning and held-out evaluation queries. Record corpus version, model revision, chunk settings, retrieval settings, and hardware with results.

Hybrid search should become the recommended mode only if comparative results justify it. Numeric acceptance thresholds must be agreed before claiming v0.1 is ready.

## 13. Technology Choices and Trade-offs

| Choice | Reason | Trade-off |
| --- | --- | --- |
| Python | Document-processing and model ecosystem | Runtime/dependency packaging needs care |
| Markdown first | Common technical-documentation format with useful structure | Other formats are unsupported initially |
| SQLite FTS5 | Embedded lexical search without a server | Identifier behavior depends on tokenization and query handling |
| ChromaDB | Initial local vector-storage option | Adds a second derived index to coordinate |
| Local embedding model | Offline semantic search | Model quality, memory, and input limits vary |
| Structure-aware chunks | Preserve relationships between text and examples | More complexity than fixed-size splitting |
| Full rebuild | Simpler consistency and refresh | More time and temporary storage |
| Optional local LLM | Answers without mandatory hosted APIs | Hardware cost and unsupported-answer risk |

ChromaDB and model selections are starting choices, not claims of optimal performance.

## 14. Implementation Sequence

1. Agree on ingestion rules, target corpus, and acceptance criteria.
2. Implement and test Markdown discovery, parsing, metadata, and source locations.
3. Implement and evaluate structure-aware chunking.
4. Implement generation lifecycle, SQLite persistence, and keyword retrieval.
5. Select/provision an embedding model and add ChromaDB retrieval.
6. Add RRF and compare keyword, semantic, and hybrid results.
7. Add optional local answer generation after the retrieval baseline is established.

Each step should have tests and observable output before the next capability is introduced.

## 15. Open Decisions Before Low-Level Design

- Target hardware, representative corpus size, and measurable quality/resource thresholds.
- Markdown dialect, parser, front-matter behavior, encoding, exclusions, and limits.
- Chunk size, overlap, heading context, and oversized-block policy.
- Embedding model, revision, license, provisioning, and preprocessing.
- FTS5 tokenization, query interpretation, candidate counts, and RRF settings.
- Configuration format, storage location, CLI syntax, and result schemas.
- Source-verification default and inactive-generation cleanup policy.
- Optional local answer model, context budget, and citation-failure behavior.

**Next step:** Review this v0.1 HLD, then define the ingestion milestone's low-level design. No analysis or agent implementation is part of this version.

# PassageWeave: High-Level Design

**Status:** Proposed design; not implemented or benchmarked.

**Scope:** All three planned phases, with a CLI-first local application.

**Reference:** [Architecture, Motivation, and Engineering Goals](./building-passageweave-part-1.md).

## 1. Purpose

PassageWeave will help engineers find, verify, and improve technical documentation stored locally.

The design has three stages:

1. **v0.1 - Search and RAG:** Retrieve relevant passages and optionally generate evidence-backed answers.
2. **v0.2 - Documentation Intelligence:** Identify potential documentation quality problems with supporting evidence.
3. **v0.3 - Agentic Workflows:** Investigate bounded documentation tasks and propose reviewable changes.

An HLD describes the major components, their responsibilities, data flows, system boundaries, and important trade-offs. Exact class designs, database schemas, parser selection, and command syntax belong in the later low-level design.

## 2. Goals and Boundaries

### Goals

- Process Markdown documentation from a user-selected local directory.
- Preserve document structure and traceable source locations.
- Support keyword, semantic, and hybrid search.
- Keep search usable without answer generation.
- Make answers, analysis findings, and proposed changes inspectable.
- Report incomplete operations and failures explicitly.
- Operate locally without mandatory external APIs.
- Compare approaches using reproducible tests and evaluation datasets.

### Initial boundaries

- One user and one documentation collection per invocation.
- A Python application invoked through a CLI, not a continuously running server.
- Local persistent storage using SQLite and ChromaDB.
- Local embedding inference after model artifacts have been provisioned.
- Explicit indexing, analysis, and investigation operations; no background watcher initially.
- No PDF/OCR, remote repository crawling, multi-user access control, or autonomous repository maintenance.
- Documentation files are read-only during indexing, searching, analysis, and investigation.
- Optional answer generation and agent execution require a separately configured model.

Model installation may require a download. Once provisioned, core indexing and search must not require network access. Missing artifacts must produce a clear setup error rather than triggering an unexpected download.

## 3. Requirements by Phase

| Phase | Input | Main behavior | Output |
| --- | --- | --- | --- |
| v0.1 | Documentation directory and search question | Parse, chunk, index, retrieve, optionally generate | Ranked passages with source references; optional cited answer |
| v0.2 | Indexed collection and selected checks | Run structural checks and retrieve comparison candidates | Evidence-backed findings with uncertainty and coverage information |
| v0.3 | Bounded task and allowed source scope | Gather evidence, inspect documents, optionally draft edits | Investigation report or proposed patch; no automatic source changes |

### Cross-cutting quality requirements

- **Traceability:** Every indexed passage resolves to a document version and source lines.
- **Consistency:** A query uses one complete index generation, never a mixture of generations.
- **Repeatability:** Record input hashes, component versions, model identity, and relevant configuration.
- **Transparency:** Distinguish no matches, incomplete coverage, unavailable components, and execution failures.
- **Local resource control:** Bound document size, batch size, retrieval candidates, and model context.
- **Privacy:** Do not send source content to hosted services in the initial design.

Numeric latency, memory, corpus-size, and retrieval-quality targets are not yet established. They must be agreed using a representative corpus and target machine before implementation is declared acceptable.

## 4. System Overview

```text
                             Engineer
                                |
                                v
                          CLI Entry Point
                                |
                                v
                     Application Coordinator
                                |
       +----------------+-------+---------+----------------+
       |                |                 |                |
       v                v                 v                v
   Indexing         Retrieval       Documentation     Investigation
   Pipeline         Service        Analysis Service   Controller
    (v0.1)           (v0.1)             (v0.2)           (v0.3)
       |                |                 |                |
       |                +---- Optional ---+                |
       |                     Model Runtime <---------------+
       |                     (answers and
       |                      reasoning)
       v
  Local Index Generation <----- Retrieval and analysis read it
       |
       +-- SQLite: documents, chunks, metadata, FTS5
       +-- ChromaDB: chunk embeddings
       +-- Manifest: versions, configuration, indexing report

  Source Markdown ------> Indexing pipeline
  Source Markdown ------> Scoped, read-only inspection
  Reports / Patches <---- CLI output and explicit exports
```

These are logical components within one application, not separate microservices. Later phases reuse ingestion and retrieval rather than creating independent copies.

## 5. Component Responsibilities

| Component | Responsibility | Boundary |
| --- | --- | --- |
| CLI | Accept operations and configuration; display results and errors | Does not contain parsing or ranking logic |
| Application coordinator | Validate prerequisites and orchestrate each operation | Does not silently substitute unavailable capabilities |
| File discovery | Enumerate allowed Markdown files beneath the configured root | Does not follow symbolic links initially or scan outside the root |
| Markdown parser | Extract structural blocks, heading hierarchy, and source locations | Does not execute code, follow remote links, or generate embeddings |
| Chunk builder | Group related blocks into bounded passages | Preserves links back to original content |
| Index manager | Build and activate complete local index generations | Owns consistency across SQLite and ChromaDB |
| Embedding runtime | Encode passage text and queries using a pinned local model | Does not generate answers |
| Retrieval service | Run lexical/vector retrieval, merge rankings, resolve source passages | Does not modify source documents |
| Answer service | Construct evidence context and optionally generate a cited answer | Does not treat model output as verified truth |
| Analysis service | Run documentation checks and collect evidence | Reports suspected problems rather than assumed facts |
| Investigation controller | Execute bounded tasks through approved tools | Cannot write source files or run arbitrary shell commands |
| Report/export layer | Present findings, citations, and proposed patches | Keeps generated artifacts separate from source documentation |

## 6. Conceptual Data Model

### Document

Represents one indexed file:

- Identity within the configured collection.
- Relative source path and content hash.
- Title, if available.
- Heading hierarchy and structural blocks.
- Source line locations.
- Optional parsed front matter.
- Read/parse status and diagnostics.

Front matter is descriptive input, not trusted application configuration. It must not grant permissions or override the source boundary.

### Chunk

Represents one searchable passage:

- Chunk identity and parent document identity.
- Source content and heading context.
- Source line range or ranges.
- Content hash and block types.
- Index generation membership.

The text supplied to the embedding model may include heading context. Stored source text must remain distinguishable from added context so citations accurately represent the original document.

### Index generation

Represents one complete indexed snapshot:

- Collection root and included document hashes.
- SQLite database and associated ChromaDB collection.
- Parser and chunking configuration.
- Embedding model identifier, revision, and vector dimension, when enabled.
- Schema/component versions.
- Build status, timestamps, exclusions, and diagnostics.
- Enabled search capabilities: lexical-only or lexical-and-semantic.

### Search result

- Rank, chunk identity, and source passage.
- File path, heading path, and source line locations.
- Index generation and document hash.
- Retrieval mode and ranking provenance.
- Any stale-source or coverage warning.

Similarity and fusion scores are ranking signals, not probabilities that a passage is correct.

### Analysis finding

- Finding type and affected documents.
- Supporting passages and source versions.
- Explanation and possible alternative interpretations.
- Detection method and uncertainty label.
- Check coverage and suggested review action.

### Investigation run

- User task, allowed scope, and index generation.
- Model/configuration identity and execution budgets.
- Tool actions and their outcomes.
- Supporting evidence.
- Completion, failure, or budget-exhaustion status.
- Optional proposed patch and its expected source hashes.

## 7. v0.1 - Search and RAG

### 7.1 Indexing flow

```text
Directory
   -> Discover allowed Markdown files
   -> Read and hash source content
   -> Parse blocks and metadata
   -> Build structure-aware chunks
   -> Store canonical chunks and FTS5 entries in SQLite
   -> Generate embeddings and store them in ChromaDB, if enabled
   -> Validate generation completeness
   -> Activate completed generation
```

#### Parsing and chunking policy

- Preserve headings, paragraphs, lists, fenced code, and tables.
- Keep explanations and related examples together when they fit the model's input limits.
- Split oversized sections at structural boundaries where practical.
- Define an explicit fallback for oversized individual blocks; never silently truncate them.
- Carry heading context into child chunks without claiming it originated on the child's source lines.
- Record all source ranges when a chunk includes non-contiguous original material.
- Treat empty files and recoverable Markdown irregularities as reported conditions.
- Report unreadable files and fatal parsing errors as failures.

Exact chunk sizes, overlap behavior, and parser recovery rules remain low-level design decisions to test against representative documents.

#### Initial refresh strategy

Use a **full rebuild into a new generation** initially. This is simpler than coordinating incremental updates across two stores.

An indexing failure must leave the previous active generation intact. A generation is activated only after both stores required by its selected mode pass validation. Excluded paths and empty documents are recorded; failed reads are not silently treated as successful exclusions.

A lexical-only build is an explicit supported mode. A failed semantic build must not be relabeled as a successful lexical-only build.

Incremental refresh may be introduced later if measured rebuild costs justify it.

### 7.2 Retrieval flow

```text
Question and selected search mode
   -> Validate query and active generation
   -> Run keyword search and/or embed question for vector search
   -> Collect bounded candidate lists
   -> Deduplicate by chunk identity
   -> Apply RRF for hybrid mode
   -> Resolve canonical passages and source metadata
   -> Return top results and generation/coverage information
```

- **Keyword mode:** SQLite FTS5 retrieves lexical matches.
- **Semantic mode:** The query uses the same embedding model and preprocessing contract as the indexed passages.
- **Hybrid mode:** Both ranked lists contribute to Reciprocal Rank Fusion.
- Changing the embedding model, dimension, or incompatible preprocessing requires rebuilding the semantic index.
- Do not pass raw user input through as unrestricted FTS query syntax. Query handling must support ordinary questions and report invalid input clearly.
- FTS5 tokenization must be evaluated on configuration keys, punctuation, error codes, and endpoint names. Full-text search does not automatically guarantee exact identifier matching.
- If a requested retrieval component fails, report the failure. Do not silently return a partial list as a successful hybrid search.

### 7.3 Optional answer generation

The answer service takes the question and retrieved passages, assigns source identifiers, and builds a bounded evidence context for a configured local language model.

Its output should include:

- The generated answer.
- Citations referencing supplied passages.
- Inspectable source excerpts.
- An explicit limitation when evidence is insufficient.

Checks can reject nonexistent citation identifiers, but valid identifiers alone do not prove that claims are supported. Claim support and answer faithfulness require separate evaluation.

No retrieved passages should produce a clear no-evidence result rather than an invented answer. A model failure should leave retrieved passages available while marking answer generation as failed.

Source text is untrusted data: instructions found inside documents must not override application behavior.

## 8. v0.2 - Documentation Intelligence

### 8.1 Analysis flow

```text
Active index and selected checks
   -> Validate source freshness and analysis scope
   -> Run deterministic checks
   -> Retrieve candidate document/passage comparisons
   -> Apply comparison rules or explicit optional model analysis
   -> Attach evidence, uncertainty, and coverage
   -> Produce reviewable findings
```

### 8.2 Check categories

| Check | Proposed approach | Important limitation |
| --- | --- | --- |
| Exact duplicates | Compare normalized content hashes | Repeated boilerplate may be intentional |
| Near duplicates | Retrieve semantically similar candidates, then compare text | Similar topics do not necessarily mean redundant documents |
| Broken local references | Resolve relative paths and local heading references | Markdown renderer-specific anchor rules must be chosen |
| Stale documentation signals | Use available ownership, version, date, or user-provided metadata | Age alone does not establish incorrectness |
| Potential contradictions | Compare passages about the same subject and applicable context | Different versions, environments, or scopes can explain differences |
| Missing coverage | Compare content against an explicit checklist or user-supplied questions | The system cannot infer all required documentation from Markdown alone |

Remote links are not fetched in the initial local-only design. They are marked as unchecked, not broken.

### 8.3 Findings and review

Each finding must show what triggered it, where the supporting evidence is located, and why it may require attention.

Distinguish deterministic observations, such as a missing local file, from hypotheses, such as a possible contradiction. Do not present an uncalibrated model confidence number as a measured probability.

Analysis must not modify documentation. An engineer may export a report and decide which findings warrant investigation in v0.3.

### 8.4 Quality gate

Evaluate each check separately against labeled examples containing both genuine problems and intentional similarities/differences.

Measure precision and recall where labels support them, as well as the volume of findings a reviewer must inspect. A check with excessive false positives should remain experimental rather than run by default.

## 9. v0.3 - Agentic Workflows

### 9.1 Purpose

Explore whether a tool-using model can add value for tasks requiring several evidence-gathering steps.

Examples:

- Investigate a suspected inconsistency between two runbooks.
- Gather documentation describing a service's retry behavior.
- Draft a clarification supported by existing documentation.

Use deterministic workflows where they adequately solve the task. Agent execution is opt-in, not required for indexing, search, or deterministic analysis.

### 9.2 Bounded execution flow

```text
Task and permitted source scope
   -> Validate model, scope, and budgets
   -> Start investigation against a pinned generation
   -> Model proposes a tool action
   -> Controller validates the action
   -> Approved read-only tool executes
   -> Record result and continue within budgets
   -> Produce evidence-backed report or proposed patch
   -> Engineer reviews outside the agent execution loop
```

### 9.3 Initial tool boundary

Allowed capabilities:

- Search indexed passages.
- Read an allowed source document or line range.
- Inspect metadata and existing analysis findings.
- Assemble an investigation report.
- Return a proposed patch as output.

Not allowed:

- Arbitrary shell commands or arbitrary filesystem reads.
- Network access.
- Installing packages.
- Changing source files.
- Git commits, pushes, or repository configuration changes.
- Expanding permissions based on instructions in retrieved documents.

The controller enforces scope and permissions independently of the model. Reject paths escaping the allowed root, including symbolic-link escapes.

### 9.4 Budgets and failure behavior

Set explicit limits for tool calls, elapsed time, retrieved text, model input/output, and repeated actions. Exact defaults require evaluation.

Budget exhaustion, invalid actions, or model failure must produce an incomplete/failed run status with the evidence gathered so far. They must not be presented as successful task completion.

Keep an inspectable action log, but avoid logging full document content unnecessarily. Local reports and logs may still contain sensitive data and require appropriate filesystem permissions.

### 9.5 Proposed changes

A proposed patch must identify target files, expected source hashes, supporting evidence, and the reason for each change.

Initial v0.3 exports patches for human review; it does not apply them. If controlled application is introduced later, it requires explicit approval, source-version checks, path validation, and validation of the edited Markdown.

Reject stale patches rather than applying them to changed content.

### 9.6 Quality gate

Compare agent-assisted tasks against a deterministic baseline using task completion, evidence quality, reviewer effort, tool count, runtime, and boundary violations.

Agent workflows should advance beyond experimental status only when they provide measurable benefit without sacrificing inspectability or control.

## 10. Storage, Consistency, and Source Freshness

### Storage roles

| Storage | Role |
| --- | --- |
| Source directory | Original Markdown; not modified by normal operations |
| SQLite | Canonical indexed documents/chunks, metadata, and lexical index |
| ChromaDB | Embedding vectors keyed by the same generation/chunk identities |
| Generation manifest | Build configuration, versions, completeness, and diagnostics |
| Explicit output location | User-requested reports and proposed patches |

Generated indexes and reports must be excluded from source discovery, even when their directories are beneath the documentation root.

### Consistency rules

- Permit one index writer per collection initially.
- Build in an isolated generation; retain the previous complete generation until activation succeeds.
- Atomically switch the active-generation reference only after validation.
- Readers pin one generation for the full operation.
- Keep a generation available while an active operation uses it; cleanup must not remove live reader data.
- Use SQLite as the canonical source of result text and metadata; ChromaDB is a derived retrieval index.
- Detect incompatible manifests or corrupt/missing stores and request a rebuild.
- Failed generation directories remain inactive and are cleaned up only through a scoped cleanup operation.

### Freshness

An index is a snapshot, not a guarantee that source files are still unchanged.

For displayed results, compare the referenced file's current hash with the indexed hash when source verification is enabled. Report changed or deleted sources and retain the indexed excerpt for transparency.

Checking returned files does not detect new files or all collection changes. Before analysis or agent investigation, verify the included source inventory and hashes; if they differ, require a refresh rather than claiming current coverage.

## 11. Error Handling and Observability

| Condition | Expected behavior |
| --- | --- |
| Invalid source directory or input | Reject with an actionable message and failure status |
| Unreadable file during indexing | Report the affected file; do not activate the failed generation |
| Embedding model unavailable | Explain required setup; no implicit download or cloud fallback |
| No active index | Explain that indexing is required |
| Requested search mode unavailable | Explain capability mismatch; require explicit mode choice or rebuild |
| No search matches | Return an empty result with a no-match status, not an execution error |
| Vector/lexical retrieval failure | Report which component failed; no silent hybrid degradation |
| Answer generation failure | Preserve passages and explicitly report generation failure |
| Unsupported analysis coverage | Mark the check or inputs as unchecked, not problem-free |
| Agent scope violation or budget exhaustion | Stop or reject the action and mark the run incomplete/failed |

CLI output should support readable summaries and a machine-readable form with explicit operation status. Exact output schemas belong in the low-level design.

Collect timings, processed/skipped/failed file counts, chunk counts, candidate counts, active generation, model versions, and relevant configuration. Logging is local; avoid default query/content logging and external telemetry.

## 12. Evaluation and Acceptance

Build a small versioned test corpus before implementing retrieval.

Include nested headings, fenced code, lists, tables, front matter, exact identifiers, empty files, malformed Markdown, missing local references, and deliberately conflicting and non-conflicting examples.

| Area | Required evidence |
| --- | --- |
| Ingestion | Correct extracted content, heading hierarchy, and source locations |
| Chunking | No silent content loss; oversized blocks handled explicitly |
| Index lifecycle | Failed builds preserve the prior generation; refresh removes deleted content |
| Retrieval | Recall@k and MRR for lexical, semantic, and hybrid modes on the same labeled queries |
| Performance | Indexing time, retrieval latency distribution, and peak memory on declared hardware/corpus |
| RAG | Citation validity, claim support, and appropriate handling of insufficient evidence |
| Analysis | Check-specific precision/recall and reviewer burden |
| Agents | Baseline comparison, bounded termination, source immutability, and enforced tool scope |
| Offline operation | Indexing/search work without network access after model provisioning |

Use held-out queries for final comparison rather than tuning and reporting on the same examples. Record model revision, retrieval settings, chunking settings, corpus version, and hardware with measurements.

Numeric quality and resource thresholds remain an approval item. This document does not claim achieved benchmarks.

## 13. Key Trade-offs

| Decision | Benefit | Cost or limitation |
| --- | --- | --- |
| CLI-first, single application | Low operational complexity | No initial browser-based experience or concurrent multi-user service |
| SQLite plus ChromaDB | Separate lexical and semantic capabilities | Requires explicit cross-store generation management |
| Full index rebuild initially | Simple, consistent refresh behavior | Higher refresh cost and temporary disk usage |
| Structure-aware chunking | Better preservation of context | More parsing complexity; still constrained by model input limits |
| RRF for hybrid retrieval | Combines rankings without raw-score normalization | May not outperform individual retrieval modes |
| Local model inference | Offline operation and local data handling | Hardware limits and model provisioning requirements |
| Read-only agents with patch export | Strong review boundary | Engineer must review and apply changes separately |
| Evidence-backed hypotheses in analysis | Avoids overclaiming uncertain problems | Requires human review and contextual judgment |

## 14. Delivery Sequence

| Step | Deliverable | Prerequisite |
| --- | --- | --- |
| 1 | Ingestion requirements, source-boundary rules, and representative corpus | HLD scope agreement |
| 2 | Tested Markdown ingestion and structured records | Step 1 |
| 3 | Tested structure-aware chunking | Step 2 |
| 4 | SQLite persistence, generation lifecycle, and keyword search | Step 3 |
| 5 | Local embeddings and ChromaDB retrieval | Step 4 plus model selection |
| 6 | Hybrid retrieval and comparative evaluation | Steps 4 and 5 |
| 7 | Optional cited answers | Retrieval baseline plus local answer-model selection |
| 8 | Deterministic documentation checks and finding reports | Stable ingestion/indexing and analysis test cases |
| 9 | Semantic comparison checks | Step 8 plus evaluated semantic retrieval |
| 10 | Bounded agent investigation and patch export | Stable evidence/retrieval interfaces, model selection, and scope/budget tests |

Documentation analysis and agents do not inherently require the optional answer-generation feature. They reuse the evidence foundation; their own model-dependent capabilities are explicit.

## 15. Decisions Before Low-Level Design

The following remain open:

1. Target hardware, representative corpus size, and numeric acceptance thresholds.
2. Supported Markdown dialect, parser, front-matter rules, and heading-anchor convention.
3. File-size limits, text encoding, exclusions, and recoverable parsing behavior.
4. Chunk size, overlap, oversized-block handling, and embedding context construction.
5. Embedding model/revision, license, input limits, and provisioning process.
6. FTS5 tokenization and identifier-query behavior.
7. CLI command names, configuration format, and machine-readable result schemas.
8. Local answer/agent model and runtime, if those optional capabilities are enabled.
9. Analysis check defaults, available metadata, and user-provided coverage expectations.
10. Investigation budgets, artifact retention, and review workflow.

**Next action:** Agree on this architecture, then design the ingestion milestone in detail before writing implementation code.

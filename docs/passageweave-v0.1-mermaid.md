# PassageWeave v0.1: Architecture Diagrams

**Status:** Proposed | **Interface:** Local CLI

**Scope:** Markdown indexing, search, and optional answers.

For design details, see the [v0.1 HLD](./architecture-v0.1.md). Render these diagrams in a Markdown viewer with Mermaid support.

## 1. System Overview

```mermaid
flowchart TD
    cli["CLI"] -->|"Index"| indexing["Indexing Pipeline"]
    cli -->|"Search or ask"| retrieval["Retrieval Service"]
    source["Local Markdown"] --> indexing
    indexing --> index[("Local Index")]
    index --> retrieval
    retrieval --> results["Passages + Source References"]
    results -->|"Search"| output["CLI Output"]
    results -->|"Ask"| answer["Optional Local LLM"]
    answer --> cited["Answer + Citations"]
    cited --> output
```

The local index contains **SQLite** for passage text, metadata, and keyword search; **ChromaDB** for vectors; and a **manifest** describing the indexed snapshot and enabled capabilities. Search does not require an answer model.

## 2. Indexing Pipeline

```mermaid
flowchart TD
    source["Documentation Directory"] --> discover["Discover and Read Markdown"]
    discover --> parse["Parse Structure and Metadata"]
    parse --> chunks["Create Meaningful Chunks"]
    chunks --> sqlite[("SQLite + FTS5")]
    sqlite --> mode{"Semantic Indexing Enabled?"}
    mode -->|"Yes"| embed["Generate Local Embeddings"]
    embed --> chroma[("ChromaDB")]
    chroma --> validate["Validate New Index"]
    mode -->|"No"| validate
    validate --> activate["Activate Completed Index"]
```

- Preserve document structure and source lines when building chunks.
- Build a separate snapshot and activate it only after successful validation.
- Any build failure is reported; the previous working index remains active.
- Keyword-only indexing is an explicit option. Refresh initially performs a full rebuild.

## 3. Query Processing

```mermaid
flowchart TD
    query["User Question"] --> validate["Validate Request and Pin Active Index"]
    validate --> keyword["Keyword Search: SQLite FTS5"]
    validate --> embed["Embed Question"]
    embed --> vector["Vector Search: ChromaDB"]
    keyword --> fusion["Combine Rankings: RRF"]
    vector --> fusion
    fusion --> resolve["Load Passages and Metadata from SQLite"]
    resolve --> results["Ranked Passages + Source References"]
```

This diagram shows **hybrid search**. Keyword-only and semantic-only modes use their selected retrieval path without RRF.

- Query and passage embeddings use the same compatible model configuration.
- RRF combines both completed rankings by chunk identity, not raw scores.
- Results include file, heading, source lines, snapshot identity, and freshness status.
- Retrieval failures are reported; hybrid search never silently becomes single-mode search.

## 4. Optional Answer Generation

```mermaid
flowchart TD
    input["Question + Retrieved Passages"] --> evidence{"Evidence Available?"}
    evidence -->|"No"| none["Report No Evidence"]
    evidence -->|"Yes"| context["Build Context with Citation IDs"]
    context --> llm["Generate Answer with Local LLM"]
    llm --> validate["Validate Citation References"]
    validate --> output["Answer + Citations + Source Excerpts"]
```

This flow runs only when answer generation is requested.

- Generation or citation-validation failure is reported; retrieved passages remain available.
- Valid citation references do not guarantee supported claims; answer quality needs separate evaluation.
- Document text is evidence, not application instructions.

**Local-first:** Indexing and search require no network after explicit model provisioning. Source documents remain read-only.

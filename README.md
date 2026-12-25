# PassageWeave

**Local hybrid retrieval and question answering with cited evidence.**

PassageWeave is a Python command-line RAG project for Markdown documentation.
It combines SQLite keyword search with local MiniLM embeddings and ChromaDB,
then uses an explicitly selected local Ollama model to generate cited answers.
No model training or hosted inference is required.

## Features

- Markdown discovery, section-aware chunking and source line ranges.
- Incremental keyword indexing and immutable semantic index generations.
- Keyword, semantic and hybrid search using reciprocal rank fusion.
- Bounded answer context, structured claims, source citations and abstentions.
- Retrieval evaluation and reproducible answer-review experiments.
- Experimental draft relevance selection and local answer correction.

## Quick start

Create and activate a virtual environment, then install the package:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Keyword search works without an embedding model or Ollama:

```sh
python -m passageweave index examples/search-cases/documents
python -m passageweave search "retry"
```

For hybrid retrieval, explicitly provision the pinned embedding model:

```sh
python -m passageweave setup-model
python -m passageweave index examples/search-cases/documents --semantic
python -m passageweave search "retry" --mode hybrid
```

Install Ollama separately. Configure its server with cloud disabled, then start
it and explicitly download an answer model:

```sh
OLLAMA_NO_CLOUD=1 ollama serve
```

In another terminal:

```sh
ollama pull qwen3.5:4b
python -m passageweave ask "How are retries handled?" --model qwen3.5:4b
```

Model downloads are explicit. Normal indexing, search and answering never
download models or fall back to hosted inference. Runtime data is stored under
`.passageweave/`; it is not included in this repository or the source ZIP.

## Validation and limitations

Run the automated tests:

```sh
python -m unittest -q
```

The archived final development evaluation matched all 28 expected statuses.
All four synthetic stress cases passed evidence review. Typer review found
47 fully supported and five partially supported claims; only 15 of 18 positive
answers fully covered their required facts.

These are AI-assisted reviews of development cases, not independent accuracy
certification. Valid citation IDs do not guarantee factual support. Check the
source excerpts before relying on an answer. `--verify-answer` remains
experimental; the default is one-pass generation.

The engineering scope is a local CLI MVP, not a production service or a
guarantee of correct answers. The rename does not turn archived results into
new evaluation runs.

## Project layout

- `src/passageweave/` — ingestion, indexing, retrieval, evaluation and answers.
- `tests/` — automated regression tests.
- `examples/` — sample corpora, evaluation datasets and local runners.
- `docs/` — architecture notes and the [detailed CLI guide](docs/cli-guide.md).
- [evaluation-results/](evaluation-results/README.md) — archived experiments and review limitations.

Imported MkDocs and Typer documentation retains its original licenses and
provenance alongside the example corpora. Historical report contents and
serialized schema identifiers retain their original names for traceability.

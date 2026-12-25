import argparse
import json
from pathlib import Path
import sqlite3
import sys

from chromadb.errors import ChromaError

from passageweave.chunking import Chunk, chunk_document
from passageweave.discovery import discover_markdown
from passageweave.ingestion.loader import load_markdown_files
from passageweave.ingestion.models import Document
from passageweave.parsing import parse_document
from passageweave.storage import search_index, update_index


def _print_blocks(document: Document) -> None:
    for block in parse_document(document):
        heading_path = " / ".join(block.heading_path)
        context = f" [{heading_path}]" if heading_path else ""
        print(
            f"  {block.kind}: lines {block.start_line}-{block.end_line}"
            f"{context}"
        )


def _print_chunks(document: Document, max_chars: int) -> None:
    for chunk in chunk_document(document, max_chars=max_chars):
        heading_path = " / ".join(chunk.heading_path)
        context = f" [{heading_path}]" if heading_path else ""
        warning = " [oversized]" if chunk.oversized else ""
        print(
            f"  Chunk: lines {chunk.start_line}-{chunk.end_line}"
            f", {len(chunk.content)} characters{context}{warning}"
        )


def _positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def _add_document_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--max-chars",
        type=_positive_int,
        default=1500,
        help="Soft chunk size target in characters (default: 1500).",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Search local Markdown documents.")
    commands = parser.add_subparsers(dest="command", required=True)

    inspect_parser = commands.add_parser("inspect", help="Inspect Markdown documents.")
    _add_document_arguments(inspect_parser)
    inspect_parser.add_argument(
        "--blocks",
        action="store_true",
        help="Show Markdown block types, source line ranges, and heading paths.",
    )
    inspect_parser.add_argument(
        "--chunks",
        action="store_true",
        help="Show chunk source ranges, character counts, and heading paths.",
    )
    inspect_parser.set_defaults(handler=_inspect_documents)

    model_parser = commands.add_parser(
        "setup-model", help="Download and verify the pinned local embedding model."
    )
    model_parser.add_argument(
        "--cache-dir", type=Path, default=Path(".passageweave/models")
    )
    model_parser.set_defaults(handler=_setup_model)

    index_parser = commands.add_parser("index", help="Build a keyword or semantic index.")
    _add_document_arguments(index_parser)
    index_parser.add_argument(
        "--database", type=Path, help="Keyword database (default: .passageweave/index.sqlite3)."
    )
    index_parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Reindex every document instead of skipping unchanged files.",
    )
    index_parser.add_argument(
        "--semantic", action="store_true", help="Build and activate a full semantic generation."
    )
    _add_semantic_arguments(index_parser)
    index_parser.set_defaults(handler=_index_documents)

    search_parser = commands.add_parser("search", help="Search keyword, semantic, or hybrid passages.")
    search_parser.add_argument("query")
    search_parser.add_argument(
        "--database", type=Path, help="Keyword database (default: .passageweave/index.sqlite3)."
    )
    search_parser.add_argument(
        "--limit", type=_positive_int, default=5, help="Result count, from 1 to 100."
    )
    search_parser.add_argument("--mode", choices=("keyword", "semantic", "hybrid"), default="keyword")
    _add_semantic_arguments(search_parser)
    search_parser.add_argument(
        "--include-stop-words",
        action="store_true",
        help="Search all query words, including common English words (not an exact phrase).",
    )
    search_parser.set_defaults(handler=_search_documents)

    evaluate_parser = commands.add_parser(
        "evaluate", help="Compare keyword/semantic/hybrid retrieval against labeled passages."
    )
    evaluate_parser.add_argument("dataset", type=Path)
    _add_semantic_arguments(evaluate_parser)
    evaluate_parser.add_argument("--k", type=_positive_int, default=5)
    evaluate_parser.add_argument("--json", action="store_true", help="Print a JSON report.")
    evaluate_parser.set_defaults(handler=_evaluate)

    ask_parser = commands.add_parser("ask", help="Generate a cited answer using hybrid evidence and local Ollama.")
    ask_parser.add_argument("question")
    ask_parser.add_argument("--model", required=True, help="Explicitly provisioned local Ollama model.")
    _add_semantic_arguments(ask_parser)
    ask_parser.add_argument("--limit", type=_positive_int, default=5, help="Retrieved passages, from 1 to 100.")
    ask_parser.add_argument("--context-tokens", type=_positive_int, default=8192)
    ask_parser.add_argument("--max-output-tokens", type=_positive_int, default=512)
    ask_parser.add_argument("--timeout", type=_positive_int, default=120, help="Timeout per Ollama request, in seconds.")
    ask_parser.add_argument("--json", action="store_true", help="Print a JSON answer/evidence report.")
    ask_parser.add_argument(
        "--verify-answer", action="store_true",
        help="Experimental draft relevance selection, retrieval and local correction; uses extra context/time.",
    )
    ask_parser.set_defaults(handler=_ask)
    return parser


def _add_semantic_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--index-dir", type=Path, help="Semantic index directory (default: .passageweave/semantic)."
    )
    parser.add_argument(
        "--cache-dir", type=Path, help="Local model cache (default: .passageweave/models)."
    )


def _validate_search_mode(arguments: argparse.Namespace, semantic: bool) -> None:
    if semantic and arguments.database is not None:
        raise ValueError("--database is keyword-only; use --index-dir for semantic/hybrid operations.")
    if not semantic and (arguments.index_dir is not None or arguments.cache_dir is not None):
        raise ValueError("--index-dir and --cache-dir require semantic or hybrid mode.")


def _setup_model(arguments: argparse.Namespace) -> None:
    from passageweave.embeddings import EmbeddingModel, setup_model

    directory = setup_model(arguments.cache_dir)
    model = EmbeddingModel(arguments.cache_dir)
    print(
        f"Embedding model ready: {model.dimension} dimensions, "
        f"{model.max_tokens} token limit.\nSnapshot: {directory}"
    )


def _evaluate(arguments: argparse.Namespace) -> None:
    from passageweave.embeddings import DEFAULT_MODEL_CACHE
    from passageweave.evaluation import evaluate_retrieval, format_report
    from passageweave.semantic import DEFAULT_INDEX_DIRECTORY

    report = evaluate_retrieval(
        arguments.dataset,
        arguments.index_dir or DEFAULT_INDEX_DIRECTORY,
        cache_directory=arguments.cache_dir or DEFAULT_MODEL_CACHE,
        k=arguments.k,
    )
    print(json.dumps(report, indent=2) if arguments.json else format_report(report))


def _inspect_documents(arguments: argparse.Namespace) -> None:
    documents = load_markdown_files(arguments.directory)

    for document in documents:
        print(f"{document.path}: {len(document.content)} characters")
        print(f"  Title: {document.title}")
        print(f"  Source: {document.source}")
        print(f"  Extension: {document.extension}")
        if arguments.blocks:
            _print_blocks(document)
        if arguments.chunks:
            _print_chunks(document, max_chars=arguments.max_chars)

    print(f"\nLoaded {len(documents)} Markdown documents.")


def _ask(arguments: argparse.Namespace) -> None:
    from passageweave.answers import answer_report, ask, format_answer
    from passageweave.embeddings import DEFAULT_MODEL_CACHE
    from passageweave.semantic import DEFAULT_INDEX_DIRECTORY

    result = ask(
        arguments.question,
        arguments.index_dir or DEFAULT_INDEX_DIRECTORY,
        model_name=arguments.model,
        cache_directory=arguments.cache_dir or DEFAULT_MODEL_CACHE,
        limit=arguments.limit,
        context_tokens=arguments.context_tokens,
        max_output_tokens=arguments.max_output_tokens,
        timeout=arguments.timeout,
        verify_answer=arguments.verify_answer,
    )
    print(json.dumps(answer_report(result), indent=2) if arguments.json else format_answer(result))
    if result.status == "failed":
        raise SystemExit(1)


def _index_documents(arguments: argparse.Namespace) -> None:
    _validate_search_mode(arguments, arguments.semantic)
    if arguments.semantic:
        from passageweave.embeddings import DEFAULT_MODEL_CACHE
        from passageweave.semantic import DEFAULT_INDEX_DIRECTORY, build_semantic_index

        generation = build_semantic_index(
            arguments.directory,
            arguments.index_dir or DEFAULT_INDEX_DIRECTORY,
            cache_directory=arguments.cache_dir or DEFAULT_MODEL_CACHE,
            max_chars=arguments.max_chars,
        )
        print(
            f"Activated semantic generation {generation.generation_id}: "
            f"{generation.document_count} Markdown documents, "
            f"{generation.chunk_count} chunks, {generation.vector_count} vectors."
        )
        return
    if arguments.directory.is_symlink():
        raise ValueError("The source directory must not be a symbolic link.")
    source_root = arguments.directory.resolve(strict=True)
    paths = discover_markdown(source_root)
    database = arguments.database or Path(".passageweave/index.sqlite3")
    count = update_index(
        database,
        paths,
        source_root=source_root,
        max_chars=arguments.max_chars,
        rebuild=arguments.rebuild,
    )
    print(
        f"Indexed {len(paths)} Markdown documents, {count} chunks "
        f"into {database.resolve()}."
    )


def _search_documents(arguments: argparse.Namespace) -> None:
    semantic = arguments.mode in ("semantic", "hybrid")
    _validate_search_mode(arguments, semantic)
    if semantic:
        if arguments.include_stop_words:
            raise ValueError("--include-stop-words is keyword-only.")
        from passageweave.embeddings import DEFAULT_MODEL_CACHE
        from passageweave.semantic import DEFAULT_INDEX_DIRECTORY, search_semantic_index

        if arguments.mode == "hybrid":
            from passageweave.hybrid import search_hybrid_index

            hybrid_results = search_hybrid_index(
                arguments.query,
                arguments.index_dir or DEFAULT_INDEX_DIRECTORY,
                cache_directory=arguments.cache_dir or DEFAULT_MODEL_CACHE,
                limit=arguments.limit,
            )
            if hybrid_results:
                print(f"Generation: {hybrid_results[0].generation_id}")
            _print_results(
                [(result.chunk, result.score) for result in hybrid_results],
                "RRF score (higher is better; not confidence)",
            )
            return
        semantic_results = search_semantic_index(
            arguments.query,
            arguments.index_dir or DEFAULT_INDEX_DIRECTORY,
            cache_directory=arguments.cache_dir or DEFAULT_MODEL_CACHE,
            limit=arguments.limit,
        )
        if semantic_results:
            print(f"Generation: {semantic_results[0].generation_id}")
        _print_results(
            [(result.chunk, result.distance) for result in semantic_results], "Cosine distance"
        )
        return
    database = arguments.database or Path(".passageweave/index.sqlite3")
    if not database.is_file():
        raise FileNotFoundError("Index not found. Run 'python -m passageweave index <directory>' first.")
    results = search_index(
        database,
        arguments.query,
        limit=arguments.limit,
        include_stop_words=arguments.include_stop_words,
    )
    _print_results([(result.chunk, result.score) for result in results], "BM25")


def _print_results(results: list[tuple[Chunk, float]], score_label: str) -> None:
    if not results:
        print("No matching passages.")
        return
    for number, (chunk, score) in enumerate(results, start=1):
        heading_path = " / ".join(chunk.heading_path)
        context = f" [{heading_path}]" if heading_path else ""
        warning = " [oversized]" if chunk.oversized else ""
        print(f"{number}. {chunk.path}:{chunk.start_line}-{chunk.end_line}{context}{warning}")
        print(f"   {score_label}: {score:.6g}")
        print(chunk.content.rstrip())
        print()


def main() -> None:
    parser = _build_parser()
    command_line = sys.argv[1:]
    if command_line and command_line[0] not in {
        "inspect", "index", "search", "setup-model", "evaluate", "ask", "-h", "--help"
    }:
        command_line = ["inspect", *command_line]
    arguments = parser.parse_args(command_line)
    try:
        arguments.handler(arguments)
    except (OSError, ValueError, sqlite3.Error, ChromaError) as error:
        parser.exit(1, f"passageweave: {error}\n")


if __name__ == "__main__":
    main()

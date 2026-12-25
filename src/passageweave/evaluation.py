from collections.abc import Sequence
from contextlib import closing
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import platform
import re
import sqlite3
from time import perf_counter

from passageweave.chunking import Chunk
from passageweave.embeddings import DEFAULT_MODEL_CACHE
from passageweave.hybrid import DEFAULT_CANDIDATES, RRF_CONSTANT, search_hybrid
from passageweave.semantic import DEFAULT_INDEX_DIRECTORY, open_semantic_index
from passageweave.storage import iter_index_chunks, search_index


@dataclass(frozen=True)
class Passage:
    path: str
    start_line: int
    end_line: int


@dataclass(frozen=True)
class LabeledQuery:
    id: str
    query: str
    relevant_passages: tuple[Passage, ...]


@dataclass(frozen=True)
class Dataset:
    name: str
    split: str
    sha256: str
    corpus: dict[str, str]
    queries: tuple[LabeledQuery, ...]


@dataclass(frozen=True)
class QueryScore:
    recall: float
    reciprocal_rank: float
    first_relevant_rank: int | None


def _relative_path(value: object) -> str:
    if (
        not isinstance(value, str) or not value
        or "\\" in value
        or PurePosixPath(value).is_absolute()
        or any(part in ("", ".", "..") for part in value.split("/"))
    ):
        raise ValueError("Dataset paths must be canonical relative POSIX paths.")
    return value


def load_dataset(path: Path) -> Dataset:
    raw = path.read_bytes()
    data = json.loads(raw)
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int:
        raise ValueError("Dataset must be an object with schema_version 1.")
    if data["schema_version"] != 1:
        raise ValueError("Unsupported evaluation dataset schema_version.")
    name = data.get("name")
    split = data.get("split")
    if not isinstance(name, str) or not name.strip() or split not in ("development", "held-out"):
        raise ValueError("Dataset requires a name and split: development or held-out.")
    corpus = data.get("corpus")
    if not isinstance(corpus, dict) or not corpus:
        raise ValueError("Dataset must contain nonempty corpus fingerprints.")
    for relative, fingerprint in corpus.items():
        _relative_path(relative)
        if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
            raise ValueError(f"Invalid corpus SHA-256 for {relative}.")
    rows = data.get("queries")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Dataset must contain at least one labeled query.")
    queries: list[LabeledQuery] = []
    ids: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each labeled query must be an object.")
        query_id = row.get("id")
        query = row.get("query")
        if not isinstance(query_id, str) or not query_id.strip() or query_id in ids:
            raise ValueError("Query IDs must be nonempty and unique.")
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"Query {query_id} must have nonempty query text.")
        labels = row.get("relevant_passages")
        if not isinstance(labels, list) or not labels:
            raise ValueError(f"Query {query_id} must have relevant passage labels.")
        relevant: list[Passage] = []
        for label in labels:
            if not isinstance(label, dict):
                raise ValueError(f"Invalid passage label for {query_id}.")
            relative = _relative_path(label.get("path"))
            start = label.get("start_line")
            end = label.get("end_line")
            if (
                type(start) is not int or type(end) is not int
                or not 1 <= start <= end or relative not in corpus
            ):
                raise ValueError(f"Invalid passage range/path for {query_id}.")
            relevant.append(Passage(relative, start, end))
        if len(set(relevant)) != len(relevant):
            raise ValueError(f"Duplicate passage labels for {query_id}.")
        ids.add(query_id)
        queries.append(LabeledQuery(query_id, query, tuple(relevant)))
    return Dataset(name, split, hashlib.sha256(raw).hexdigest(), corpus, tuple(queries))


def score_ranking(
    retrieved: Sequence[Passage], relevant: Sequence[Passage], k: int
) -> QueryScore:
    if type(k) is not int or not 1 <= k <= 100:
        raise ValueError("k must be an integer between 1 and 100.")
    expected = set(relevant)
    if not expected:
        raise ValueError("Recall requires at least one relevant passage.")
    # Window duplicates must not consume ranks or inflate recall.
    ranked = list(dict.fromkeys(retrieved))[:k]
    first = next(
        (rank for rank, passage in enumerate(ranked, 1) if passage in expected), None
    )
    return QueryScore(
        len(set(ranked) & expected) / len(expected),
        1.0 / first if first is not None else 0.0,
        first,
    )


def _passage(chunk: Chunk, root: Path) -> Passage:
    try:
        relative = chunk.path.relative_to(root).as_posix()
    except ValueError as error:
        raise ValueError("Indexed passage lies outside the recorded source root.") from error
    return Passage(relative, chunk.start_line, chunk.end_line)


def evaluate_retrieval(
    dataset_path: Path,
    index_directory: Path = DEFAULT_INDEX_DIRECTORY,
    *,
    cache_directory: Path = DEFAULT_MODEL_CACHE,
    k: int = 5,
) -> dict[str, object]:
    if type(k) is not int or not 1 <= k <= 100:
        raise ValueError("k must be an integer between 1 and 100.")
    dataset = load_dataset(dataset_path)
    index = open_semantic_index(index_directory, cache_directory=cache_directory)
    source_root = index.manifest.get("source_root")
    if not isinstance(source_root, str) or not Path(source_root).is_absolute():
        raise ValueError("Index manifest has no valid source root.")
    root = Path(source_root)
    with closing(sqlite3.connect(
        index.database.as_uri() + "?mode=ro", uri=True
    )) as connection:
        corpus = {
            Path(path).relative_to(root).as_posix(): fingerprint
            for path, fingerprint in connection.execute("SELECT path, content_hash FROM documents")
        }
    if corpus != dataset.corpus:
        raise ValueError(
            "Indexed corpus does not match dataset fingerprints. Build the labeled corpus "
            "with 'index <directory> --semantic' and the same --index-dir."
        )
    indexed = {_passage(chunk, root) for _, chunk in iter_index_chunks(index.database)}
    for query in dataset.queries:
        if not set(query.relevant_passages) <= indexed:
            raise ValueError(
                f"Labels for {query.id} do not match indexed passage boundaries. "
                "Use the dataset's chunk settings or update its labels."
            )
    modes: dict[str, object] = {}
    for mode in ("keyword", "semantic", "hybrid"):
        rows: list[dict[str, object]] = []
        scores: list[QueryScore] = []
        elapsed_times: list[float] = []
        for query in dataset.queries:
            start = perf_counter()
            if mode == "keyword":
                chunks = [
                    result.chunk for result in search_index(index.database, query.query, limit=k)
                ]
            elif mode == "semantic":
                chunks = [result.chunk for result in index.search(query.query, limit=k)]
            else:
                chunks = [result.chunk for result in search_hybrid(index, query.query, limit=k)]
            elapsed = (perf_counter() - start) * 1000
            retrieved = list(dict.fromkeys(_passage(chunk, root) for chunk in chunks))
            score = score_ranking(retrieved, query.relevant_passages, k)
            scores.append(score)
            elapsed_times.append(elapsed)
            rows.append({
                "id": query.id,
                "query": query.query,
                "relevant_passages": [asdict(passage) for passage in query.relevant_passages],
                "retrieved_passages": [asdict(passage) for passage in retrieved],
                **asdict(score),
                "elapsed_ms": elapsed,
            })
        modes[mode] = {
            "recall_at_k": sum(score.recall for score in scores) / len(scores),
            "mrr_at_k": sum(score.reciprocal_rank for score in scores) / len(scores),
            "mean_query_ms": sum(elapsed_times) / len(elapsed_times),
            "queries": rows,
        }
    return {
        "schema_version": 1,
        "status": "complete",
        "dataset": {"name": dataset.name, "split": dataset.split, "sha256": dataset.sha256},
        "k": k,
        "query_count": len(dataset.queries),
        "generation": dict(index.manifest),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
        },
        "timing_scope": "Query retrieval only; model/index setup excluded; no warm-up.",
        "keyword_include_stop_words": False,
        "hybrid_settings": {
            "candidate_depth_per_method": max(DEFAULT_CANDIDATES, k),
            "rrf_constant": RRF_CONSTANT,
            "weights": {"keyword": 1, "semantic": 1},
            "tie_break": "source path, start line, end line",
        },
        "modes": modes,
    }


def format_report(report: dict[str, object]) -> str:
    k = report["k"]
    modes = report["modes"]
    generation = report["generation"]
    dataset = report["dataset"]
    if (
        not isinstance(modes, dict) or not isinstance(generation, dict)
        or not isinstance(dataset, dict)
    ):
        raise ValueError("Invalid evaluation report.")
    lines = [
        f"Dataset: {dataset['name']} ({dataset['split']})",
        f"Generation: {generation['generation_id']}",
        f"Queries: {report['query_count']}",
        f"Mode       Recall@{k}  MRR@{k}",
    ]
    for mode, summary in modes.items():
        lines.append(
            f"{mode:<10} {summary['recall_at_k']:.4f}    {summary['mrr_at_k']:.4f}"
        )
    lines.append("\nFirst relevant passage rank (- = not found within k):")
    for mode, summary in modes.items():
        for query in summary["queries"]:
            rank = query["first_relevant_rank"]
            lines.append(f"  {mode:<8} {query['id']}: {rank if rank is not None else '-'}")
    if dataset["split"] == "development":
        lines.append("\nDevelopment labels are not an independent quality benchmark.")
    lines.append("Query timings exclude model/index setup; no warm-up or performance target.")
    return "\n".join(lines)

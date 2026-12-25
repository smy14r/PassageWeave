from collections.abc import Mapping
from contextlib import closing
from dataclasses import asdict, dataclass
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from passageweave.chunking import Chunk
from passageweave.discovery import discover_markdown
from passageweave.embeddings import DEFAULT_MODEL_CACHE, EmbeddingModel
from passageweave.storage import get_index_chunks, iter_index_chunks, update_index
from passageweave.vector_storage import VectorMatch, VectorStore


DEFAULT_INDEX_DIRECTORY = Path(".passageweave/semantic")
_COLLECTION = "passages"
_GENERATION_PATTERN = re.compile(r"[0-9a-f]{32}")


@dataclass(frozen=True)
class Generation:
    generation_id: str
    document_count: int
    chunk_count: int
    vector_count: int


@dataclass(frozen=True)
class SemanticResult:
    chunk: Chunk
    distance: float
    generation_id: str


def _write_json(path: Path, data: object) -> None:
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, sort_keys=True, indent=2)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())


def _read_json(path: Path) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid index metadata in {path}; rebuild the semantic index.")
    return data


def _signature(generation_id: str, embedding: object) -> str:
    return json.dumps(
        {"generation_id": generation_id, "embedding": embedding}, sort_keys=True
    )


def _validate_generation(
    directory: Path, manifest: Mapping[str, object], store: VectorStore, *, mappings: bool
) -> None:
    database = directory / "index.sqlite3"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        stored = connection.execute("SELECT manifest FROM semantic_generation").fetchone()
        if stored is None or json.loads(stored[0]) != manifest:
            raise ValueError("SQLite generation metadata does not match the manifest.")
        for table, field in (
            ("documents", "document_count"),
            ("chunks", "chunk_count"),
            ("vector_windows", "vector_count"),
        ):
            count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            if count != manifest[field]:
                raise ValueError(f"Semantic index {field} does not match the manifest.")
        if store.count() != manifest["vector_count"]:
            raise ValueError("ChromaDB vector count does not match the manifest.")
        if not mappings:
            return
        if connection.execute(
            "SELECT 1 FROM chunks WHERE id NOT IN "
            "(SELECT chunk_id FROM vector_windows) LIMIT 1"
        ).fetchone():
            raise ValueError("Some passages have no embedding windows.")
        seen = 0
        for record_id, chunk_id in store.iter_mappings():
            expected = connection.execute(
                "SELECT chunk_id FROM vector_windows WHERE id = ?", (record_id,)
            ).fetchone()
            if expected != (chunk_id,):
                raise ValueError(f"Invalid vector-to-passage mapping: {record_id}.")
            seen += 1
        if seen != manifest["vector_count"]:
            raise ValueError("ChromaDB returned incomplete vector mappings.")
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("Semantic index has invalid passage references.")


def build_semantic_index(
    source_root: Path,
    index_directory: Path = DEFAULT_INDEX_DIRECTORY,
    *,
    cache_directory: Path = DEFAULT_MODEL_CACHE,
    max_chars: int = 1500,
) -> Generation:
    if max_chars <= 0:
        raise ValueError("max_chars must be greater than zero")
    if source_root.is_symlink():
        raise ValueError("The source directory must not be a symbolic link.")
    source_root = source_root.resolve(strict=True)
    paths = discover_markdown(source_root)
    model = EmbeddingModel(cache_directory)
    index_directory = index_directory.resolve()
    generation_id = uuid4().hex
    directory = index_directory / "generations" / generation_id
    directory.mkdir(parents=True)
    database = directory / "index.sqlite3"
    chunk_count = update_index(
        database, paths, source_root, max_chars=max_chars, rebuild=True
    )
    store = VectorStore(
        directory / "chroma",
        _COLLECTION,
        model.dimension,
        create=True,
        signature=_signature(generation_id, model.signature),
    )
    vector_count = 0
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            "CREATE TABLE vector_windows (id TEXT PRIMARY KEY, "
            "chunk_id INTEGER NOT NULL REFERENCES chunks(id))"
        )
        connection.execute("CREATE INDEX vector_windows_chunk ON vector_windows(chunk_id)")
        connection.execute("CREATE TABLE semantic_generation (manifest TEXT NOT NULL)")
        for chunk_id, chunk in iter_index_chunks(database):
            records = model.embed_chunk(chunk_id, chunk)
            for start in range(0, len(records), store.max_batch_size):
                batch = records[start:start + store.max_batch_size]
                store.add(batch)
                connection.executemany(
                    "INSERT INTO vector_windows VALUES (?, ?)",
                    [(record.id, record.chunk_id) for record in batch],
                )
                vector_count += len(batch)
        generation = Generation(generation_id, len(paths), chunk_count, vector_count)
        manifest = {
            "schema_version": 1,
            **asdict(generation),
            "source_root": str(source_root),
            "max_chars": max_chars,
            "embedding": model.signature,
            "versions": {
                package: version(package)
                for package in ("markdown-it-py", "sentence-transformers", "chromadb")
            },
        }
        connection.execute(
            "INSERT INTO semantic_generation VALUES (?)",
            (json.dumps(manifest, sort_keys=True),),
        )
    _validate_generation(directory, manifest, store, mappings=True)
    _write_json(directory / "manifest.json", manifest)
    temporary = index_directory / f".active-{generation_id}.json"
    try:
        _write_json(temporary, {"generation_id": generation_id})
        os.replace(temporary, index_directory / "active.json")
    finally:
        temporary.unlink(missing_ok=True)
    return generation


@dataclass(frozen=True)
class SemanticIndex:
    """One validated generation and model, reusable across multiple queries."""

    generation_id: str
    directory: Path
    manifest: Mapping[str, object]
    model: EmbeddingModel
    store: VectorStore

    @property
    def database(self) -> Path:
        return self.directory / "index.sqlite3"

    def search(self, query: str, limit: int = 5) -> list[SemanticResult]:
        _validate_query(query, limit)
        vector = self.model.encode_query(query)
        matches: dict[int, VectorMatch] = {}
        while len(matches) < limit:
            candidates = self.store.query(
                vector, limit=limit - len(matches), exclude_chunk_ids=list(matches)
            )
            if not candidates:
                break
            for candidate in candidates:
                previous = matches.get(candidate.chunk_id)
                if previous is None or candidate.distance < previous.distance:
                    matches[candidate.chunk_id] = candidate
        ranked = sorted(matches.values(), key=lambda match: (match.distance, match.chunk_id))
        with closing(sqlite3.connect(
            self.database.as_uri() + "?mode=ro", uri=True
        )) as connection:
            for match in ranked:
                expected = connection.execute(
                    "SELECT chunk_id FROM vector_windows WHERE id = ?", (match.id,)
                ).fetchone()
                if expected != (match.chunk_id,):
                    raise ValueError(f"Invalid vector-to-passage mapping: {match.id}.")
        chunks = get_index_chunks(self.database, matches)
        return [
            SemanticResult(chunks[match.chunk_id], match.distance, self.generation_id)
            for match in ranked
        ]


def _validate_query(query: str, limit: int) -> None:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100")
    if not query.strip():
        raise ValueError("Query must not be empty or whitespace-only.")


def open_semantic_index(
    index_directory: Path = DEFAULT_INDEX_DIRECTORY,
    *,
    cache_directory: Path = DEFAULT_MODEL_CACHE,
) -> SemanticIndex:
    index_directory = index_directory.resolve()
    active = index_directory / "active.json"
    if not active.is_file():
        raise FileNotFoundError(
            "Semantic index not found. Run 'python -m passageweave index <directory> "
            "--semantic' with the same --index-dir first."
        )
    generation_id = _read_json(active).get("generation_id")
    if not isinstance(generation_id, str) or not _GENERATION_PATTERN.fullmatch(generation_id):
        raise ValueError("Invalid active semantic generation; rebuild the semantic index.")
    directory = index_directory / "generations" / generation_id
    manifest = _read_json(directory / "manifest.json")
    if (
        type(manifest.get("schema_version")) is not int
        or manifest.get("schema_version") != 1
        or manifest.get("generation_id") != generation_id
    ):
        raise ValueError("Invalid semantic manifest; rebuild the semantic index.")
    for field in ("document_count", "chunk_count", "vector_count"):
        value = manifest.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"Invalid {field} in semantic manifest.")
    model = EmbeddingModel(cache_directory)
    signature = _signature(generation_id, model.signature)
    if _signature(generation_id, manifest.get("embedding")) != signature:
        raise ValueError("Embedding model/settings mismatch; rebuild the semantic index.")
    store = VectorStore(
        directory / "chroma", _COLLECTION, model.dimension, signature=signature
    )
    _validate_generation(directory, manifest, store, mappings=False)
    return SemanticIndex(generation_id, directory, manifest, model, store)


def search_semantic_index(
    query: str,
    index_directory: Path = DEFAULT_INDEX_DIRECTORY,
    *,
    cache_directory: Path = DEFAULT_MODEL_CACHE,
    limit: int = 5,
) -> list[SemanticResult]:
    _validate_query(query, limit)
    return open_semantic_index(
        index_directory, cache_directory=cache_directory
    ).search(query, limit)

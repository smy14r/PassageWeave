from collections.abc import Iterator, Sequence
from dataclasses import dataclass
import math
from numbers import Real
from pathlib import Path

import chromadb
from chromadb.config import Settings


@dataclass(frozen=True)
class VectorRecord:
    id: str
    chunk_id: int
    embedding: tuple[float, ...]


@dataclass(frozen=True)
class VectorMatch:
    id: str
    chunk_id: int
    distance: float


class VectorStore:
    """Store supplied vectors in a single generation's ChromaDB collection."""

    def __init__(
        self,
        directory: Path,
        collection_name: str,
        dimension: int,
        *,
        create: bool = False,
        signature: str | None = None,
    ) -> None:
        if isinstance(dimension, bool) or not isinstance(dimension, int) or dimension <= 0:
            raise ValueError("dimension must be a positive integer")
        directory = directory.resolve()
        if not create and not (directory / "chroma.sqlite3").is_file():
            raise FileNotFoundError(f"ChromaDB storage not found: {directory}")

        self._client = chromadb.PersistentClient(
            path=str(directory), settings=Settings(anonymized_telemetry=False)
        )
        self._dimension = dimension
        if create:
            metadata: dict[str, str | int] = {
                "docpilot_schema": 1, "dimension": dimension
            }
            if signature is not None:
                metadata["signature"] = signature
            self._collection = self._client.create_collection(
                name=collection_name,
                embedding_function=None,
                configuration={"hnsw": {"space": "cosine"}},
                metadata=metadata,
            )
        else:
            self._collection = self._client.get_collection(
                name=collection_name, embedding_function=None
            )
            metadata = self._collection.metadata
            if not metadata or metadata.get("docpilot_schema") != 1:
                raise ValueError("Collection is not a compatible PassageWeave vector index.")
            if metadata.get("dimension") != dimension:
                raise ValueError("Vector dimension does not match the stored collection.")
            if signature is not None and metadata.get("signature") != signature:
                raise ValueError("Vector collection signature does not match the generation.")
            hnsw = self._collection.configuration.get("hnsw")
            if hnsw is None or hnsw.get("space") != "cosine":
                raise ValueError("PassageWeave vector collections must use cosine distance.")

    def count(self) -> int:
        return self._collection.count()

    @property
    def max_batch_size(self) -> int:
        return self._client.get_max_batch_size()

    def _normalize(self, embedding: Sequence[float]) -> list[float]:
        if len(embedding) != self._dimension:
            raise ValueError(f"Embedding must have {self._dimension} dimensions.")
        if any(
            isinstance(value, bool) or not isinstance(value, Real)
            or not math.isfinite(value)
            for value in embedding
        ):
            raise ValueError("Embedding values must be finite real numbers.")
        values = [float(value) for value in embedding]
        norm = math.hypot(*values)
        if not math.isfinite(norm) or norm == 0:
            raise ValueError("Embedding must have a finite, nonzero norm.")
        # Normalize before ChromaDB converts values to float32.
        return [value / norm for value in values]

    def add(self, records: Sequence[VectorRecord]) -> None:
        """Insert one bounded batch; existing IDs are errors, not updates."""
        if not records:
            raise ValueError("A vector batch must contain at least one record.")
        if len(records) > self.max_batch_size:
            raise ValueError(f"Vector batch exceeds maximum size {self.max_batch_size}.")
        ids: list[str] = []
        embeddings: list[Sequence[float]] = []
        metadatas: list[chromadb.Metadata] = []
        for record in records:
            if not isinstance(record.id, str) or not record.id.strip():
                raise ValueError("Vector IDs must be nonempty strings.")
            if (
                isinstance(record.chunk_id, bool)
                or not isinstance(record.chunk_id, int)
                or record.chunk_id <= 0
            ):
                raise ValueError("chunk_id must be a positive integer.")
            ids.append(record.id)
            embeddings.append(self._normalize(record.embedding))
            metadatas.append({"chunk_id": record.chunk_id})
        if len(set(ids)) != len(ids):
            raise ValueError("Vector IDs must be unique within a batch.")
        if self._collection.get(ids=ids, include=[])["ids"]:
            raise ValueError("Vector IDs already exist in this collection.")
        self._collection.add(ids=ids, embeddings=embeddings, metadatas=metadatas)

    def iter_mappings(self) -> Iterator[tuple[str, int]]:
        for offset in range(0, self.count(), 1000):
            records = self._collection.get(
                offset=offset, limit=1000, include=["metadatas"]
            )
            metadatas = records["metadatas"]
            if metadatas is None:
                raise ValueError("Vector records have no chunk metadata.")
            for record_id, metadata in zip(records["ids"], metadatas, strict=True):
                chunk_id = metadata.get("chunk_id") if metadata is not None else None
                if isinstance(chunk_id, bool) or not isinstance(chunk_id, int) or chunk_id <= 0:
                    raise ValueError(f"Invalid chunk_id in vector record {record_id!r}.")
                yield record_id, chunk_id

    def query(
        self,
        embedding: Sequence[float],
        limit: int = 5,
        *,
        exclude_chunk_ids: Sequence[int] = (),
    ) -> list[VectorMatch]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100")
        vector = self._normalize(embedding)
        count = self.count()
        if count == 0:
            return []
        where: chromadb.Where | None = None
        if exclude_chunk_ids:
            where = {"chunk_id": {"$nin": list(exclude_chunk_ids)}}
        result = self._collection.query(
            query_embeddings=[vector],
            n_results=min(limit, count),
            include=["metadatas", "distances"],
            where=where,
        )
        metadatas = result["metadatas"]
        distances = result["distances"]
        if metadatas is None or distances is None:
            raise RuntimeError("ChromaDB query did not return metadata and distances.")
        matches: list[VectorMatch] = []
        for record_id, metadata, distance in zip(
            result["ids"][0], metadatas[0], distances[0], strict=True
        ):
            chunk_id = metadata.get("chunk_id") if metadata is not None else None
            if isinstance(chunk_id, bool) or not isinstance(chunk_id, int) or chunk_id <= 0:
                raise RuntimeError(f"Invalid chunk_id in vector record {record_id!r}.")
            if not math.isfinite(distance):
                raise RuntimeError(f"Invalid distance for vector record {record_id!r}.")
            matches.append(VectorMatch(record_id, chunk_id, distance))
        return sorted(matches, key=lambda match: (match.distance, match.id))

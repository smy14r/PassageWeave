from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from passageweave.chunking import Chunk
from passageweave.embeddings import DEFAULT_MODEL_CACHE
from passageweave.semantic import DEFAULT_INDEX_DIRECTORY, SemanticIndex, open_semantic_index
from passageweave.storage import search_index


DEFAULT_CANDIDATES = 20
RRF_CONSTANT = 60


@dataclass(frozen=True)
class HybridResult:
    chunk: Chunk
    score: float
    generation_id: str
    keyword_rank: int | None
    semantic_rank: int | None


def fuse_rankings(
    keyword: Sequence[Chunk],
    semantic: Sequence[Chunk],
    generation_id: str,
    limit: int = 5,
) -> list[HybridResult]:
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100")
    passages: dict[tuple[Path, int, int], Chunk] = {}
    ranks: list[dict[tuple[Path, int, int], int]] = []
    for ranking in (keyword, semantic):
        positions: dict[tuple[Path, int, int], int] = {}
        for chunk in ranking:
            key = (chunk.path, chunk.start_line, chunk.end_line)
            if key in passages and passages[key] != chunk:
                raise ValueError("Hybrid candidates disagree on the same source passage.")
            passages[key] = chunk
            if key not in positions:
                positions[key] = len(positions) + 1
        ranks.append(positions)
    results = [
        HybridResult(
            chunk,
            sum(1 / (RRF_CONSTANT + ranking[key]) for ranking in ranks if key in ranking),
            generation_id,
            ranks[0].get(key),
            ranks[1].get(key),
        )
        for key, chunk in passages.items()
    ]
    return sorted(
        results,
        key=lambda result: (
            -result.score,
            result.chunk.path.as_posix(),
            result.chunk.start_line,
            result.chunk.end_line,
        ),
    )[:limit]


def search_hybrid(
    index: SemanticIndex, query: str, limit: int = 5
) -> list[HybridResult]:
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100")
    if not query.strip():
        raise ValueError("Query must not be empty or whitespace-only.")
    depth = max(DEFAULT_CANDIDATES, limit)
    keyword = search_index(index.database, query, limit=depth)
    semantic = index.search(query, limit=depth)
    return fuse_rankings(
        [result.chunk for result in keyword],
        [result.chunk for result in semantic],
        index.generation_id,
        limit,
    )


def search_hybrid_index(
    query: str,
    index_directory: Path = DEFAULT_INDEX_DIRECTORY,
    *,
    cache_directory: Path = DEFAULT_MODEL_CACHE,
    limit: int = 5,
) -> list[HybridResult]:
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100")
    if not query.strip():
        raise ValueError("Query must not be empty or whitespace-only.")
    index = open_semantic_index(index_directory, cache_directory=cache_directory)
    return search_hybrid(index, query, limit)

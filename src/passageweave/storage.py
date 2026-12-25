from collections.abc import Iterable, Iterator
from contextlib import closing
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

from passageweave.chunking import Chunk, chunk_document
from passageweave.ingestion.loader import load_document


_APPLICATION_ID = 0x44504C54
_SCHEMA_VERSION = 4
_APPLICATION_ID_PRAGMA = "PRAGMA application_id"
_USER_VERSION_PRAGMA = "PRAGMA user_version"
_STOP_WORDS = frozenset(
    "a an and are as at be been being by for from in is it of on or "
    "that the this to was were with".split()
)
_WORD_PATTERN = re.compile(r"[^\W_]+(?:[\u0300-\u036f]+[^\W_]*)*")


def _filter_stop_words(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        word = match.group()
        normalized = "".join(
            character for character in unicodedata.normalize("NFD", word)
            if not unicodedata.combining(character)
        ).casefold()
        return "" if normalized in _STOP_WORDS else word

    return _WORD_PATTERN.sub(replace, text)


@dataclass(frozen=True)
class SearchResult:
    chunk: Chunk
    score: float


def _chunk_from_row(row: sqlite3.Row) -> Chunk:
    return Chunk(
        path=Path(row["path"]),
        content=row["content"],
        start_line=row["start_line"],
        end_line=row["end_line"],
        heading_path=tuple(json.loads(row["heading_path"])),
        oversized=bool(row["oversized"]),
    )


def iter_index_chunks(database: Path) -> Iterator[tuple[int, Chunk]]:
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN")
        _validate_database(connection)
        for row in connection.execute("SELECT * FROM chunks ORDER BY id"):
            yield row["id"], _chunk_from_row(row)


def get_index_chunks(database: Path, chunk_ids: Iterable[int]) -> dict[int, Chunk]:
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN")
        _validate_database(connection)
        chunks: dict[int, Chunk] = {}
        for chunk_id in chunk_ids:
            row = connection.execute(
                "SELECT * FROM chunks WHERE id = ?", (chunk_id,)
            ).fetchone()
            if row is None:
                raise ValueError(f"Indexed passage {chunk_id} is missing; rebuild the index.")
            chunks[chunk_id] = _chunk_from_row(row)
        return chunks


def _validate_database(
    connection: sqlite3.Connection, allow_empty: bool = False
) -> None:
    application_id = connection.execute(_APPLICATION_ID_PRAGMA).fetchone()[0]
    version = connection.execute(_USER_VERSION_PRAGMA).fetchone()[0]
    if application_id == _APPLICATION_ID and version in (1, 2, 3, _SCHEMA_VERSION):
        return
    if allow_empty and application_id == 0:
        existing = connection.execute(
            "SELECT name FROM sqlite_master WHERE name NOT GLOB 'sqlite_*' LIMIT 1"
        ).fetchone()
        if existing is None:
            return
    raise ValueError("Database is not a compatible PassageWeave index; choose another path.")


def _prepare_index(connection: sqlite3.Connection) -> None:
    _validate_database(connection, allow_empty=True)
    application_id = connection.execute(_APPLICATION_ID_PRAGMA).fetchone()[0]
    version = connection.execute(_USER_VERSION_PRAGMA).fetchone()[0]
    if application_id == _APPLICATION_ID and version in (1, 2, 3):
        for trigger in ("chunks_ai", "chunks_ad", "chunks_au"):
            connection.execute(f"DROP TRIGGER IF EXISTS {trigger}")
        connection.execute("DROP TABLE chunks_fts")
        connection.execute("DROP TABLE chunks")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY,
            path TEXT NOT NULL,
            content TEXT NOT NULL,
            start_line INTEGER NOT NULL CHECK (start_line >= 1),
            end_line INTEGER NOT NULL CHECK (end_line >= start_line),
            heading_path TEXT NOT NULL,
            oversized INTEGER NOT NULL CHECK (oversized IN (0, 1))
        )
        """
    )
    connection.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
            content, heading_path, content='chunks', content_rowid='id'
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS index_info (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            source_root TEXT NOT NULL,
            max_chars INTEGER NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS documents (
            path TEXT PRIMARY KEY,
            content_hash TEXT NOT NULL
        )
        """
    )
    connection.execute("CREATE INDEX IF NOT EXISTS chunks_path ON chunks(path)")
    connection.execute(
        """
        CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
            INSERT INTO chunks_fts(rowid, content, heading_path)
            VALUES (new.id, new.content, new.heading_path);
        END
        """
    )
    connection.execute(
        """
        CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
            INSERT INTO chunks_fts(chunks_fts, rowid, content, heading_path)
            VALUES ('delete', old.id, old.content, old.heading_path);
        END
        """
    )
    connection.execute(
        """
        CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE ON chunks BEGIN
            INSERT INTO chunks_fts(chunks_fts, rowid, content, heading_path)
            VALUES ('delete', old.id, old.content, old.heading_path);
            INSERT INTO chunks_fts(rowid, content, heading_path)
            VALUES (new.id, new.content, new.heading_path);
        END
        """
    )
    if application_id != _APPLICATION_ID:
        connection.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
    if version != _SCHEMA_VERSION:
        connection.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")


def _insert_chunks(connection: sqlite3.Connection, chunks: Iterable[Chunk]) -> int:
    count = 0
    for chunk in chunks:
        heading_path = json.dumps(chunk.heading_path, ensure_ascii=False)
        connection.execute(
            """
            INSERT INTO chunks
                (path, content, start_line, end_line, heading_path, oversized)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                str(chunk.path),
                chunk.content,
                chunk.start_line,
                chunk.end_line,
                heading_path,
                chunk.oversized,
            ),
        )
        count += 1
    return count


def rebuild_index(
    database: Path,
    chunks: Iterable[Chunk],
    source_root: Path,
    max_chars: int = 1500,
) -> int:
    if max_chars <= 0:
        raise ValueError("max_chars must be greater than zero")

    database.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        _prepare_index(connection)
        connection.execute("DELETE FROM chunks")
        connection.execute("DELETE FROM documents")
        count = _insert_chunks(connection, chunks)
        connection.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('rebuild')")
        connection.execute(
            "INSERT OR REPLACE INTO index_info VALUES (1, ?, ?)",
            (str(source_root.resolve()), max_chars),
        )
    return count


def update_index(
    database: Path,
    paths: Iterable[Path],
    source_root: Path,
    max_chars: int = 1500,
    rebuild: bool = False,
) -> int:
    if max_chars <= 0:
        raise ValueError("max_chars must be greater than zero")

    source_root = source_root.resolve()
    database.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        previous_version = connection.execute(_USER_VERSION_PRAGMA).fetchone()[0]
        _prepare_index(connection)
        settings = (str(source_root), max_chars)
        previous_settings = connection.execute(
            "SELECT source_root, max_chars FROM index_info WHERE id = 1"
        ).fetchone()
        hashes = dict(connection.execute("SELECT path, content_hash FROM documents"))
        full_rebuild = (
            rebuild
            or previous_version != _SCHEMA_VERSION
            or previous_settings != settings
            or (
                not hashes
                and connection.execute("SELECT 1 FROM chunks LIMIT 1").fetchone()
                is not None
            )
        )
        if full_rebuild:
            connection.execute("DELETE FROM chunks")
            connection.execute("DELETE FROM documents")
            hashes.clear()

        seen: set[str] = set()
        for path in paths:
            path = path.absolute()
            path.relative_to(source_root)
            key = str(path)
            if key in seen:
                continue
            seen.add(key)
            document = load_document(path, source_root=source_root)
            content_hash = hashlib.sha256(document.content.encode("utf-8")).hexdigest()
            if hashes.get(key) == content_hash:
                continue
            chunks = (
                chunk_document(document, max_chars=max_chars)
                if document.content.strip() else []
            )
            connection.execute("DELETE FROM chunks WHERE path = ?", (key,))
            _insert_chunks(connection, chunks)
            connection.execute(
                """
                INSERT INTO documents (path, content_hash) VALUES (?, ?)
                ON CONFLICT(path) DO UPDATE SET content_hash = excluded.content_hash
                """,
                (key, content_hash),
            )

        for key in hashes.keys() - seen:
            connection.execute("DELETE FROM chunks WHERE path = ?", (key,))
            connection.execute("DELETE FROM documents WHERE path = ?", (key,))

        if full_rebuild:
            connection.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('rebuild')")
        if previous_settings != settings:
            connection.execute(
                "INSERT OR REPLACE INTO index_info VALUES (1, ?, ?)", settings
            )
        count = connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    return count


def search_index(
    database: Path, query: str, limit: int = 5, *, include_stop_words: bool = False
) -> list[SearchResult]:
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    original_terms = list(dict.fromkeys(_WORD_PATTERN.findall(query)))
    if not original_terms:
        raise ValueError("Query must contain at least one word or identifier.")
    filtered_terms = list(dict.fromkeys(_WORD_PATTERN.findall(_filter_stop_words(query))))
    terms = original_terms if include_stop_words else filtered_terms or original_terms
    expression = " OR ".join(f'"{term}"' for term in terms)

    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN")
        _validate_database(connection)
        if connection.execute(_USER_VERSION_PRAGMA).fetchone()[0] == 3:
            raise ValueError(
                "This index excludes stop words. Run 'python -m passageweave index "
                "<directory>' with the same --database path to upgrade it before searching."
            )
        rows = connection.execute(
            """
            SELECT chunks.*, bm25(chunks_fts) AS score
            FROM chunks_fts JOIN chunks ON chunks.id = chunks_fts.rowid
            WHERE chunks_fts MATCH ?
            ORDER BY score ASC, chunks.id ASC
            LIMIT ?
            """,
            (expression, limit),
        ).fetchall()

    return [
        SearchResult(
            chunk=_chunk_from_row(row),
            score=row["score"],
        )
        for row in rows
    ]
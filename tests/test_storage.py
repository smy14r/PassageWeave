from contextlib import closing, redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from passageweave.__main__ import main
from passageweave.chunking import chunk_document
from passageweave.discovery import discover_markdown
from passageweave.document import load_document
from passageweave.storage import rebuild_index, search_index, update_index


class TestIncrementalIndex(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / "docs"
        self.source.mkdir()
        self.database = self.root / "index.sqlite3"

    def write(self, name, text):
        path = self.source / name
        path.write_text(text, encoding="utf-8")
        return path

    def refresh(self, **kwargs):
        return update_index(
            self.database, discover_markdown(self.source), self.source, **kwargs
        )

    def rows(self, sql, parameters=()):
        with closing(sqlite3.connect(self.database)) as connection:
            return connection.execute(sql, parameters).fetchall()

    def snapshot(self):
        with closing(sqlite3.connect(self.database)) as connection:
            return "\n".join(connection.iterdump())

    def assert_search_consistent(self):
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "INSERT INTO chunks_fts(chunks_fts, rank) VALUES ('integrity-check', 1)"
            )

    def test_unchanged_files_skip_chunking_and_database_writes(self):
        self.write("a.md", "# Apples\n\nOrchard.")
        self.write("b.md", "# Bananas\n\nTropical.")
        count = self.refresh()
        before = self.snapshot()
        statements = []
        connect = sqlite3.connect

        def traced_connect(*args, **kwargs):
            connection = connect(*args, **kwargs)
            connection.set_trace_callback(statements.append)
            return connection

        with (
            patch("passageweave.storage.sqlite3.connect", side_effect=traced_connect),
            patch("passageweave.storage.chunk_document") as chunker,
        ):
            self.assertEqual(self.refresh(), count)
            chunker.assert_not_called()

        writes = [
            sql for sql in statements
            if sql.lstrip().split()[0].upper() in {"INSERT", "DELETE", "UPDATE", "REPLACE"}
        ]
        self.assertEqual(writes, [])
        self.assertEqual(self.snapshot(), before)
        self.assert_search_consistent()

    def test_new_modified_and_deleted_files_update_search(self):
        changed = self.write("a.md", "# Apples\n\nOrchard.")
        deleted = self.write("b.md", "# Bananas\n\nTropical.")
        unchanged = self.write("c.md", "# Cherries\n\nSummer.")
        self.refresh()
        previous = self.rows("SELECT * FROM chunks WHERE path = ?", (str(unchanged),))
        changed.write_text("# Pears\n\nHarvest.", encoding="utf-8")
        deleted.unlink()
        self.write("d.md", "# Plums\n\nAutumn.")
        with patch("passageweave.storage.chunk_document", wraps=chunk_document) as chunker:
            count = self.refresh()
            self.assertEqual(chunker.call_count, 2)

        self.assertEqual(count, 3)
        self.assertEqual(
            self.rows("SELECT * FROM chunks WHERE path = ?", (str(unchanged),)), previous
        )
        self.assertEqual(search_index(self.database, "apples bananas orchard tropical"), [])
        self.assertEqual(len(search_index(self.database, "pears cherries plums")), 3)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM documents"), [(3,)])
        self.assert_search_consistent()

    def test_empty_files_are_tracked_and_deletions_clear_index(self):
        empty = self.write("empty.md", "")
        populated = self.write("populated.md", "# Searchable")
        self.assertEqual(self.refresh(), 1)
        with patch("passageweave.storage.chunk_document") as chunker:
            self.assertEqual(self.refresh(), 1)
            chunker.assert_not_called()
        empty.unlink()
        populated.unlink()
        self.assertEqual(self.refresh(), 0)
        self.assertEqual(self.rows("SELECT * FROM documents"), [])
        self.assertEqual(search_index(self.database, "searchable"), [])
        self.assert_search_consistent()

    def test_whitespace_files_skip_chunking_and_refresh_removes_old_passages(self):
        path = self.write("guide.md", "# Searchable")
        self.assertEqual(self.refresh(), 1)
        path.write_text(" \n\t", encoding="utf-8")
        with patch("passageweave.storage.chunk_document") as chunker:
            self.assertEqual(self.refresh(), 0)
            chunker.assert_not_called()
        self.assertEqual(search_index(self.database, "searchable"), [])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM documents"), [(1,)])
        path.write_text("# Restored", encoding="utf-8")
        self.assertEqual(self.refresh(), 1)
        self.assertEqual(len(search_index(self.database, "restored")), 1)
        self.assert_search_consistent()

    def test_changed_chunk_size_reindexes_every_file(self):
        self.write("a.md", "Alpha paragraph.\n\nBeta paragraph.")
        self.write("b.md", "# Other")
        self.assertEqual(self.refresh(), 2)
        with patch("passageweave.storage.chunk_document", wraps=chunk_document) as chunker:
            self.assertEqual(self.refresh(max_chars=20), 3)
            self.assertEqual(chunker.call_count, 2)
        self.assertEqual(self.rows("SELECT max_chars FROM index_info"), [(20,)])
        self.assert_search_consistent()

    def test_switching_source_root_replaces_collection(self):
        self.write("a.md", "# Apples")
        self.refresh()
        other = self.root / "other"
        other.mkdir()
        path = other / "new.md"
        path.write_text("# Pears", encoding="utf-8")
        self.assertEqual(update_index(self.database, [path], other), 1)
        self.assertEqual(search_index(self.database, "apples"), [])
        self.assertEqual(search_index(self.database, "pears")[0].chunk.path, path)
        self.assertEqual(self.rows("SELECT path FROM documents"), [(str(path),)])
        self.assert_search_consistent()

    def test_explicit_rebuild_reprocesses_unchanged_files(self):
        self.write("a.md", "# Apples")
        self.write("b.md", "# Pears")
        self.refresh()
        with patch("passageweave.storage.chunk_document", wraps=chunk_document) as chunker:
            self.assertEqual(self.refresh(rebuild=True), 2)
            self.assertEqual(chunker.call_count, 2)
        self.assert_search_consistent()

    def test_legacy_rebuild_api_remains_compatible(self):
        path = self.write("a.md", "# Apples")
        chunks = chunk_document(load_document(path))
        self.assertEqual(rebuild_index(self.database, chunks, self.source), 1)
        self.assertEqual(rebuild_index(self.database, chunks, self.source), 1)
        self.assertEqual(len(search_index(self.database, "apples")), 1)
        self.assertEqual(self.refresh(), 1)
        with patch("passageweave.storage.chunk_document") as chunker:
            self.assertEqual(self.refresh(), 1)
            chunker.assert_not_called()
        self.assert_search_consistent()

    def make_legacy_index(self, version=1):
        content = "# Apples\n\nThe fruit is green."
        path = self.write("a.md", content)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE chunks (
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
                CREATE VIRTUAL TABLE chunks_fts USING fts5(
                    content, heading_path, content='chunks', content_rowid='id'
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE index_info (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    source_root TEXT NOT NULL,
                    max_chars INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                "INSERT INTO chunks VALUES (1, ?, ?, 1, 3, ?, 0)",
                (str(path), content, '["Apples"]'),
            )
            connection.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('rebuild')")
            connection.execute(
                "INSERT INTO index_info VALUES (1, ?, 1500)", (str(self.source),)
            )
            if version == 2:
                connection.execute(
                    "CREATE TABLE documents (path TEXT PRIMARY KEY, content_hash TEXT NOT NULL)"
                )
                connection.execute(
                    "INSERT INTO documents VALUES (?, ?)",
                    (str(path), hashlib.sha256(content.encode("utf-8")).hexdigest()),
                )
                connection.execute("CREATE INDEX chunks_path ON chunks(path)")
                connection.execute(
                    """
                    CREATE TRIGGER chunks_ai AFTER INSERT ON chunks BEGIN
                        INSERT INTO chunks_fts(rowid, content, heading_path)
                        VALUES (new.id, new.content, new.heading_path);
                    END
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER chunks_ad AFTER DELETE ON chunks BEGIN
                        INSERT INTO chunks_fts(chunks_fts, rowid, content, heading_path)
                        VALUES ('delete', old.id, old.content, old.heading_path);
                    END
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER chunks_au AFTER UPDATE ON chunks BEGIN
                        INSERT INTO chunks_fts(chunks_fts, rowid, content, heading_path)
                        VALUES ('delete', old.id, old.content, old.heading_path);
                        INSERT INTO chunks_fts(rowid, content, heading_path)
                        VALUES (new.id, new.content, new.heading_path);
                    END
                    """
                )
            connection.execute("PRAGMA application_id = 0x44504C54")
            connection.execute(f"PRAGMA user_version = {version}")
        return path

    def test_version_one_remains_searchable_and_upgrades_on_refresh(self):
        self.make_legacy_index()
        self.assertEqual(len(search_index(self.database, "apples")), 1)
        self.assertEqual(self.refresh(), 1)
        self.assertEqual(self.rows("PRAGMA user_version"), [(4,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM documents"), [(1,)])
        self.assert_search_consistent()

    def test_loading_failure_rolls_back_incremental_and_full_refreshes(self):
        changed = self.write("a.md", "# Apples")
        self.write("b.md", "# Bananas")
        self.refresh()
        before = self.snapshot()
        changed.write_text("# Pears", encoding="utf-8")
        self.write("z.md", "").write_bytes(b"\xff")
        for rebuild in (False, True):
            with self.subTest(rebuild=rebuild):
                with self.assertRaises(UnicodeDecodeError):
                    self.refresh(rebuild=rebuild)
                self.assertEqual(self.snapshot(), before)
                self.assertEqual(len(search_index(self.database, "apples")), 1)
                self.assertEqual(search_index(self.database, "pears"), [])
                self.assert_search_consistent()

    def test_failed_upgrade_leaves_version_one_untouched(self):
        self.make_legacy_index()
        before = self.snapshot()
        self.write("z.md", "").write_bytes(b"\xff")
        with self.assertRaises(UnicodeDecodeError):
            self.refresh()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.rows("PRAGMA user_version"), [(1,)])
        self.assertEqual(len(search_index(self.database, "apples")), 1)

    def test_unrelated_or_future_database_is_not_modified(self):
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("CREATE TABLE unrelated (value TEXT)")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "not a compatible"):
            self.refresh()
        self.assertEqual(self.snapshot(), before)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("DROP TABLE unrelated")
        self.write("a.md", "# Apples")
        self.refresh()
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("PRAGMA user_version = 999")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "not a compatible"):
            self.refresh()
        self.assertEqual(self.snapshot(), before)

    def test_invalid_chunk_size_does_not_create_database(self):
        with self.assertRaisesRegex(ValueError, "max_chars"):
            self.refresh(max_chars=0)
        self.assertFalse(self.database.exists())

    def test_cli_incremental_rebuild_and_search(self):
        self.write("a.md", "# Apples")
        arguments = [
            "passageweave", "index", str(self.source),
            "--database", str(self.database),
        ]
        with patch("sys.argv", arguments), redirect_stdout(StringIO()) as output:
            main()
        self.assertIn("1 Markdown documents, 1 chunks", output.getvalue())
        with (
            patch("sys.argv", arguments),
            redirect_stdout(StringIO()),
            patch("passageweave.storage.chunk_document") as chunker,
        ):
            main()
            chunker.assert_not_called()
        with (
            patch("sys.argv", [*arguments, "--rebuild"]),
            redirect_stdout(StringIO()),
            patch("passageweave.storage.chunk_document", wraps=chunk_document) as chunker,
        ):
            main()
            self.assertEqual(chunker.call_count, 1)
        with (
            patch("sys.argv", [
                "passageweave", "search", "apples", "--database", str(self.database),
            ]),
            redirect_stdout(StringIO()) as output,
        ):
            main()
        self.assertIn("# Apples", output.getvalue())
        self.write("z.md", "").write_bytes(b"\xff")
        with (
            patch("sys.argv", arguments),
            redirect_stderr(StringIO()) as errors,
            self.assertRaises(SystemExit) as failure,
        ):
            main()
        self.assertEqual(failure.exception.code, 1)
        self.assertIn("passageweave:", errors.getvalue())

    def test_all_words_are_indexed_and_original_text_is_preserved(self):
        content = "# The Orchard\n\nThe apple is in the basket, and it is green."
        self.write("a.md", content)
        self.refresh()
        result = search_index(self.database, "the apple and the orchard")[0]
        self.assertEqual(result.chunk.content, content)
        self.assertEqual(result.chunk.heading_path, ("The Orchard",))
        for word in ("the", "is", "in", "and", "it"):
            with self.subTest(word=word):
                self.assertEqual(self.rows(
                    "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ?", (word,)
                ), [(1,)])
        self.assertEqual(len(search_index(self.database, "apple")), 1)
        self.assert_search_consistent()

    def test_stop_words_in_query_do_not_add_unrelated_results(self):
        self.write("a.md", "# Apples\n\nA green orchard.")
        self.write("b.md", "# The Sea\n\nThe water is blue.")
        self.refresh()
        self.assertEqual(
            search_index(self.database, "apples"),
            search_index(self.database, "THE apples AND is"),
        )

    def test_all_stop_word_queries_search_original_terms(self):
        self.write("a.md", "# The Orchard")
        self.refresh()
        for query in ("the and is", "THE, Is! AND?", "the_and"):
            with self.subTest(query=query):
                self.assertEqual(len(search_index(self.database, query)), 1)
        for query in ("", "!!!", "___"):
            with self.subTest(query=query):
                with self.assertRaisesRegex(ValueError, "word or identifier"):
                    search_index(self.database, query)

    def test_filtering_handles_punctuation_without_removing_substrings(self):
        self.write("a.md", "# Theory\n\nTHE_theory and is_ready. Candy, island.")
        self.refresh()
        for term in ("the", "and", "is"):
            self.assertEqual(self.rows(
                "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ?", (term,)
            ), [(1,)])
        for query in ("theory", "THE_theory", "is_ready", "candy", "island"):
            with self.subTest(query=query):
                self.assertEqual(len(search_index(self.database, query)), 1)
        self.assert_search_consistent()

    def test_incremental_stop_word_updates_and_rebuilds_stay_consistent(self):
        path = self.write("a.md", "# The Orchard\n\nThe apple is green.")
        self.refresh()
        path.write_text("# A Basket\n\nThe pear is yellow.", encoding="utf-8")
        self.refresh()
        self.assertEqual(search_index(self.database, "apple orchard"), [])
        self.assertEqual(len(search_index(self.database, "the pear")), 1)
        self.assert_search_consistent()
        self.refresh(rebuild=True)
        self.assertEqual(self.rows(
            "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH 'the OR is OR a'"
        ), [(1,)])
        self.assert_search_consistent()
        path.unlink()
        self.refresh()
        self.assertEqual(search_index(self.database, "pear basket"), [])
        self.assert_search_consistent()

    def test_version_two_upgrades_and_keeps_all_words(self):
        self.make_legacy_index(version=2)
        self.assertEqual(len(search_index(self.database, "apples")), 1)
        self.refresh()
        self.assertEqual(self.rows("PRAGMA user_version"), [(4,)])
        self.assertEqual(len(search_index(self.database, "the apples")), 1)
        self.assertEqual(self.rows(
            "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH 'the OR is'"
        ), [(1,)])
        self.assert_search_consistent()
        with patch("passageweave.storage.chunk_document") as chunker:
            self.refresh()
            chunker.assert_not_called()

    def test_failed_version_two_upgrade_preserves_old_schema_and_search(self):
        self.make_legacy_index(version=2)
        before = self.snapshot()
        self.write("z.md", "").write_bytes(b"\xff")
        with self.assertRaises(UnicodeDecodeError):
            self.refresh()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.rows("PRAGMA user_version"), [(2,)])
        self.assertEqual(len(search_index(self.database, "apples")), 1)

    def test_all_stop_word_document_remains_stored_and_tracks_changes(self):
        path = self.write("a.md", "The and is.")
        self.assertEqual(self.refresh(), 1)
        self.assertEqual(self.rows("SELECT content FROM chunks"), [("The and is.",)])
        self.assertEqual(self.rows(
            "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH 'the OR and OR is'"
        ), [(1,)])
        self.assert_search_consistent()
        path.write_text("A pear.", encoding="utf-8")
        self.refresh()
        self.assertEqual(len(search_index(self.database, "pear")), 1)
        self.assert_search_consistent()

    def test_accents_do_not_hide_stop_words_or_split_other_words(self):
        content = "# The\u0301ory\n\nTh\u00e9 apple is green. Caf\u00e9."
        self.write("a.md", content)
        self.refresh()
        self.assertEqual(self.rows(
            "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH 'the OR is'"
        ), [(1,)])
        for query in ("theory", "cafe", "th\u00e9 apple"):
            with self.subTest(query=query):
                self.assertEqual(len(search_index(self.database, query)), 1)
        self.assertEqual(search_index(self.database, "apple")[0].chunk.content, content)
        self.assert_search_consistent()

    def test_cli_accepts_stop_word_only_query(self):
        self.write("a.md", "# The Orchard")
        self.refresh()
        with (
            patch("sys.argv", [
                "passageweave", "search", "the and is", "--database", str(self.database),
            ]),
            redirect_stdout(StringIO()) as output,
        ):
            main()
        self.assertIn("# The Orchard", output.getvalue())

    def test_include_stop_words_bypasses_filtering_without_phrase_semantics(self):
        self.write("a.md", "# Python\n\nAn operator guide.")
        self.write("b.md", "# Conditions\n\nThis is useful.")
        self.refresh()
        self.assertEqual(len(search_index(self.database, "python is")), 1)
        self.assertEqual(
            len(search_index(self.database, "python is", include_stop_words=True)), 2
        )
        self.assertEqual(len(search_index(self.database, "is")), 1)
        self.assertEqual(
            search_index(self.database, "is"),
            search_index(self.database, "is", include_stop_words=True),
        )
        for include in (False, True):
            with self.assertRaisesRegex(ValueError, "word or identifier"):
                search_index(self.database, "___!?", include_stop_words=include)

    def test_cli_include_stop_words_option_is_wired_to_search(self):
        self.write("a.md", "# Apples")
        self.write("b.md", "# The Sea")
        self.refresh()
        arguments = [
            "passageweave", "search", "the apples", "--database", str(self.database),
        ]
        with patch("sys.argv", arguments), redirect_stdout(StringIO()) as output:
            main()
        self.assertIn("# Apples", output.getvalue())
        self.assertNotIn("# The Sea", output.getvalue())
        with (
            patch("sys.argv", [*arguments, "--include-stop-words"]),
            redirect_stdout(StringIO()) as output,
        ):
            main()
        self.assertIn("# Apples", output.getvalue())
        self.assertIn("# The Sea", output.getvalue())

    def make_version_three_index(self):
        self.make_legacy_index(version=2)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            triggers = connection.execute(
                "SELECT name, sql FROM sqlite_master WHERE type = 'trigger'"
            ).fetchall()
            for name, _ in triggers:
                connection.execute(f"DROP TRIGGER {name}")
            connection.execute("DROP TABLE chunks_fts")
            connection.execute(
                "ALTER TABLE chunks ADD COLUMN search_content TEXT NOT NULL DEFAULT ''"
            )
            connection.execute(
                "ALTER TABLE chunks ADD COLUMN search_heading_path TEXT NOT NULL DEFAULT ''"
            )
            connection.execute(
                """
                UPDATE chunks SET search_content = '# Apples fruit green.',
                    search_heading_path = '["Apples"]'
                """
            )
            connection.execute(
                """
                CREATE VIRTUAL TABLE chunks_fts USING fts5(
                    search_content, search_heading_path,
                    content='chunks', content_rowid='id'
                )
                """
            )
            for _, sql in triggers:
                connection.execute(
                    sql.replace("heading_path", "search_heading_path")
                    .replace("content", "search_content")
                )
            connection.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('rebuild')")
            connection.execute("PRAGMA user_version = 3")

    def test_version_three_requires_refresh_and_restores_all_indexed_words(self):
        self.make_version_three_index()
        self.assertEqual(self.rows(
            "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH 'the'"
        ), [])
        for include in (False, True):
            with self.assertRaisesRegex(ValueError, "index.*upgrade"):
                search_index(self.database, "apples", include_stop_words=include)
        self.assertEqual(self.refresh(), 1)
        self.assertEqual(self.rows("PRAGMA user_version"), [(4,)])
        self.assertEqual(len(search_index(self.database, "the")), 1)
        self.assertEqual(self.rows(
            "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH 'the'"
        ), [(1,)])
        columns = {row[1] for row in self.rows("PRAGMA table_info(chunks)")}
        self.assertNotIn("search_content", columns)
        self.assertNotIn("search_heading_path", columns)
        self.assert_search_consistent()
        with patch("passageweave.storage.chunk_document") as chunker:
            self.refresh()
            chunker.assert_not_called()

    def test_failed_version_three_upgrade_preserves_previous_index(self):
        self.make_version_three_index()
        before = self.snapshot()
        self.write("z.md", "").write_bytes(b"\xff")
        with self.assertRaises(UnicodeDecodeError):
            self.refresh()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.rows("PRAGMA user_version"), [(3,)])
        self.assert_search_consistent()

    def test_full_rebuild_api_upgrades_version_three(self):
        self.make_version_three_index()
        path = self.source / "a.md"
        self.assertEqual(rebuild_index(
            self.database, chunk_document(load_document(path)), self.source
        ), 1)
        self.assertEqual(len(search_index(self.database, "the")), 1)
        self.assert_search_consistent()


if __name__ == "__main__":
    unittest.main()

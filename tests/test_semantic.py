from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import chromadb
from chromadb.config import Settings

from passageweave.__main__ import main
from passageweave.semantic import build_semantic_index, search_semantic_index
from passageweave.storage import get_index_chunks, iter_index_chunks, search_index
from passageweave.vector_storage import VectorRecord, VectorStore


class FakeEmbeddingModel:
    dimension = 3
    signature = {"model_id": "test-model", "dimension": 3, "preprocessing_version": 1}

    def __init__(self, cache_directory=None):
        pass

    def encode_query(self, query):
        return (1.0, 0.0, 0.0)

    def embed_chunk(self, chunk_id, chunk):
        vector = (1.0, 0.0, 0.0) if "backup" in chunk.content else (0.0, 1.0, 0.0)
        count = 120 if "MULTI" in chunk.content else 1
        return [
            VectorRecord(f"chunk-{chunk_id}:window-{index}", chunk_id, vector)
            for index in range(count)
        ]


class TestSemanticIndex(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / "docs"
        self.source.mkdir()
        self.index = self.root / "semantic"
        self.backup = self.source / "backup.md"
        self.fruit = self.source / "fruit.md"
        self.backup.write_text("Restore the database backup.\n", encoding="utf-8")
        self.fruit.write_text("Apples grow in an orchard.\n", encoding="utf-8")
        self.model = FakeEmbeddingModel()
        patcher = patch("passageweave.semantic.EmbeddingModel", return_value=self.model)
        patcher.start()
        self.addCleanup(patcher.stop)

    def build(self, **kwargs):
        return build_semantic_index(self.source, self.index, **kwargs)

    def search(self, **kwargs):
        return search_semantic_index("recover my data", self.index, **kwargs)

    def active(self):
        return (self.index / "active.json").read_bytes()

    def directory(self):
        generation_id = json.loads(self.active())["generation_id"]
        return self.index / "generations" / generation_id

    def client(self):
        return chromadb.PersistentClient(
            path=str(self.directory() / "chroma"),
            settings=Settings(anonymized_telemetry=False),
        )

    def cli(self, *arguments):
        with (
            patch("sys.argv", ["passageweave", *arguments]),
            redirect_stdout(StringIO()) as output,
        ):
            main()
        return output.getvalue()

    def test_build_persists_matched_stores_manifest_and_source_hashes(self):
        generation = self.build()
        self.assertEqual(
            (generation.document_count, generation.chunk_count, generation.vector_count),
            (2, 2, 2),
        )
        directory = self.directory()
        manifest = json.loads((directory / "manifest.json").read_text())
        self.assertEqual(manifest["embedding"], self.model.signature)
        self.assertEqual(manifest["source_root"], str(self.source))
        self.assertIn("sentence-transformers", manifest["versions"])
        database = directory / "index.sqlite3"
        with closing(sqlite3.connect(database)) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM documents").fetchone(), (2,))
            hashes = connection.execute("SELECT content_hash FROM documents").fetchall()
            self.assertTrue(all(len(row[0]) == 64 for row in hashes))
        self.assertEqual(len(list(iter_index_chunks(database))), 2)
        self.assertEqual(search_index(database, "backup")[0].chunk.path, self.backup)
        results = self.search(limit=1)
        self.assertEqual(results[0].generation_id, generation.generation_id)
        self.assertEqual(results[0].chunk.path, self.backup)
        self.assertEqual(results[0].chunk.start_line, 1)
        self.assertEqual(results[0].chunk.end_line, 1)
        self.assertEqual(results[0].distance, 0.0)

    def test_search_uses_stored_passages_after_source_edit_or_deletion(self):
        self.build()
        self.backup.write_text("Changed source text.", encoding="utf-8")
        self.fruit.unlink()
        results = self.search()
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].chunk.content, "Restore the database backup.\n")
        self.assertEqual(results[1].chunk.content, "Apples grow in an orchard.\n")

    def test_full_refresh_replaces_modified_and_deleted_passages(self):
        first = self.build()
        previous_directory = self.directory()
        self.backup.write_text("A replacement backup passage.", encoding="utf-8")
        self.fruit.unlink()
        second = self.build(max_chars=100)
        self.assertNotEqual(first.generation_id, second.generation_id)
        self.assertTrue(previous_directory.is_dir())
        results = self.search()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].chunk.content, "A replacement backup passage.")
        self.assertEqual(results[0].generation_id, second.generation_id)

    def test_empty_files_and_empty_collection_are_valid(self):
        self.backup.write_text("", encoding="utf-8")
        self.fruit.unlink()
        generation = self.build()
        self.assertEqual(generation.document_count, 1)
        self.assertEqual(generation.chunk_count, 0)
        self.assertEqual(generation.vector_count, 0)
        self.assertEqual(self.search(), [])
        self.backup.unlink()
        self.assertEqual(self.build().document_count, 0)
        self.assertEqual(self.search(), [])

    def test_query_deduplicates_windows_and_fills_requested_passage_count(self):
        self.backup.write_text("backup MULTI", encoding="utf-8")
        generation = self.build()
        self.assertEqual(generation.vector_count, 121)
        results = self.search(limit=2)
        self.assertEqual([result.chunk.path for result in results], [self.backup, self.fruit])
        self.assertEqual(len(self.search(limit=100)), 2)

    def test_embedding_failure_preserves_previous_generation(self):
        self.build()
        previous = self.active()
        with (
            patch.object(self.model, "embed_chunk", side_effect=ValueError("encoding failed")),
            self.assertRaisesRegex(ValueError, "encoding failed"),
        ):
            self.build()
        self.assertEqual(self.active(), previous)
        self.assertEqual(self.search()[0].chunk.path, self.backup)

    def test_vector_write_failure_does_not_activate_partial_build(self):
        self.build()
        previous = self.active()
        with (
            patch.object(VectorStore, "add", side_effect=ValueError("vector write failed")),
            self.assertRaisesRegex(ValueError, "vector write failed"),
        ):
            self.build()
        self.assertEqual(self.active(), previous)
        self.assertEqual(len(self.search()), 2)

    def test_incomplete_embeddings_fail_validation_before_activation(self):
        with (
            patch.object(self.model, "embed_chunk", return_value=[]),
            self.assertRaisesRegex(ValueError, "no embedding windows"),
        ):
            self.build()
        self.assertFalse((self.index / "active.json").exists())

    def test_invalid_mapping_fails_before_activation(self):
        with (
            patch.object(VectorStore, "iter_mappings", return_value=iter([("unknown", 1)])),
            self.assertRaisesRegex(ValueError, "mapping"),
        ):
            self.build()
        self.assertFalse((self.index / "active.json").exists())

    def test_activation_failure_keeps_previous_generation_and_cleans_pointer_temp(self):
        self.build()
        previous = self.active()
        with (
            patch("passageweave.semantic.os.replace", side_effect=OSError("activation failed")),
            self.assertRaisesRegex(OSError, "activation failed"),
        ):
            self.build()
        self.assertEqual(self.active(), previous)
        self.assertEqual(list(self.index.glob(".active-*.json")), [])
        self.assertEqual(len(self.search()), 2)

    def test_source_read_failure_does_not_activate(self):
        self.build()
        previous = self.active()
        self.fruit.write_bytes(b"\xff")
        with self.assertRaises(UnicodeError):
            self.build()
        self.assertEqual(self.active(), previous)

    def test_readers_pin_generation_while_another_build_activates(self):
        first = self.build()

        def activate_new_generation(query):
            self.backup.write_text("New backup passage.", encoding="utf-8")
            self.build()
            return (1.0, 0.0, 0.0)

        with patch.object(self.model, "encode_query", side_effect=activate_new_generation):
            results = self.search(limit=1)
        self.assertEqual(results[0].generation_id, first.generation_id)
        self.assertEqual(results[0].chunk.content, "Restore the database backup.\n")
        self.assertNotEqual(json.loads(self.active())["generation_id"], first.generation_id)

    def test_model_contract_mismatch_requires_rebuild(self):
        self.build()
        with patch.object(self.model, "signature", {**self.model.signature, "preprocessing_version": 2}):
            with self.assertRaisesRegex(ValueError, "mismatch"):
                self.search()

    def test_collection_contract_mismatch_is_rejected(self):
        self.build()
        collection = self.client().get_collection("passages", embedding_function=None)
        collection.modify(metadata={"docpilot_schema": 1, "dimension": 3, "signature": "wrong"})
        with self.assertRaisesRegex(ValueError, "signature"):
            self.search()

    def test_missing_vectors_and_wrong_chunk_metadata_are_reported(self):
        self.build()
        collection = self.client().get_collection("passages", embedding_function=None)
        collection.update(ids=["chunk-1:window-0"], metadatas=[{"chunk_id": 999}])
        with self.assertRaisesRegex(ValueError, "mapping"):
            self.search()
        collection.delete(ids=["chunk-1:window-0"])
        with self.assertRaisesRegex(ValueError, "vector count"):
            self.search()

    def test_manifest_and_sqlite_generation_mismatch_is_rejected(self):
        self.build()
        manifest_path = self.directory() / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["chunk_count"] += 1
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "metadata"):
            self.search()

    def test_invalid_active_reference_or_manifest_is_rejected(self):
        self.build()
        active_path = self.index / "active.json"
        original = self.active()
        for value in ([], {"generation_id": "../outside"}, {"generation_id": 42}):
            with self.subTest(value=value):
                active_path.write_text(json.dumps(value), encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.search()
        active_path.write_bytes(original)
        manifest_path = self.directory() / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        for change in (
            {"schema_version": 99}, {"schema_version": True}, {"generation_id": "mismatch"},
            {"document_count": True}, {"chunk_count": -1}, {"vector_count": "2"},
        ):
            with self.subTest(change=change):
                manifest_path.write_text(json.dumps(manifest | change), encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.search()

    def test_missing_index_and_invalid_arguments_do_not_create_index(self):
        with self.assertRaisesRegex(FileNotFoundError, "--semantic"):
            self.search()
        for limit in (0, 101, True):
            with self.assertRaisesRegex(ValueError, "limit"):
                self.search(limit=limit)
        with self.assertRaisesRegex(ValueError, "empty"):
            search_semantic_index(" \n", self.index)
        with self.assertRaisesRegex(ValueError, "max_chars"):
            self.build(max_chars=0)
        self.assertFalse(self.index.exists())
        link = self.root / "linked"
        link.symlink_to(self.source, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symbolic"):
            build_semantic_index(link, self.index)

    def test_missing_model_leaves_active_generation_unchanged(self):
        self.build()
        previous = self.active()
        with patch("passageweave.semantic.EmbeddingModel", side_effect=FileNotFoundError("setup-model")):
            with self.assertRaisesRegex(FileNotFoundError, "setup-model"):
                self.build()
        self.assertEqual(self.active(), previous)

    def test_missing_sqlite_passage_is_not_silently_dropped(self):
        self.build()
        database = self.directory() / "index.sqlite3"
        with self.assertRaisesRegex(ValueError, "missing"):
            get_index_chunks(database, [999])

    def test_cli_build_search_empty_and_error_output(self):
        build_output = self.cli(
            "index", str(self.source), "--semantic", "--index-dir", str(self.index)
        )
        self.assertIn("Activated semantic generation", build_output)
        self.assertIn("2 chunks, 2 vectors", build_output)
        output = self.cli(
            "search", "recover my data", "--mode", "semantic",
            "--index-dir", str(self.index), "--limit", "1",
        )
        self.assertIn("Generation:", output)
        self.assertIn(f"{self.backup}:1-1", output)
        self.assertIn("Cosine distance:", output)
        self.assertIn("Restore the database backup.", output)
        self.assertNotIn("BM25:", output)
        self.backup.unlink()
        self.fruit.unlink()
        self.build()
        self.assertEqual(self.cli(
            "search", "recover", "--mode", "semantic", "--index-dir", str(self.index)
        ), "No matching passages.\n")

    def test_cli_rejects_incompatible_flags(self):
        cases = [
            ["index", str(self.source), "--semantic", "--database", "ignored.sqlite3"],
            ["index", str(self.source), "--index-dir", str(self.index)],
            ["search", "backup", "--cache-dir", "/tmp/unused"],
            ["search", "backup", "--mode", "semantic", "--database", "ignored.sqlite3"],
            ["search", "backup", "--mode", "semantic", "--include-stop-words"],
        ]
        for arguments in cases:
            with (
                self.subTest(arguments=arguments),
                redirect_stderr(StringIO()) as error,
                self.assertRaises(SystemExit) as exit_context,
            ):
                self.cli(*arguments)
            self.assertEqual(exit_context.exception.code, 1)
            self.assertIn("passageweave:", error.getvalue())

    def test_cli_chromadb_failure_is_not_reported_as_success(self):
        with (
            patch.object(VectorStore, "add", side_effect=chromadb.errors.InternalError("disk failure")),
            redirect_stderr(StringIO()) as error,
            self.assertRaises(SystemExit) as exit_context,
        ):
            self.cli("index", str(self.source), "--semantic", "--index-dir", str(self.index))
        self.assertEqual(exit_context.exception.code, 1)
        self.assertIn("disk failure", error.getvalue())
        self.assertFalse((self.index / "active.json").exists())


if __name__ == "__main__":
    unittest.main()

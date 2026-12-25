from contextlib import redirect_stdout
from io import StringIO
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from passageweave.__main__ import main
from passageweave.chunking import Chunk
from passageweave.embeddings import (
    DEFAULT_MODEL_CACHE,
    MODEL_ID,
    MODEL_REVISION,
    EmbeddingModel,
    setup_model,
)
from passageweave.vector_storage import VectorStore


_PROJECT = Path(__file__).resolve().parents[1]


class TestModelSetup(unittest.TestCase):
    def test_missing_model_has_actionable_error_without_downloading(self):
        with TemporaryDirectory() as temporary:
            cache = Path(temporary) / "missing"
            with (
                patch("httpx.Client.send", side_effect=AssertionError("Unexpected network access")),
                self.assertRaisesRegex(FileNotFoundError, "setup-model"),
            ):
                EmbeddingModel(cache)
            self.assertFalse(cache.exists())

    def test_setup_downloads_only_pinned_artifacts_without_credentials(self):
        with (
            TemporaryDirectory() as temporary,
            patch("huggingface_hub.snapshot_download", return_value=temporary) as download,
        ):
            from passageweave.embeddings import _MODEL_FILES

            directory = Path(temporary)
            for name in _MODEL_FILES:
                file = directory / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.touch()
            self.assertEqual(setup_model(directory), directory)
            arguments = download.call_args.kwargs
            self.assertEqual(arguments["repo_id"], MODEL_ID)
            self.assertEqual(arguments["revision"], MODEL_REVISION)
            self.assertFalse(arguments["local_files_only"])
            self.assertFalse(arguments["token"])
            self.assertIn("model.safetensors", arguments["allow_patterns"])
            self.assertNotIn("pytorch_model.bin", arguments["allow_patterns"])

    def test_incomplete_snapshot_is_rejected(self):
        with (
            TemporaryDirectory() as temporary,
            patch("huggingface_hub.snapshot_download", return_value=temporary),
            self.assertRaisesRegex(FileNotFoundError, "incomplete"),
        ):
            EmbeddingModel(Path(temporary))

    def test_setup_cli_passes_cache_and_reports_success_after_loading(self):
        with (
            patch("sys.argv", ["passageweave", "setup-model", "--cache-dir", "/tmp/model-cache"]),
            patch("passageweave.embeddings.setup_model", return_value=Path("/tmp/snapshot")) as setup,
            patch("passageweave.embeddings.EmbeddingModel") as model,
            redirect_stdout(StringIO()) as output,
        ):
            model.return_value.dimension = 384
            model.return_value.max_tokens = 256
            main()
            setup.assert_called_once_with(Path("/tmp/model-cache"))
            model.assert_called_once_with(Path("/tmp/model-cache"))
            self.assertIn("384 dimensions", output.getvalue())


class TestLocalEmbeddings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # These tests never provision a model; setup-model is an explicit prerequisite.
        with patch("httpx.Client.send", side_effect=AssertionError("Unexpected network access")):
            try:
                cls.model = EmbeddingModel(_PROJECT / DEFAULT_MODEL_CACHE)
            except FileNotFoundError as error:
                raise unittest.SkipTest(str(error)) from error

    def chunk(self, content, headings=()):
        return Chunk(Path("sample.md"), content, 1, len(content.splitlines()), headings)

    def test_query_vectors_are_finite_normalized_and_384_dimensional(self):
        vector = self.model.encode_query("How do I restore a database?")
        self.assertEqual(len(vector), 384)
        self.assertTrue(all(math.isfinite(value) for value in vector))
        self.assertAlmostEqual(math.sqrt(sum(value * value for value in vector)), 1.0, places=5)
        self.assertEqual(vector, self.model.encode_query("How do I restore a database?"))

    def test_empty_and_overlong_queries_are_rejected(self):
        for query in ("", " \n\t", "database " * 300):
            with self.subTest(query=query[:30]):
                with self.assertRaises(ValueError):
                    self.model.encode_query(query)

    def test_short_passage_has_heading_context_and_preserves_original(self):
        chunk = self.chunk("Restore the latest backup.\n", ("Database", "Recovery"))
        windows = self.model.chunk_windows(chunk)
        self.assertEqual(windows, ["Database / Recovery\n\nRestore the latest backup.\n"])
        records = self.model.embed_chunk(42, chunk)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].id, "chunk-42:window-0")
        self.assertEqual(records[0].chunk_id, 42)
        self.assertEqual(len(records[0].embedding), 384)
        self.assertEqual(chunk.content, "Restore the latest backup.\n")

    def test_large_passages_have_no_gaps_and_no_token_truncation(self):
        bodies = [
            "restore database backup " * 400,
            "```python\n" + "cache_timeout = 100\n" * 250 + "```\n",
            ("cafe\u0301 recovery \u6570\u636e \U0001f34e\t\n" * 300) + "  ",
            ("backup" + " " * 1000 + "restore\n") * 150,
        ]
        prefix = "Database / Recovery\n\n"
        for body in bodies:
            with self.subTest(body=body[:20]):
                chunk = self.chunk(body, ("Database", "Recovery"))
                windows = self.model.chunk_windows(chunk)
                self.assertGreater(len(windows), 1)
                self.assertEqual(
                    "".join(window.removeprefix(prefix) for window in windows), body
                )
                for window in windows:
                    self.assertTrue(window.startswith(prefix))
                    self.assertLessEqual(self.model._token_count(window), 256)
                self.assertTrue(all(
                    self.model._token_count(window) <= self.model.max_tokens
                    for window in windows
                ))
                if body.startswith("restore"):
                    records = self.model.embed_chunk(42, chunk)
                    self.assertEqual(len(records), len(windows))
                    self.assertEqual(len({record.id for record in records}), len(windows))
                    self.assertTrue(all(record.chunk_id == 42 for record in records))

    def test_empty_passages_and_overlong_headings_fail_explicitly(self):
        for chunk in [
            self.chunk(""),
            self.chunk(" \n\t"),
            self.chunk("body", ("heading " * 300,)),
        ]:
            with self.subTest(chunk=chunk):
                with self.assertRaises(ValueError):
                    self.model.embed_chunk(1, chunk)
        for chunk_id in (0, -1, True):
            with self.subTest(chunk_id=chunk_id):
                with self.assertRaisesRegex(ValueError, "chunk_id"):
                    self.model.embed_chunk(chunk_id, self.chunk("body"))

    def test_real_embeddings_retrieve_related_passage_from_chromadb(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            store = VectorStore(directory, "minilm-integration", 384, create=True)
            store.add(self.model.embed_chunk(
                1, self.chunk("Restore the database from its latest backup.", ("Recovery",))
            ))
            store.add(self.model.embed_chunk(
                2, self.chunk("Apples and pears grow in the orchard.", ("Fruit",))
            ))
            query = self.model.encode_query("How can I recover my lost database?")
            reopened = VectorStore(directory, "minilm-integration", 384)
            matches = reopened.query(query, limit=2)
            self.assertEqual([match.chunk_id for match in matches], [1, 2])
            self.assertLess(matches[0].distance, matches[1].distance)

    def test_model_load_and_encode_in_fresh_process_with_network_blocked(self):
        code = f"""
import socket
from pathlib import Path
from unittest.mock import patch
from passageweave.embeddings import EmbeddingModel
def deny(*args, **kwargs):
    raise AssertionError('Network access attempted')
with patch.object(socket.socket, 'connect', deny):
    model = EmbeddingModel(Path({str(_PROJECT / DEFAULT_MODEL_CACHE)!r}))
    assert len(model.encode_query('Recover a database backup')) == 384
print('offline-ok')
"""
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=_PROJECT,
            check=True,
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertEqual(result.stdout.strip(), "offline-ok")


if __name__ == "__main__":
    unittest.main()

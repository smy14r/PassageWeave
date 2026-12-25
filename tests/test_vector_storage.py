import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import PropertyMock, patch

import chromadb
from chromadb.config import Settings

from passageweave.vector_storage import VectorRecord, VectorStore


class TestVectorStore(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / "chroma"
        self.store = VectorStore(self.directory, "generation-001", 3, create=True)
        self.records = [
            VectorRecord("chunk-42:window-0", 42, (1.0, 0.0, 0.0)),
            VectorRecord("chunk-43:window-0", 43, (0.0, 1.0, 0.0)),
            VectorRecord("chunk-42:window-1", 42, (0.8, 0.2, 0.0)),
        ]

    def test_insert_and_query_cosine_distances(self):
        self.store.add(self.records)
        matches = self.store.query([1.0, 0.0, 0.0], limit=3)
        self.assertEqual(self.store.count(), 3)
        self.assertEqual([match.chunk_id for match in matches], [42, 42, 43])
        self.assertEqual(matches[0].id, "chunk-42:window-0")
        self.assertAlmostEqual(matches[0].distance, 0.0, places=5)
        self.assertAlmostEqual(matches[-1].distance, 1.0, places=5)
        self.assertEqual(len(self.store.query([1.0, 0.0, 0.0], limit=1)), 1)

    def test_persistence_in_another_process_without_a_model(self):
        self.store.add(self.records)
        code = (
            "import json, sys; from pathlib import Path; "
            "from passageweave.vector_storage import VectorStore; "
            "store = VectorStore(Path(sys.argv[1]), 'generation-001', 3); "
            "print(json.dumps([store.count(), store.query([1., 0., 0.], 1)[0].chunk_id]))"
        )
        result = subprocess.run(
            [sys.executable, "-c", code, str(self.directory)],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        self.assertEqual(json.loads(result.stdout), [3, 42])

    def test_collections_are_isolated_and_not_overwritten(self):
        self.store.add(self.records)
        other = VectorStore(self.directory, "generation-002", 3, create=True)
        other.add([VectorRecord("chunk-42:window-0", 99, (1.0, 0.0, 0.0))])
        self.assertEqual(other.query([1.0, 0.0, 0.0])[0].chunk_id, 99)
        self.assertEqual(self.store.count(), 3)
        with self.assertRaises(chromadb.errors.InternalError):
            VectorStore(self.directory, "generation-001", 3, create=True)
        self.assertEqual(self.store.count(), 3)

    def test_open_missing_storage_does_not_create_it(self):
        missing = self.directory.parent / "missing"
        with self.assertRaises(FileNotFoundError):
            VectorStore(missing, "generation-001", 3)
        self.assertFalse(missing.exists())

    def test_open_missing_collection_does_not_create_it(self):
        with self.assertRaises(chromadb.errors.NotFoundError):
            VectorStore(self.directory, "missing-generation", 3)

    def test_open_checks_dimension_and_collection_contract(self):
        with self.assertRaisesRegex(ValueError, "dimension"):
            VectorStore(self.directory, "generation-001", 2)
        client = chromadb.PersistentClient(
            path=str(self.directory), settings=Settings(anonymized_telemetry=False)
        )
        client.create_collection("unrelated", embedding_function=None)
        with self.assertRaisesRegex(ValueError, "compatible"):
            VectorStore(self.directory, "unrelated", 3)
        client.create_collection(
            "wrong-metric",
            embedding_function=None,
            metadata={"docpilot_schema": 1, "dimension": 3},
            configuration={"hnsw": {"space": "l2"}},
        )
        with self.assertRaisesRegex(ValueError, "cosine"):
            VectorStore(self.directory, "wrong-metric", 3)

    def test_invalid_dimensions_are_rejected_before_creation(self):
        for dimension in (0, -1, True):
            with self.subTest(dimension=dimension):
                with self.assertRaisesRegex(ValueError, "dimension"):
                    VectorStore(self.directory, "invalid", dimension, create=True)

    def test_empty_collection_and_large_limit(self):
        self.assertEqual(self.store.query([1.0, 0.0, 0.0]), [])
        self.store.add(self.records[:1])
        self.assertEqual(len(self.store.query([1.0, 0.0, 0.0], limit=100)), 1)

    def test_invalid_vectors_are_rejected_for_writes_and_queries(self):
        vectors = [
            (), (1.0, 0.0), (0.0, 0.0, 0.0),
            (float("nan"), 0.0, 0.0), (float("inf"), 0.0, 0.0),
            (True, 0.0, 0.0),
        ]
        for vector in vectors:
            with self.subTest(vector=vector):
                with self.assertRaises(ValueError):
                    self.store.add([VectorRecord("bad", 1, vector)])
                with self.assertRaises(ValueError):
                    self.store.query(vector)
        self.assertEqual(self.store.count(), 0)

    def test_normalization_handles_large_and_small_scales(self):
        self.store.add([VectorRecord("large", 1, (1e100, 0.0, 0.0))])
        match = self.store.query([1e-100, 0.0, 0.0])[0]
        self.assertAlmostEqual(match.distance, 0.0, places=5)

    def test_invalid_limits_are_rejected(self):
        for limit in (0, -1, 101, True):
            with self.subTest(limit=limit):
                with self.assertRaisesRegex(ValueError, "limit"):
                    self.store.query([1.0, 0.0, 0.0], limit=limit)

    def test_invalid_batch_is_validated_before_writing(self):
        invalid = VectorRecord("bad", 1, (1.0, 0.0))
        with self.assertRaises(ValueError):
            self.store.add([self.records[0], invalid])
        self.assertEqual(self.store.count(), 0)
        with self.assertRaisesRegex(ValueError, "at least one"):
            self.store.add([])
        with patch.object(VectorStore, "max_batch_size", new_callable=PropertyMock) as size:
            size.return_value = 1
            with self.assertRaisesRegex(ValueError, "maximum size"):
                self.store.add(self.records)
        self.assertEqual(self.store.count(), 0)

    def test_duplicate_ids_are_rejected_without_partial_inserts(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            self.store.add([self.records[0], self.records[0]])
        self.assertEqual(self.store.count(), 0)
        self.store.add(self.records[:1])
        with self.assertRaisesRegex(ValueError, "already exist"):
            self.store.add(self.records)
        self.assertEqual(self.store.count(), 1)

    def test_invalid_record_identifiers_are_rejected(self):
        for record in [
            VectorRecord("", 1, (1.0, 0.0, 0.0)),
            VectorRecord("   ", 1, (1.0, 0.0, 0.0)),
            VectorRecord("bad", 0, (1.0, 0.0, 0.0)),
            VectorRecord("bad", -1, (1.0, 0.0, 0.0)),
            VectorRecord("bad", True, (1.0, 0.0, 0.0)),
        ]:
            with self.subTest(record=record):
                with self.assertRaises(ValueError):
                    self.store.add([record])
        self.assertEqual(self.store.count(), 0)


if __name__ == "__main__":
    unittest.main()

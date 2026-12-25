from contextlib import redirect_stderr, redirect_stdout
import copy
import hashlib
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from passageweave.__main__ import main
from passageweave.evaluation import (
    Passage, evaluate_retrieval, format_report, load_dataset, score_ranking,
)
from passageweave.semantic import build_semantic_index
from passageweave.storage import search_index
from tests.test_semantic import FakeEmbeddingModel


class TestRankingMetrics(unittest.TestCase):
    def test_exact_scores_cutoff_duplicates_and_multiple_relevant_passages(self):
        first = Passage("a.md", 1, 3)
        second = Passage("a.md", 5, 8)
        other = Passage("b.md", 1, 3)
        cases = [
            ([first], [first], 5, 1.0, 1.0, 1),
            ([other, first], [first], 5, 1.0, 0.5, 2),
            ([other, first], [first], 1, 0.0, 0.0, None),
            ([], [first], 5, 0.0, 0.0, None),
            ([first, first], [first, second], 5, 0.5, 1.0, 1),
            ([other, other, first], [first], 2, 1.0, 0.5, 2),
            ([first, second], [first, second], 1, 0.5, 1.0, 1),
            ([Passage("a.md", 1, 1)], [first], 5, 0.0, 0.0, None),
        ]
        for ranked, relevant, k, recall, rr, rank in cases:
            with self.subTest(ranked=ranked, relevant=relevant, k=k):
                result = score_ranking(ranked, relevant, k)
                self.assertEqual((result.recall, result.reciprocal_rank,
                                  result.first_relevant_rank), (recall, rr, rank))

    def test_invalid_metric_inputs(self):
        passage = Passage("a.md", 1, 1)
        for k in (0, 101, True):
            with self.assertRaisesRegex(ValueError, "k must"):
                score_ranking([], [passage], k)
        with self.assertRaisesRegex(ValueError, "at least one"):
            score_ranking([], [], 5)


class TestEvaluation(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "docs"
        self.source.mkdir()
        self.texts = {
            "backup.md": "Restore the backup.\n",
            "fruit.md": "Apples grow in the orchard.\n",
        }
        for name, text in self.texts.items():
            (self.source / name).write_text(text, encoding="utf-8")
        self.index = self.root / "index"
        self.dataset_path = self.root / "queries.json"
        self.data = {
            "schema_version": 1,
            "name": "test-corpus",
            "split": "development",
            "corpus": {
                name: hashlib.sha256(text.encode("utf-8")).hexdigest()
                for name, text in self.texts.items()
            },
            "queries": [
                {"id": "backup", "query": "backup", "relevant_passages": [
                    {"path": "backup.md", "start_line": 1, "end_line": 1}]},
                {"id": "fruit", "query": "apples", "relevant_passages": [
                    {"path": "fruit.md", "start_line": 1, "end_line": 1}]},
            ],
        }
        self.write_dataset(self.data)
        self.model = FakeEmbeddingModel()
        patcher = patch("passageweave.semantic.EmbeddingModel", return_value=self.model)
        self.loader = patcher.start()
        self.addCleanup(patcher.stop)
        self.generation = build_semantic_index(self.source, self.index)
        self.loader.reset_mock()

    def write_dataset(self, data):
        self.dataset_path.write_text(json.dumps(data), encoding="utf-8")

    def evaluate(self, **kwargs):
        return evaluate_retrieval(self.dataset_path, self.index, **kwargs)

    def test_aggregate_metrics_per_query_shapes_and_context(self):
        report = self.evaluate(k=1)
        self.loader.assert_called_once()
        self.assertEqual(report["status"], "complete")
        self.assertEqual(report["query_count"], 2)
        self.assertEqual(report["generation"]["generation_id"], self.generation.generation_id)
        self.assertEqual(report["dataset"]["sha256"],
                         hashlib.sha256(self.dataset_path.read_bytes()).hexdigest())
        self.assertIn("python", report["environment"])
        keyword = report["modes"]["keyword"]
        semantic = report["modes"]["semantic"]
        self.assertEqual(set(report["modes"]), {"keyword", "semantic", "hybrid"})
        self.assertEqual(report["hybrid_settings"]["candidate_depth_per_method"], 20)
        self.assertEqual(report["hybrid_settings"]["rrf_constant"], 60)
        self.assertEqual(len(report["modes"]["hybrid"]["queries"]), 2)
        self.assertEqual((keyword["recall_at_k"], keyword["mrr_at_k"]), (1.0, 1.0))
        self.assertEqual((semantic["recall_at_k"], semantic["mrr_at_k"]), (0.5, 0.5))
        self.assertIsNone(semantic["queries"][1]["first_relevant_rank"])
        self.assertEqual(semantic["queries"][0]["retrieved_passages"],
                         [{"path": "backup.md", "start_line": 1, "end_line": 1}])
        self.assertGreaterEqual(keyword["mean_query_ms"], 0)
        self.assertEqual(json.loads(json.dumps(report)), report)
        text = format_report(report)
        self.assertIn("Recall@1", text)
        self.assertIn("MRR@1", text)
        self.assertIn("semantic fruit: -", text)

    def test_model_loaded_once_and_generation_pinned_for_entire_evaluation(self):
        original = search_index
        switched = False

        def activate_new(database, query, **kwargs):
            nonlocal switched
            if not switched:
                switched = True
                (self.source / "fruit.md").unlink()
                build_semantic_index(self.source, self.index)
            return original(database, query, **kwargs)

        with patch("passageweave.evaluation.search_index", side_effect=activate_new):
            report = self.evaluate()
        self.assertEqual(report["generation"]["generation_id"], self.generation.generation_id)
        self.assertEqual(len(report["modes"]["semantic"]["queries"][1]["retrieved_passages"]), 2)
        self.assertEqual(report["modes"]["keyword"]["recall_at_k"], 1.0)

    def test_source_edits_do_not_change_snapshot_evaluation(self):
        (self.source / "fruit.md").unlink()
        self.assertEqual(self.evaluate()["modes"]["keyword"]["recall_at_k"], 1.0)

    def test_mismatched_corpus_rejected_before_search(self):
        self.data["corpus"]["backup.md"] = "0" * 64
        self.write_dataset(self.data)
        with (
            patch("passageweave.evaluation.search_index") as search,
            self.assertRaisesRegex(ValueError, "fingerprints"),
        ):
            self.evaluate()
        search.assert_not_called()

    def test_extra_or_missing_corpus_file_rejected(self):
        for corpus in (
            {"backup.md": self.data["corpus"]["backup.md"]},
            self.data["corpus"] | {"extra.md": "0" * 64},
        ):
            with self.subTest(corpus=corpus):
                self.write_dataset(self.data | {
                    "corpus": corpus, "queries": self.data["queries"][:1]
                })
                with self.assertRaisesRegex(ValueError, "fingerprints"):
                    self.evaluate()

    def test_labels_must_match_exact_passage_not_just_file(self):
        self.data["queries"][0]["relevant_passages"][0]["end_line"] = 2
        self.write_dataset(self.data)
        with self.assertRaisesRegex(ValueError, "boundaries"):
            self.evaluate()

    def test_multi_label_recall_uses_fraction_not_hit_rate(self):
        self.data["queries"] = [{
            "id": "both", "query": "backup apples",
            "relevant_passages": [
                {"path": name, "start_line": 1, "end_line": 1} for name in self.texts
            ],
        }]
        self.write_dataset(self.data)
        report = self.evaluate(k=1)
        for mode in report["modes"].values():
            self.assertEqual(mode["recall_at_k"], 0.5)
            self.assertEqual(mode["mrr_at_k"], 1.0)

    def test_search_failure_is_not_scored_as_no_match(self):
        with (
            patch.object(self.model, "encode_query", side_effect=ValueError("model failed")),
            self.assertRaisesRegex(ValueError, "model failed"),
        ):
            self.evaluate()

    def test_invalid_dataset_fields_fail_explicitly(self):
        variants = [
            [], self.data | {"schema_version": True},
            self.data | {"schema_version": 2}, self.data | {"name": ""},
            self.data | {"split": "unknown"}, self.data | {"corpus": {}},
            self.data | {"corpus": {"../bad.md": "0" * 64}},
            self.data | {"corpus": {"a.md": "bad"}},
            self.data | {"queries": []}, self.data | {"queries": [None]},
        ]
        for data in variants:
            with self.subTest(data=data):
                self.write_dataset(data)
                with self.assertRaises(ValueError):
                    load_dataset(self.dataset_path)
        self.dataset_path.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError):
            load_dataset(self.dataset_path)

    def test_invalid_queries_ranges_paths_and_duplicate_labels(self):
        variants = [
            {"id": ""}, {"query": "  "}, {"relevant_passages": []},
            {"relevant_passages": [None]},
        ]
        for path in ("/absolute.md", "../backup.md", "./backup.md", "a\\b.md", "a//b.md"):
            variants.append({"relevant_passages": [
                {"path": path, "start_line": 1, "end_line": 1}]})
        for start, end in ((0, 1), (2, 1), (True, 1), (1, "1")):
            variants.append({"relevant_passages": [
                {"path": "backup.md", "start_line": start, "end_line": end}]})
        variants.append({"relevant_passages": self.data["queries"][0]["relevant_passages"] * 2})
        variants.append({"relevant_passages": [
            {"path": "missing.md", "start_line": 1, "end_line": 1}]})
        for change in variants:
            with self.subTest(change=change):
                data = copy.deepcopy(self.data)
                data["queries"][0].update(change)
                self.write_dataset(data)
                with self.assertRaises(ValueError):
                    load_dataset(self.dataset_path)
        data = copy.deepcopy(self.data)
        data["queries"][1]["id"] = "backup"
        self.write_dataset(data)
        with self.assertRaisesRegex(ValueError, "unique"):
            load_dataset(self.dataset_path)

    def test_cli_text_json_and_error_output(self):
        arguments = ["passageweave", "evaluate", str(self.dataset_path),
                     "--index-dir", str(self.index), "--k", "1"]
        for json_output in (False, True):
            with (
                patch("sys.argv", arguments + (["--json"] if json_output else [])),
                redirect_stdout(StringIO()) as output,
            ):
                main()
            if json_output:
                self.assertEqual(json.loads(output.getvalue())["status"], "complete")
            else:
                self.assertIn("Recall@1", output.getvalue())
        self.write_dataset([])
        with (
            patch("sys.argv", arguments),
            redirect_stdout(StringIO()) as output,
            redirect_stderr(StringIO()) as error,
            self.assertRaises(SystemExit) as exit_context,
        ):
            main()
        self.assertEqual(exit_context.exception.code, 1)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("passageweave:", error.getvalue())

    def test_invalid_k_is_rejected_before_loading_model(self):
        for k in (0, 101, True):
            with self.assertRaisesRegex(ValueError, "k must"):
                self.evaluate(k=k)
        self.loader.assert_not_called()

    def test_bundled_dataset_has_valid_labels_and_fingerprints(self):
        project = Path(__file__).resolve().parents[1]
        dataset = load_dataset(project / "examples/search-cases/queries.json")
        self.assertEqual(len(dataset.queries), 10)
        self.assertEqual(dataset.split, "development")
        from passageweave.chunking import chunk_document
        from passageweave.document import load_document

        source = project / "examples/search-cases/documents"
        passages = set()
        for relative, fingerprint in dataset.corpus.items():
            document = load_document(source / relative)
            self.assertEqual(hashlib.sha256(document.content.encode("utf-8")).hexdigest(),
                             fingerprint)
            for chunk in chunk_document(document):
                passages.add(Passage(relative, chunk.start_line, chunk.end_line))
        self.assertTrue(all(
            set(query.relevant_passages) <= passages for query in dataset.queries
        ))

    def test_expanded_dataset_fingerprints_labels_and_coverage(self):
        from passageweave.chunking import chunk_document
        from passageweave.discovery import discover_markdown
        from passageweave.document import load_document

        project = Path(__file__).resolve().parents[1]
        folder = project / "examples/retrieval-evaluation"
        source = folder / "documents"
        dataset = load_dataset(folder / "queries.json")
        paths = discover_markdown(source)
        self.assertEqual(len(paths), 16)
        self.assertEqual(len(dataset.queries), 40)
        self.assertEqual(dataset.split, "development")
        self.assertEqual({path.name for path in paths}, set(dataset.corpus))
        passages = set()
        bodies = set()
        for path in paths:
            document = load_document(path)
            self.assertEqual(
                hashlib.sha256(document.content.encode("utf-8")).hexdigest(),
                dataset.corpus[path.name],
            )
            for chunk in chunk_document(document):
                passage = Passage(path.name, chunk.start_line, chunk.end_line)
                passages.add(passage)
                if chunk.start_line != 1:
                    bodies.add(passage)
        self.assertEqual(len(passages), 48)
        labels = {
            passage for query in dataset.queries for passage in query.relevant_passages
        }
        self.assertTrue(labels <= passages)
        self.assertEqual(labels, bodies)
        self.assertEqual(
            sum(len(query.relevant_passages) > 1 for query in dataset.queries), 2
        )


if __name__ == "__main__":
    unittest.main()

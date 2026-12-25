from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from passageweave.__main__ import main
from passageweave.chunking import Chunk
from passageweave.hybrid import fuse_rankings, search_hybrid, search_hybrid_index
from passageweave.semantic import build_semantic_index, open_semantic_index
from tests.test_semantic import FakeEmbeddingModel


class TestRankFusion(unittest.TestCase):
    def setUp(self):
        self.a = Chunk(Path("/docs/a.md"), "First passage", 1, 2)
        self.b = Chunk(Path("/docs/b.md"), "Second passage", 1, 2)
        self.c = Chunk(Path("/docs/c.md"), "Third passage", 1, 2)

    def test_exact_rrf_and_shared_passage_support(self):
        results = fuse_rankings([self.a, self.b], [self.c, self.b], "generation")
        self.assertEqual([result.chunk for result in results], [self.b, self.a, self.c])
        self.assertAlmostEqual(results[0].score, 2 / 62)
        self.assertEqual((results[0].keyword_rank, results[0].semantic_rank), (2, 2))
        self.assertEqual((results[1].keyword_rank, results[1].semantic_rank), (1, None))
        self.assertEqual(results[0].generation_id, "generation")

    def test_duplicates_do_not_inflate_scores_or_consume_ranks(self):
        results = fuse_rankings([self.a, self.a, self.b], [self.b, self.b], "generation")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].chunk, self.b)
        self.assertAlmostEqual(results[0].score, 1 / 62 + 1 / 61)

    def test_empty_lists_single_list_limit_and_stable_ties(self):
        self.assertEqual(fuse_rankings([], [], "g"), [])
        self.assertEqual(fuse_rankings([], [self.c], "g")[0].semantic_rank, 1)
        self.assertEqual(fuse_rankings([self.b], [self.a], "g", 1)[0].chunk, self.a)
        self.assertEqual(fuse_rankings([self.a], [self.b], "g", 1)[0].chunk, self.a)
        later = Chunk(self.a.path, "Later passage", 4, 5)
        self.assertEqual(fuse_rankings([later], [self.a], "g", 1)[0].chunk, self.a)

    def test_conflicting_passages_and_invalid_limits_fail(self):
        changed = Chunk(self.a.path, "Different text", 1, 2)
        with self.assertRaisesRegex(ValueError, "disagree"):
            fuse_rankings([self.a], [changed], "g")
        for limit in (0, 101, True):
            with self.assertRaisesRegex(ValueError, "limit"):
                fuse_rankings([], [], "g", limit)


class TestHybridSearch(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "docs"
        self.source.mkdir()
        (self.source / "backup.md").write_text("Restore the backup.\n", encoding="utf-8")
        (self.source / "fruit.md").write_text("Apples grow in an orchard.\n", encoding="utf-8")
        self.directory = self.root / "index"
        self.model = FakeEmbeddingModel()
        patcher = patch("passageweave.semantic.EmbeddingModel", return_value=self.model)
        patcher.start()
        self.addCleanup(patcher.stop)
        build_semantic_index(self.source, self.directory)
        self.index = open_semantic_index(self.directory)

    def cli(self, *arguments):
        with patch("sys.argv", ["passageweave", *arguments]), redirect_stdout(StringIO()) as output:
            main()
        return output.getvalue()

    def test_search_uses_same_snapshot_and_twenty_candidates(self):
        from passageweave.storage import search_index

        with (
            patch("passageweave.hybrid.search_index", wraps=search_index) as keyword,
            patch("passageweave.semantic.SemanticIndex.search", autospec=True,
                  return_value=self.index.search("backup", 20)) as semantic,
        ):
            results = search_hybrid(self.index, "backup", limit=1)
        keyword.assert_called_once_with(self.index.database, "backup", limit=20)
        semantic.assert_called_once_with(self.index, "backup", limit=20)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].chunk.path.name, "backup.md")
        self.assertEqual(results[0].generation_id, self.index.generation_id)
        self.assertEqual(results[0].chunk.content, "Restore the backup.\n")

    def test_large_limit_increases_candidate_depth(self):
        with (
            patch("passageweave.hybrid.search_index", return_value=[]) as keyword,
            patch("passageweave.semantic.SemanticIndex.search", return_value=[]) as semantic,
        ):
            self.assertEqual(search_hybrid(self.index, "backup", 30), [])
        self.assertEqual(keyword.call_args.kwargs["limit"], 30)
        self.assertEqual(semantic.call_args.kwargs["limit"], 30)

    def test_keyword_no_match_still_uses_semantic_and_empty_corpus_returns_empty(self):
        results = search_hybrid(self.index, "zzzxqnomatch")
        self.assertEqual(len(results), 2)
        self.assertTrue(all(result.keyword_rank is None for result in results))
        for path in self.source.iterdir():
            path.unlink()
        build_semantic_index(self.source, self.directory)
        self.assertEqual(search_hybrid_index("backup", self.directory), [])

    def test_generation_remains_pinned_during_activation(self):
        generation_id = self.index.generation_id

        def new_generation(query):
            (self.source / "backup.md").write_text("Changed backup.", encoding="utf-8")
            build_semantic_index(self.source, self.directory)
            return (1.0, 0.0, 0.0)

        with patch.object(self.model, "encode_query", side_effect=new_generation):
            results = search_hybrid(self.index, "backup", 1)
        self.assertEqual(results[0].generation_id, generation_id)
        self.assertEqual(results[0].chunk.content, "Restore the backup.\n")

    def test_errors_propagate_instead_of_falling_back(self):
        with (
            patch.object(self.model, "encode_query", side_effect=ValueError("model failed")),
            self.assertRaisesRegex(ValueError, "model failed"),
        ):
            search_hybrid(self.index, "backup")
        with (
            patch("passageweave.hybrid.search_index", side_effect=ValueError("keyword failed")),
            self.assertRaisesRegex(ValueError, "keyword failed"),
        ):
            search_hybrid(self.index, "backup")

    def test_invalid_queries_limits_and_missing_index(self):
        for query, limit in (("", 5), (" \n", 5), ("backup", 0), ("backup", True),
                             ("backup", 101), ("!!!", 5)):
            with self.subTest(query=query, limit=limit):
                with self.assertRaises(ValueError):
                    search_hybrid_index(query, self.directory, limit=limit)
        with self.assertRaisesRegex(FileNotFoundError, "--semantic"):
            search_hybrid_index("backup", self.root / "missing")

    def test_cli_prints_generation_rrf_and_source_and_rejects_keyword_flags(self):
        output = self.cli("search", "backup", "--mode", "hybrid",
                          "--index-dir", str(self.directory), "--limit", "1")
        self.assertIn(f"Generation: {self.index.generation_id}", output)
        self.assertIn("RRF score (higher is better; not confidence)", output)
        self.assertIn("backup.md:1-1", output)
        self.assertIn("Restore the backup.", output)
        for flags in (["--database", "ignored.sqlite3"], ["--include-stop-words"]):
            with (
                redirect_stderr(StringIO()) as errors,
                self.assertRaises(SystemExit) as failure,
            ):
                self.cli("search", "backup", "--mode", "hybrid", *flags)
            self.assertEqual(failure.exception.code, 1)
            self.assertIn("keyword-only", errors.getvalue())


if __name__ == "__main__":
    unittest.main()

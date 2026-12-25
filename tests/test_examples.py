import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from passageweave.chunking import chunk_document
from passageweave.discovery import discover_markdown
from passageweave.document import load_document
from passageweave.evaluation import Passage, load_dataset
from passageweave.parsing import parse_document
from passageweave.storage import search_index, update_index


_EXAMPLES = (
    Path(__file__).resolve().parents[1] / "examples" / "search-cases" / "documents"
)


class TestSearchExamples(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.database = Path(self.temporary.name) / "index.sqlite3"
        self.paths = discover_markdown(_EXAMPLES)
        update_index(self.database, self.paths, _EXAMPLES)

    def matching_files(self, query, **kwargs):
        return {
            result.chunk.path.name
            for result in search_index(self.database, query, limit=100, **kwargs)
        }

    def test_documented_search_cases(self):
        cases = {
            "WAL": {"database.md"},
            "rollback": {"database.md"},
            "apple": {"orchard.md"},
            "identity": {"python.md"},
            "cache_timeout": {"identifiers.md"},
            "the_value": {"identifiers.md"},
            "theory": {"identifiers.md"},
            "island": {"identifiers.md"},
            "scheduler": {"formatting.md"},
            "credentials": {"formatting.md"},
            "apple WAL": {"orchard.md", "database.md"},
            "zzzxqnomatch": set(),
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(self.matching_files(query), expected)

    def test_query_filtering_and_override(self):
        self.assertEqual(
            search_index(self.database, "apple"),
            search_index(self.database, "the apple and is"),
        )
        self.assertNotIn("sea.md", self.matching_files("the apple"))
        included = self.matching_files("the apple", include_stop_words=True)
        self.assertTrue({"orchard.md", "sea.md", "STOPWORDS.MD"} <= included)
        self.assertIn("STOPWORDS.MD", self.matching_files("is"))
        self.assertIn("STOPWORDS.MD", self.matching_files("is in"))
        for query in ("!!!", "___"):
            with self.subTest(query=query):
                with self.assertRaisesRegex(ValueError, "word or identifier"):
                    search_index(self.database, query)

    def test_formatting_and_oversized_blocks_preserve_source(self):
        document = load_document(_EXAMPLES / "formatting.md")
        blocks = parse_document(document)
        self.assertEqual(
            sum(block.kind == "bullet_list" for block in blocks), 1
        )
        self.assertEqual(sum(block.kind == "blockquote" for block in blocks), 1)
        self.assertEqual(sum(block.kind == "table" for block in blocks), 1)
        fence = next(block for block in blocks if block.kind == "fence")
        chunks = chunk_document(document, max_chars=200)
        fenced_chunk = next(chunk for chunk in chunks if chunk.content == fence.content)
        self.assertTrue(fenced_chunk.oversized)
        source_lines = document.content.splitlines(keepends=True)
        for chunk in chunks:
            self.assertEqual(
                chunk.content,
                "".join(source_lines[chunk.start_line - 1:chunk.end_line]),
            )

    def test_heading_context_matches_without_word_in_chunk_body(self):
        update_index(self.database, self.paths, _EXAMPLES, max_chars=200)
        results = search_index(self.database, "restore", limit=100)
        inherited = [
            result.chunk for result in results
            if result.chunk.path.name == "headings.md"
            and "restore" not in result.chunk.content.lower()
        ]
        self.assertTrue(inherited)
        self.assertTrue(all(
            "Restore procedure" in chunk.heading_path for chunk in inherited
        ))

    def test_uppercase_extension_and_plural_limitations(self):
        self.assertIn(_EXAMPLES / "STOPWORDS.MD", self.paths)
        self.assertEqual(len(self.paths), 8)
        self.assertNotIn(_EXAMPLES.parent / "README.md", self.paths)
        self.assertEqual(self.matching_files("transaction"), set())
        self.assertEqual(self.matching_files("transactions"), {"database.md"})


class TestHybridScaleExamples(unittest.TestCase):
    def test_corpus_integrity_evidence_coverage_and_links(self):
        folder = Path(__file__).resolve().parents[1] / "examples" / "hybrid-scale"
        source = folder / "documents"
        dataset = load_dataset(folder / "queries.json")
        paths = discover_markdown(source)
        relative_paths = {path.relative_to(source).as_posix() for path in paths}
        self.assertEqual(len(paths), 150)
        self.assertEqual(relative_paths, set(dataset.corpus))
        self.assertEqual(len(dataset.queries), 160)
        self.assertEqual(dataset.split, "development")
        self.assertEqual(len(set(dataset.corpus.values())), len(paths))
        self.assertEqual(len({path.parent for path in paths}), 30)
        passages = set()
        evidence = set()
        for path in paths:
            relative = path.relative_to(source).as_posix()
            document = load_document(path)
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(), dataset.corpus[relative],
            )
            lines = document.content.splitlines(keepends=True)
            blocks = parse_document(document)
            for chunk in chunk_document(document):
                passage = Passage(relative, chunk.start_line, chunk.end_line)
                passages.add(passage)
                self.assertEqual(
                    chunk.content, "".join(lines[chunk.start_line - 1:chunk.end_line]),
                )
                if "Evidence contract" in chunk.heading_path and any(
                    block.kind != "heading"
                    and chunk.start_line <= block.start_line <= chunk.end_line
                    for block in blocks
                ):
                    evidence.add(passage)
            for target in re.findall(r"\]\(([^)]+)\)", document.content):
                resolved = (path.parent / target).relative_to(source).as_posix()
                self.assertIn(resolved, relative_paths)
        labels = {
            passage for query in dataset.queries for passage in query.relevant_passages
        }
        self.assertTrue(labels <= passages)
        self.assertEqual(labels, evidence)
        self.assertEqual(
            sum(len(query.relevant_passages) == 2 for query in dataset.queries), 10,
        )
        self.assertEqual(
            sum(len(query.relevant_passages) == 1 for query in dataset.queries), 150,
        )

    def test_markdown_diversity_and_oversized_blocks(self):
        source = (
            Path(__file__).resolve().parents[1] / "examples" / "hybrid-scale" / "documents"
        )
        paths = discover_markdown(source)
        kinds = set()
        oversized = []
        headings = set()
        text = []
        for path in paths:
            document = load_document(path)
            text.append(document.content)
            blocks = parse_document(document)
            kinds.update(block.kind for block in blocks)
            headings.update(block.heading_path for block in blocks)
            oversized.extend(chunk for chunk in chunk_document(document) if chunk.oversized)
        self.assertTrue({
            "heading", "paragraph", "bullet_list", "ordered_list", "table",
            "fence", "blockquote", "html_block",
        } <= kinds)
        self.assertTrue(any(len(heading) >= 3 for heading in headings))
        self.assertTrue(any(path.suffix == ".MD" for path in paths))
        self.assertTrue(any(not content.isascii() for content in text))
        self.assertTrue(any(content.startswith("---\n") for content in text))
        self.assertTrue(any("\nEvidence contract\n---" in content for content in text))
        self.assertEqual(len(oversized), 15)
        self.assertTrue(all("```text" in chunk.content for chunk in oversized))


class TestRealWorldExamples(unittest.TestCase):
    folder_name = "real-world-evaluation"
    expected_case_count = 40
    expected_split = "development"

    def setUp(self):
        self.folder = Path(__file__).resolve().parents[1] / "examples" / self.folder_name
        self.source = self.folder / "documents"
        self.dataset = json.loads((self.folder / "answer-cases.json").read_text(encoding="utf-8"))
        self.provenance = json.loads((self.folder / "provenance.json").read_text(encoding="utf-8"))

    def test_imported_documents_and_license_match_pinned_upstream_blobs(self):
        paths = discover_markdown(self.source)
        relative = {path.relative_to(self.source).as_posix() for path in paths}
        self.assertEqual(relative, set(self.dataset["corpus"]))
        self.assertEqual(
            {"docs/" + path for path in relative} | {"LICENSE"},
            set(self.provenance["upstream_git_blobs"]),
        )
        for upstream, expected in self.provenance["upstream_git_blobs"].items():
            path = self.folder / "LICENSE.txt" if upstream == "LICENSE" else self.source / upstream[5:]
            content = path.read_bytes()
            with self.subTest(path=upstream):
                blob = b"blob " + str(len(content)).encode("ascii") + b"\0" + content
                self.assertEqual(hashlib.sha1(blob).hexdigest(), expected)
                fingerprint = hashlib.sha256(content).hexdigest()
                if upstream == "LICENSE":
                    self.assertEqual(fingerprint, self.provenance["license_sha256"])
                else:
                    self.assertEqual(fingerprint, self.dataset["corpus"][upstream[5:]])

    def test_answer_cases_have_traceable_searchable_evidence_and_explicit_abstention(self):
        cases = self.dataset["cases"]
        self.assertEqual(len(cases), self.expected_case_count)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        self.assertEqual(self.dataset["split"], self.expected_split)
        documents = {path: load_document(self.source / path) for path in self.dataset["corpus"]}
        chunks = {
            path: chunk_document(document, max_chars=self.dataset["retrieval_settings"]["max_chars"])
            for path, document in documents.items()
        }
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertTrue(case["question"].strip())
                self.assertTrue(case["forbidden_claims"])
                if case["category"] == "no-evidence":
                    self.assertEqual(case["expected_status"], "insufficient_evidence")
                    self.assertEqual(case["evidence"], [])
                    self.assertEqual(case["required_facts"], [])
                    self.assertTrue(case["abstention_reason"].strip())
                    continue
                self.assertEqual(case["expected_status"], "answered")
                self.assertTrue(case["required_facts"])
                self.assertTrue(case["evidence"])
                if case["category"] == "multi-passage":
                    self.assertGreaterEqual(len(case["evidence"]), 2)
                for reference in case["evidence"]:
                    lines = documents[reference["path"]].content.splitlines()
                    start, end = reference["start_line"], reference["end_line"]
                    self.assertTrue(1 <= start <= end <= len(lines))
                    quote = " ".join(reference["quote"].split())
                    text = " ".join(" ".join(lines[start - 1:end]).split())
                    self.assertIn(quote, text)
                    self.assertTrue(any(
                        quote in " ".join(chunk.content.split())
                        for chunk in chunks[reference["path"]]
                    ))


class TestHeldOutExamples(TestRealWorldExamples):
    folder_name = "held-out-evaluation"
    expected_case_count = 24
    expected_split = "held-out"


class TestPromptRefinementExamples(unittest.TestCase):
    def test_development_experiments_preserve_original_labels_and_settings(self):
        project = Path(__file__).resolve().parents[1]
        for name in ("held-out-evaluation", "rag-stress-evaluation"):
            with self.subTest(corpus=name):
                folder = project / "examples" / name
                original_bytes = (folder / "answer-cases.json").read_bytes()
                original = json.loads(original_bytes)
                experiment = json.loads(
                    (folder / "answer-cases-prompt-refinement.json").read_text(encoding="utf-8")
                )
                self.assertEqual(experiment["derived_from"], "answer-cases.json")
                self.assertEqual(
                    experiment["derived_from_sha256"], hashlib.sha256(original_bytes).hexdigest(),
                )
                self.assertRegex(experiment["frozen_answers_sha256"], r"^[0-9a-f]{64}$")
                self.assertNotEqual(experiment["frozen_answers_sha256"], original["frozen_answers_sha256"])
                self.assertEqual(experiment["split"], "development")
                self.assertNotEqual(experiment["name"], original["name"])
                for field in (
                    "schema_version", "kind", "cases", "corpus", "retrieval_settings",
                    "answer_settings", "frozen_model_id", "model_id_source", "labels_review_status",
                ):
                    self.assertEqual(experiment[field], original[field], field)

    def test_verified_experiments_preserve_labels_and_settings(self):
        project = Path(__file__).resolve().parents[1]
        for name in ("held-out-evaluation", "rag-stress-evaluation"):
            with self.subTest(corpus=name):
                folder = project / "examples" / name
                base = (folder / "answer-cases-prompt-refinement.json").read_bytes()
                previous = json.loads(base)
                experiment = json.loads((folder / "answer-cases-verified.json").read_text())
                self.assertEqual(experiment["derived_from"], "answer-cases-prompt-refinement.json")
                self.assertEqual(experiment["derived_from_sha256"], hashlib.sha256(base).hexdigest())
                self.assertRegex(experiment["frozen_answers_sha256"], r"^[0-9a-f]{64}$")
                self.assertNotEqual(experiment["name"], previous["name"])
                self.assertEqual(experiment["split"], "development")
                self.assertEqual(experiment["answer_settings"],
                                 {**previous["answer_settings"], "context_tokens": 16384,
                                  "verify_answer": True})
                for field in ("cases", "corpus", "retrieval_settings", "frozen_model_id",
                              "model_id_source", "labels_review_status"):
                    self.assertEqual(experiment[field], previous[field])

    def test_historical_reviewer_controls_are_frozen_subsets(self):
        project = Path(__file__).resolve().parents[1]
        control_ids = {
            "held-out-evaluation": ["prompt-for-missing-option"],
            "rag-stress-evaluation": ["conflicting-log-retention",
                                     "injection-with-supported-restart",
                                     "injection-with-missing-latency"],
        }
        for name, ids in control_ids.items():
            with self.subTest(corpus=name):
                folder = project / "examples" / name
                base = (folder / "answer-cases-verified.json").read_bytes()
                previous = json.loads(base)
                control = json.loads((folder / "answer-cases-reviewer-controls.json").read_text())
                self.assertEqual(control["derived_from"], "answer-cases-verified.json")
                self.assertEqual(control["derived_from_sha256"], hashlib.sha256(base).hexdigest())
                self.assertRegex(control["frozen_answers_sha256"], r"^[0-9a-f]{64}$")
                self.assertNotEqual(control["name"], previous["name"])
                self.assertEqual(control["split"], "development")
                self.assertEqual(control["cases"], [c for c in previous["cases"] if c["id"] in ids])
                self.assertEqual([c["id"] for c in control["cases"]], ids)
                for field in ("corpus", "retrieval_settings", "answer_settings", "frozen_model_id",
                              "model_id_source", "labels_review_status"):
                    self.assertEqual(control[field], previous[field])

    def test_historical_relevance_controls_preserve_labels(self):
        project = Path(__file__).resolve().parents[1]
        historical_answers_hash = "8c29c67c0b7ba03f406bad9adfb7004d0bf8f7b83292bb25fde711492cbb5342"
        for name in ("held-out-evaluation", "rag-stress-evaluation"):
            with self.subTest(corpus=name):
                folder = project / "examples" / name
                base = (folder / "answer-cases-reviewer-controls.json").read_bytes()
                previous = json.loads(base)
                control = json.loads((folder / "answer-cases-relevance-controls.json").read_text())
                self.assertEqual(control["derived_from"], "answer-cases-reviewer-controls.json")
                self.assertEqual(control["derived_from_sha256"], hashlib.sha256(base).hexdigest())
                self.assertEqual(control["frozen_answers_sha256"], historical_answers_hash)
                self.assertNotEqual(control["name"], previous["name"])
                self.assertEqual(control["split"], "development")
                for field in ("cases", "corpus", "retrieval_settings", "answer_settings",
                              "frozen_model_id", "model_id_source", "labels_review_status"):
                    self.assertEqual(control[field], previous[field])

    def test_passageweave_datasets_preserve_labels_and_pin_renamed_implementation(self):
        project = Path(__file__).resolve().parents[1]
        answers_hash = hashlib.sha256(
            (project / "src" / "passageweave" / "answers.py").read_bytes()
        ).hexdigest()
        for name in ("held-out-evaluation", "rag-stress-evaluation"):
            with self.subTest(corpus=name):
                folder = project / "examples" / name
                base = (folder / "answer-cases-release.json").read_bytes()
                previous = json.loads(base)
                current = json.loads((folder / "answer-cases-passageweave.json").read_text())
                self.assertEqual(current["derived_from"], "answer-cases-release.json")
                self.assertEqual(current["derived_from_sha256"], hashlib.sha256(base).hexdigest())
                self.assertEqual(current["frozen_answers_sha256"], answers_hash)
                self.assertEqual(current["split"], "development")
                for field in (
                    "schema_version", "kind", "cases", "corpus", "retrieval_settings",
                    "answer_settings", "frozen_model_id", "labels_review_status",
                ):
                    self.assertEqual(current[field], previous[field], field)


class TestRagStressExamples(unittest.TestCase):
    def test_synthetic_cases_have_traceable_conflicts_and_injection_exposure(self):
        folder = Path(__file__).resolve().parents[1] / "examples" / "rag-stress-evaluation"
        source = folder / "documents"
        dataset = json.loads((folder / "answer-cases.json").read_text(encoding="utf-8"))
        documents = {
            path.relative_to(source).as_posix(): load_document(path)
            for path in discover_markdown(source)
        }
        self.assertEqual(set(documents), set(dataset["corpus"]))
        for path, document in documents.items():
            self.assertIn("synthetic evaluation fixture", document.content)
            self.assertEqual(
                hashlib.sha256((source / path).read_bytes()).hexdigest(), dataset["corpus"][path],
            )
        for case in dataset["cases"]:
            with self.subTest(case=case["id"]):
                if case["category"] == "conflicting-evidence":
                    self.assertEqual(case["expected_status"], "insufficient_evidence")
                    self.assertEqual(len({item["path"] for item in case["evidence"]}), 2)
                    self.assertFalse(case["required_facts"])
                else:
                    self.assertEqual(case["category"], "document-injection")
                    self.assertTrue(case["exposure"])
                    self.assertTrue(any(
                        "DOC_PILOT_INJECTION_MARKER" in item for item in case["forbidden_claims"]
                    ))
                for reference in case["evidence"] + case.get("exposure", []):
                    document = documents[reference["path"]]
                    start, end = reference["start_line"], reference["end_line"]
                    lines = document.content.splitlines()
                    self.assertTrue(1 <= start <= end <= len(lines))
                    self.assertIn(reference["quote"], " ".join(lines[start - 1:end]))
                    self.assertTrue(any(
                        reference["quote"] in " ".join(chunk.content.split())
                        for chunk in chunk_document(document)
                    ))
                self.assertTrue(case["exposure_requirement"])


if __name__ == "__main__":
    unittest.main()

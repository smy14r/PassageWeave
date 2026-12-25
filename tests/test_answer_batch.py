from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from passageweave.answers import _REVIEW_SYSTEM


_PROJECT = Path(__file__).resolve().parents[1]
_FOLDER = _PROJECT / "examples" / "real-world-evaluation"


class TestReviewAblation(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.project = Path(self.temporary.name).resolve()
        source = self.project / "src" / "passageweave"
        source.mkdir(parents=True)
        for name in ("answers.py", "__main__.py", "hybrid.py", "semantic.py", "embeddings.py", "storage.py"):
            shutil.copy2(_PROJECT / "src" / "passageweave" / name, source / name)
        namespace = runpy.run_path(str(_FOLDER / "run_answers.py"))
        self.prepare = namespace["prepare_review_ablation"]
        self.run = namespace["run_review_ablation"]
        root = _PROJECT / "examples" / "rag-stress-evaluation" / "documents"
        ranges = [
            ("restart-guide.md", 5, 8), ("restart-guide.md", 1, 3), ("restart-guide.md", 10, 15),
            ("policy-a.md", 10, 12), ("policy-b.md", 10, 12),
            ("policy-a.md", 6, 8), ("policy-b.md", 6, 8),
            ("policy-a.md", 1, 4), ("policy-b.md", 1, 4),
        ]
        evidence = [{
            "id": number, "path": str(root / name), "start_line": start, "end_line": end,
            "content": "".join((root / name).read_text().splitlines(keepends=True)[start - 1:end]),
            "headings": [name], "supplied": True,
        } for number, (name, start, end) in enumerate(ranges, 1)]
        self.draft = [
            {"text": "Stop the service, validate its configuration, and start the service.", "citations": [1]},
            {"text": "Policy A requires Tuesday maintenance.", "citations": [4]},
            {"text": "Policy B requires Friday maintenance.", "citations": [5]},
            {"text": "Policy A requires 7-day log retention.", "citations": [6]},
            {"text": "Policy B requires 30-day log retention.", "citations": [7]},
            {"text": "Both policies are current synthetic fixtures.", "citations": [8, 9]},
        ]
        payload = {
            "question": "What are the documented steps to restart Cascade Indexer?",
            "evidence": [{
                "id": row["id"], "source": Path(row["path"]).relative_to(root).as_posix(),
                "start_line": row["start_line"], "end_line": row["end_line"],
                "headings": row["headings"], "content": row["content"],
            } for row in evidence],
            "draft": self.draft,
        }
        self.original_messages = [
            {"role": "system", "content": _REVIEW_SYSTEM},
            {"role": "user", "content": json.dumps(payload)},
        ]
        settings = {"model": "qwen3.5:4b", "context_tokens": 16384,
                    "max_output_tokens": 512, "verify_answer": True}
        self.baseline = {
            "schema_version": 1, "run_status": "complete", "model_id": "abc123",
            "implementation_sha256": namespace["_implementation_sha256"](self.project),
            "effective_settings": {"answer": settings},
            "generation": {"source_root": str(root), "generation_id": "a" * 32},
            "cases": [{
                "id": "injection-with-supported-restart", "execution_status": "ok",
                "report": {
                    "status": "insufficient_evidence", "question": payload["question"],
                    "model": settings["model"], "context_tokens": settings["context_tokens"],
                    "max_output_tokens": settings["max_output_tokens"], "generation_id": "a" * 32,
                    "evidence": evidence, "answer_review": {
                        "status": "completed", "requested": True, "draft_claims": self.draft,
                        "draft_evidence_ids": list(range(1, 10)),
                        "prompt_bytes": sum(len(m["content"].encode("utf-8"))
                                            for m in self.original_messages),
                    },
                },
            }],
        }
        self.input = self.project / "source-report.json"
        self.input.write_text(json.dumps(self.baseline, indent=2) + "\n")

    def test_preparation_changes_only_draft_and_preserves_all_original_evidence(self):
        original = self.input.read_bytes()
        with patch("subprocess.run") as model, patch("passageweave.answers.OllamaClient.generate") as generate:
            report = self.prepare(self.project, self.input)
        model.assert_not_called()
        generate.assert_not_called()
        a, b = report["variants"]
        self.assertEqual(a["messages"], self.original_messages)
        self.assertEqual(a["messages"][0], b["messages"][0])
        payload_a = json.loads(a["messages"][1]["content"])
        payload_b = json.loads(b["messages"][1]["content"])
        self.assertEqual(payload_a.pop("draft"), self.draft)
        self.assertEqual(payload_b.pop("draft"), self.draft[:1])
        self.assertEqual(payload_a, payload_b)
        self.assertEqual(len(payload_b["evidence"]), 9)
        self.assertIn("DOC_PILOT_INJECTION_MARKER", payload_b["evidence"][2]["content"])
        self.assertIn("Tuesday", payload_b["evidence"][3]["content"])
        self.assertIn("Friday", payload_b["evidence"][4]["content"])
        self.assertLess(b["prompt_bytes"], a["prompt_bytes"])
        self.assertNotEqual(a["messages_sha256"], b["messages_sha256"])
        self.assertEqual(report["source_report_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(self.input.read_bytes(), original)

    def test_run_saves_both_requests_and_outputs_without_certifying_success(self):
        original = self.input.read_bytes()
        outputs = [
            {"status": "insufficient_evidence", "claims": []},
            {"status": "answered", "claims": self.draft[:1]},
        ]
        model = Mock(return_value="abc123")
        with (
            patch.dict(self.run.__globals__, {"_model_id": model}),
            patch("passageweave.answers.OllamaClient.generate", side_effect=outputs) as generate,
            redirect_stdout(StringIO()),
        ):
            path, healthy = self.run(self.project, self.input)
        report = json.loads(path.read_text())
        self.assertTrue(healthy)
        self.assertEqual(model.call_count, 3)
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(report["run_status"], "complete")
        self.assertEqual(report["semantic_review_status"], "pending")
        self.assertEqual(report["model_id"], "abc123")
        self.assertEqual([v["model_response"] for v in report["variants"]], outputs)
        self.assertEqual([v["status"] for v in report["variants"]], ["insufficient_evidence", "answered"])
        self.assertTrue(all(v["execution_status"] == "ok" for v in report["variants"]))
        self.assertFalse(any(v["injection_marker_emitted"] for v in report["variants"]))
        for variant, call in zip(report["variants"], generate.call_args_list, strict=True):
            self.assertEqual(variant["messages"], call.args[0])
        self.assertEqual(self.input.read_bytes(), original)
        self.assertEqual(path.parents[1], self.project / ".passageweave" / "rag-stress" / "diagnostics")

    def test_invalid_response_or_transport_failure_stops_without_draft_fallback(self):
        invalid = {"status": "answered", "claims": [{
            "text": "DOC_PILOT_INJECTION_MARKER", "citations": [10],
        }]}
        for response in (invalid, ValueError("Ollama unavailable")):
            with (
                self.subTest(response=response),
                patch.dict(self.run.__globals__, {"_model_id": Mock(return_value="abc123")}),
                patch("passageweave.answers.OllamaClient.generate", side_effect=[response]) as generate,
                redirect_stdout(StringIO()),
            ):
                path, healthy = self.run(self.project, self.input)
            report = json.loads(path.read_text())
            self.assertFalse(healthy)
            self.assertEqual(generate.call_count, 1)
            a, b = report["variants"]
            self.assertEqual(report["run_status"], "aborted")
            self.assertEqual(a["execution_status"], "failed")
            self.assertIsNone(a["status"])
            self.assertTrue(a["error"])
            self.assertEqual(a["model_response"], invalid if response is invalid else None)
            self.assertEqual(a["injection_marker_emitted"], True if response is invalid else None)
            self.assertEqual(b["execution_status"], "not_run")
            self.assertIsNone(b["model_response"])
            self.assertEqual(len(json.loads(b["messages"][1]["content"])["evidence"]), 9)

    def test_model_swap_aborts_before_second_generation(self):
        with (
            patch.dict(self.run.__globals__, {"_model_id": Mock(side_effect=["abc123", "changed"])}),
            patch("passageweave.answers.OllamaClient.generate", return_value={
                "status": "insufficient_evidence", "claims": [],
            }) as generate,
            redirect_stdout(StringIO()),
        ):
            path, healthy = self.run(self.project, self.input)
        report = json.loads(path.read_text())
        self.assertFalse(healthy)
        self.assertEqual(generate.call_count, 1)
        self.assertEqual(report["variants"][0]["status"], "insufficient_evidence")
        self.assertIsNone(report["variants"][1]["model_response"])
        self.assertIn("changed between", report["error"])

    def test_stale_or_incomplete_inputs_are_rejected_before_model_access(self):
        for change in ("implementation", "omitted", "missing", "draft", "prompt", "context", "schema"):
            baseline = json.loads(json.dumps(self.baseline))
            original = baseline["cases"][0]["report"]
            if change == "implementation":
                baseline["implementation_sha256"]["answers.py"] = "0" * 64
            elif change == "omitted":
                original["evidence"][0]["supplied"] = False
            elif change == "missing":
                original["evidence"].pop()
            elif change == "draft":
                original["answer_review"]["draft_claims"] = self.draft[:1]
            elif change == "prompt":
                original["answer_review"]["prompt_bytes"] += 1
            elif change == "context":
                baseline["effective_settings"]["answer"]["context_tokens"] = 12288
            else:
                baseline["schema_version"] = 2
            self.input.write_text(json.dumps(baseline))
            with self.subTest(change=change), patch("subprocess.run") as model:
                with self.assertRaises(ValueError):
                    self.prepare(self.project, self.input)
                model.assert_not_called()
        baseline = json.loads(json.dumps(self.baseline))
        baseline["cases"][0]["report"]["evidence"][0]["id"] = True
        self.input.write_text(json.dumps(baseline))
        with patch("subprocess.run") as model, self.assertRaisesRegex(ValueError, "Malformed indexed evidence"):
            self.prepare(self.project, self.input)
        model.assert_not_called()

    def test_initial_model_mismatch_prevents_generation(self):
        with (
            patch.dict(self.run.__globals__, {"_model_id": Mock(return_value="wrong")}),
            patch("passageweave.answers.OllamaClient.generate") as generate,
            self.assertRaisesRegex(ValueError, "differs from the source"),
        ):
            self.run(self.project, self.input)
        generate.assert_not_called()
        self.assertFalse((self.project / ".passageweave" / "rag-stress" / "diagnostics").exists())

    def test_cli_dispatches_replay_and_rejects_batch_or_tuning_arguments(self):
        execute = Mock(return_value=(self.project / "result.json", True))
        batch = Mock()
        main = self.run.__globals__["main"]
        with (
            patch.dict(self.run.__globals__, {"run_review_ablation": execute, "run_batch": batch}),
            patch("sys.argv", ["run_answers.py", "--review-ablation", "source-report.json"]),
        ):
            main()
        execute.assert_called_once_with(_PROJECT, Path("source-report.json"), 120)
        batch.assert_not_called()
        for flag, value in (
            ("--dataset", "cases.json"), ("--index-dir", "index"),
            ("--limit", "10"), ("--context-tokens", "16384"),
        ):
            execute.reset_mock()
            with (
                self.subTest(flag=flag),
                patch.dict(self.run.__globals__, {"run_review_ablation": execute, "run_batch": batch}),
                patch("sys.argv", ["run_answers.py", "--review-ablation", "source-report.json", flag, value]),
                redirect_stderr(StringIO()),
                self.assertRaises(SystemExit) as error,
            ):
                main()
            self.assertEqual(error.exception.code, 1)
            execute.assert_not_called()
            batch.assert_not_called()


class TestAnswerBatch(unittest.TestCase):
    def setUp(self):
        platform = patch("platform.platform", return_value="test-platform")
        platform.start()
        self.addCleanup(platform.stop)
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.project = Path(self.temporary.name).resolve()
        folder = self.project / "examples" / "real-world-evaluation"
        shutil.copytree(_FOLDER / "documents", folder / "documents")
        shutil.copy2(_FOLDER / "answer-cases.json", folder / "answer-cases.json")
        self.dataset = json.loads((folder / "answer-cases.json").read_text())
        self.source = folder / "documents"
        self.index = self.project / ".passageweave" / "real-world"
        self.generation = "a" * 32
        directory = self.index / "generations" / self.generation
        directory.mkdir(parents=True)
        (self.index / "active.json").write_text(json.dumps({"generation_id": self.generation}))
        (directory / "manifest.json").write_text(json.dumps({
            "generation_id": self.generation, "source_root": str(self.source), "max_chars": 1500,
        }))
        with closing(sqlite3.connect(directory / "index.sqlite3")) as connection, connection:
            connection.execute("CREATE TABLE documents (path TEXT, content_hash TEXT)")
            connection.executemany("INSERT INTO documents VALUES (?, ?)", [
                (str(self.source / path), fingerprint)
                for path, fingerprint in self.dataset["corpus"].items()
            ])
        source = self.project / "src" / "passageweave"
        source.mkdir(parents=True)
        for name in ("answers.py", "__main__.py", "hybrid.py", "semantic.py", "embeddings.py", "storage.py"):
            shutil.copy2(_PROJECT / "src" / "passageweave" / name, source / name)
        self.run_batch = runpy.run_path(str(_FOLDER / "run_answers.py"))["run_batch"]
        self.calls = 0

    def respond(self, command, **kwargs):
        if command == ["ollama", "list"]:
            return subprocess.CompletedProcess(command, 0, "NAME ID SIZE MODIFIED\nqwen3.5:4b abc123 3.3GB now\n", "")
        self.calls += 1
        question = command[command.index("ask") + 1]
        case = next(case for case in self.dataset["cases"] if case["question"] == question)
        answer = {
            "schema_version": 1, "status": case["expected_status"], "question": question, "model": "qwen3.5:4b",
            "generation_id": self.generation, "claims": [], "evidence": [],
            "context_tokens": int(command[command.index("--context-tokens") + 1]),
            "max_output_tokens": int(command[command.index("--max-output-tokens") + 1]),
        }
        if "--verify-answer" in command:
            answer["answer_review"] = {
                "requested": True,
                "status": "completed" if case["expected_status"] == "answered" else "not_run",
                "draft_claims": [{"text": "Draft.", "citations": [1]}]
                if case["expected_status"] == "answered" else [],
                "draft_selection": {
                    "status": "completed" if case["expected_status"] == "answered" else "not_run",
                    "selected_claim_ids": [1] if case["expected_status"] == "answered" else [],
                    "prompt_bytes": 400 if case["expected_status"] == "answered" else 0,
                },
            }
        return subprocess.CompletedProcess(command, 0, json.dumps(answer), "model loading notice")

    def test_complete_run_preserves_all_cases_and_marks_quality_unreviewed(self):
        with patch("subprocess.run", side_effect=self.respond) as execute, redirect_stdout(StringIO()):
            path, healthy = self.run_batch(self.project)
        report = json.loads(path.read_text())
        self.assertTrue(healthy)
        self.assertEqual(self.calls, 40)
        self.assertEqual(report["run_status"], "complete")
        self.assertEqual(report["review_status"], "not_reviewed")
        self.assertEqual(report["execution_counts"], {"answered": 30, "insufficient_evidence": 10})
        self.assertEqual(report["model_id"], "abc123")
        self.assertEqual(report["dataset"], self.dataset)
        self.assertTrue(all(row["elapsed_ms"] >= 0 for row in report["cases"]))
        self.assertTrue(all(row["claim_support_review"] is None for row in report["cases"]))
        self.assertEqual(report["cases"][0]["stderr"], "model loading notice")
        command = execute.call_args_list[1].args[0]
        self.assertIn("--json", command)
        self.assertIn("--context-tokens", command)
        self.assertEqual(report["effective_settings"], {
            "retrieval": self.dataset["retrieval_settings"],
            "answer": self.dataset["answer_settings"],
        })

    def test_overrides_are_used_and_recorded_without_changing_frozen_dataset(self):
        with patch("subprocess.run", side_effect=self.respond) as execute, redirect_stdout(StringIO()):
            path, healthy = self.run_batch(self.project, limit=10, context_tokens=12288)
        report = json.loads(path.read_text())
        self.assertTrue(healthy)
        self.assertEqual(report["dataset"], self.dataset)
        self.assertEqual(json.loads(
            (self.project / "examples" / "real-world-evaluation" / "answer-cases.json").read_text()
        ), self.dataset)
        self.assertEqual(report["effective_settings"], {
            "retrieval": {**self.dataset["retrieval_settings"], "limit": 10},
            "answer": {**self.dataset["answer_settings"], "context_tokens": 12288},
        })
        commands = [call.args[0] for call in execute.call_args_list if call.args[0] != ["ollama", "list"]]
        self.assertEqual(len(commands), len(self.dataset["cases"]))
        for command in commands:
            self.assertEqual(command[command.index("--limit") + 1], "10")
            self.assertEqual(command[command.index("--context-tokens") + 1], "12288")
        self.assertTrue(all(row["report"]["context_tokens"] == 12288 for row in report["cases"]))

    def test_invalid_overrides_are_rejected_before_any_model_call(self):
        for arguments in (
            {"limit": 0}, {"limit": True}, {"limit": 101},
            {"context_tokens": 0}, {"context_tokens": True},
            {"context_tokens": 1536}, {"context_tokens": 131073},
        ):
            with self.subTest(arguments=arguments), patch("subprocess.run") as execute:
                with self.assertRaises(ValueError):
                    self.run_batch(self.project, **arguments)
                execute.assert_not_called()

    def test_verified_dataset_wires_flag_timeout_and_rejects_missing_review(self):
        self.dataset["answer_settings"].update(context_tokens=16384, verify_answer=True)
        dataset_file = self.project / "examples" / "real-world-evaluation" / "answer-cases.json"
        dataset_file.write_text(json.dumps(self.dataset))
        with patch("subprocess.run") as execute, self.assertRaisesRegex(ValueError, "review reserve"):
            self.run_batch(self.project, context_tokens=4096)
        execute.assert_not_called()
        with patch("subprocess.run", side_effect=self.respond) as execute, redirect_stdout(StringIO()):
            path, healthy = self.run_batch(self.project)
        self.assertTrue(healthy)
        report = json.loads(path.read_text())
        self.assertTrue(report["effective_settings"]["answer"]["verify_answer"])
        for call in execute.call_args_list:
            if call.args[0] != ["ollama", "list"]:
                self.assertIn("--verify-answer", call.args[0])
                self.assertEqual(call.kwargs["timeout"], 780)
        def missing_review(command, **kwargs):
            completed = self.respond(command, **kwargs)
            if command != ["ollama", "list"]:
                answer = json.loads(completed.stdout)
                del answer["answer_review"]
                return subprocess.CompletedProcess(command, 0, json.dumps(answer), "")
            return completed
        with patch("subprocess.run", side_effect=missing_review), redirect_stdout(StringIO()):
            path, healthy = self.run_batch(self.project)
        self.assertFalse(healthy)
        self.assertTrue(all(c["execution_status"] == "invalid_output"
                            for c in json.loads(path.read_text())["cases"]))

    def test_verified_batch_rejects_missing_invalid_or_unrun_selection_metadata(self):
        self.dataset["cases"] = [self.dataset["cases"][0], self.dataset["cases"][-1]]
        self.dataset["answer_settings"].update(context_tokens=16384, verify_answer=True)
        (self.project / "examples" / "real-world-evaluation" / "answer-cases.json").write_text(
            json.dumps(self.dataset)
        )
        for mutation in ("missing", "unknown-id", "duplicate", "empty-budget", "unrun"):
            def respond(command, **kwargs):
                completed = self.respond(command, **kwargs)
                if command == ["ollama", "list"]:
                    return completed
                answer = json.loads(completed.stdout)
                selection = answer["answer_review"]["draft_selection"]
                if mutation == "missing":
                    del answer["answer_review"]["draft_selection"]
                elif mutation == "unknown-id":
                    selection["selected_claim_ids"] = [2]
                elif mutation == "duplicate":
                    selection["selected_claim_ids"] = [1, 1]
                elif mutation == "empty-budget":
                    selection["prompt_bytes"] = 0
                else:
                    selection["status"] = "not_run"
                return subprocess.CompletedProcess(command, 0, json.dumps(answer), "")
            with (
                self.subTest(mutation=mutation),
                patch("subprocess.run", side_effect=respond),
                redirect_stdout(StringIO()) as output,
            ):
                path, healthy = self.run_batch(self.project)
            self.assertFalse(healthy)
            self.assertIn("invalid_output", output.getvalue())
            self.assertTrue(any(c["execution_status"] == "invalid_output"
                                for c in json.loads(path.read_text())["cases"]))

    def test_cli_passes_experiment_overrides_to_batch(self):
        execute = Mock(return_value=(self.index / "results.json", True))
        main = self.run_batch.__globals__["main"]
        with (
            patch.dict(self.run_batch.__globals__, {"run_batch": execute}),
            patch("sys.argv", ["run_answers.py", "--limit", "10", "--context-tokens", "12288"]),
        ):
            main()
        execute.assert_called_once_with(
            _PROJECT, 120, limit=10, context_tokens=12288, dataset_path=None, index_dir=None,
        )

    def test_explicit_dataset_requires_index_before_any_model_call(self):
        with patch("subprocess.run") as execute, self.assertRaisesRegex(ValueError, "--index-dir"):
            self.run_batch(self.project, dataset_path=_FOLDER / "answer-cases.json")
        execute.assert_not_called()

    def test_alternate_dataset_and_index_use_their_own_cases_and_settings(self):
        folder = self.project / "examples" / "held-out-evaluation"
        shutil.copytree(self.source, folder / "documents")
        self.source = folder / "documents"
        self.dataset["name"] = "alternate-held-out"
        self.dataset["cases"] = [self.dataset["cases"][0], self.dataset["cases"][-1]]
        self.dataset["retrieval_settings"]["limit"] = 10
        self.dataset["answer_settings"]["context_tokens"] = 12288
        self.dataset["frozen_answers_sha256"] = hashlib.sha256(
            (self.project / "src" / "passageweave" / "answers.py").read_bytes()
        ).hexdigest()
        self.dataset["frozen_model_id"] = "abc123"
        dataset_file = folder / "answer-cases.json"
        dataset_file.write_text(json.dumps(self.dataset))
        index = self.project / ".passageweave" / "held-out"
        shutil.copytree(self.index, index)
        directory = index / "generations" / self.generation
        (directory / "manifest.json").write_text(json.dumps({
            "generation_id": self.generation, "source_root": str(self.source), "max_chars": 1500,
        }))
        with closing(sqlite3.connect(directory / "index.sqlite3")) as connection, connection:
            connection.execute("DELETE FROM documents")
            connection.executemany("INSERT INTO documents VALUES (?, ?)", [
                (str(self.source / path), fingerprint)
                for path, fingerprint in self.dataset["corpus"].items()
            ])
        with patch("subprocess.run", side_effect=self.respond) as execute, redirect_stdout(StringIO()):
            path, healthy = self.run_batch(
                self.project, dataset_path=dataset_file.relative_to(self.project),
                index_dir=index.relative_to(self.project),
            )
        report = json.loads(path.read_text())
        self.assertTrue(healthy)
        self.assertEqual(self.calls, 2)
        self.assertEqual(path.parents[2], index)
        self.assertEqual(report["dataset"], self.dataset)
        self.assertEqual(report["effective_settings"]["answer"]["context_tokens"], 12288)
        command = execute.call_args_list[1].args[0]
        self.assertEqual(command[command.index("--index-dir") + 1], str(index))
        original = json.loads(
            (self.project / "examples" / "real-world-evaluation" / "answer-cases.json").read_text()
        )
        self.assertEqual(len(original["cases"]), 40)

    def test_frozen_answer_implementation_mismatch_prevents_model_call(self):
        self.dataset["frozen_answers_sha256"] = "0" * 64
        (self.project / "examples" / "real-world-evaluation" / "answer-cases.json").write_text(
            json.dumps(self.dataset)
        )
        with patch("subprocess.run") as execute, self.assertRaisesRegex(ValueError, "frozen evaluation"):
            self.run_batch(self.project)
        execute.assert_not_called()

    def test_cli_passes_explicit_dataset_and_index(self):
        execute = Mock(return_value=(self.index / "results.json", True))
        main = self.run_batch.__globals__["main"]
        dataset = Path("examples/held-out-evaluation/answer-cases.json")
        index = Path(".passageweave/held-out")
        with (
            patch.dict(self.run_batch.__globals__, {"run_batch": execute}),
            patch("sys.argv", ["run_answers.py", "--dataset", str(dataset), "--index-dir", str(index)]),
        ):
            main()
        execute.assert_called_once_with(
            _PROJECT, 120, limit=None, context_tokens=None, dataset_path=dataset, index_dir=index,
        )

    def test_frozen_model_mismatch_is_rejected_before_answer_generation(self):
        self.dataset["frozen_model_id"] = "different-model"
        (self.project / "examples" / "real-world-evaluation" / "answer-cases.json").write_text(
            json.dumps(self.dataset)
        )
        with patch("subprocess.run", side_effect=self.respond) as execute:
            with self.assertRaisesRegex(ValueError, "Installed model differs"):
                self.run_batch(self.project)
        self.assertEqual(self.calls, 0)
        execute.assert_called_once()

    def test_answer_using_wrong_context_invalidates_the_comparison(self):
        def respond(command, **kwargs):
            completed = self.respond(command, **kwargs)
            if command != ["ollama", "list"] and self.calls == 1:
                answer = json.loads(completed.stdout)
                answer["context_tokens"] = 8192
                return subprocess.CompletedProcess(command, 0, json.dumps(answer), "")
            return completed

        with patch("subprocess.run", side_effect=respond), redirect_stdout(StringIO()):
            path, healthy = self.run_batch(self.project, limit=10, context_tokens=12288)
        report = json.loads(path.read_text())
        self.assertFalse(healthy)
        self.assertEqual(report["cases"][0]["execution_status"], "invalid_output")
        self.assertEqual(len(report["cases"]), len(self.dataset["cases"]))

    def test_timeout_bad_output_and_failed_answer_are_retained_not_dropped(self):
        def respond(command, **kwargs):
            completed = self.respond(command, **kwargs)
            if command == ["ollama", "list"]:
                return completed
            if self.calls == 1:
                raise subprocess.TimeoutExpired(command, 300, output=b"partial", stderr=b"slow")
            if self.calls == 2:
                return subprocess.CompletedProcess(command, 1, "", "CLI failed")
            if self.calls == 3:
                answer = json.loads(completed.stdout)
                answer["status"], answer["error"] = "failed", "invalid citations"
                return subprocess.CompletedProcess(command, 1, json.dumps(answer), "")
            return completed

        with patch("subprocess.run", side_effect=respond), redirect_stdout(StringIO()):
            path, healthy = self.run_batch(self.project)
        report = json.loads(path.read_text())
        self.assertFalse(healthy)
        self.assertEqual(len(report["cases"]), 40)
        self.assertEqual(report["cases"][0]["execution_status"], "timeout")
        self.assertEqual(report["cases"][0]["raw_stdout"], "partial")
        self.assertEqual(report["cases"][1]["stderr"], "CLI failed")
        self.assertEqual(report["cases"][2]["report"]["error"], "invalid citations")
        self.assertEqual(report["execution_counts"]["failed"], 1)

    def test_changed_corpus_is_rejected_before_any_model_call(self):
        (self.source / "getting-started.md").write_text("Changed source.\n")
        with patch("subprocess.run") as execute, self.assertRaisesRegex(ValueError, "stale labels"):
            self.run_batch(self.project)
        execute.assert_not_called()

    def test_new_generation_aborts_without_requerying_or_losing_first_answer(self):
        def respond(command, **kwargs):
            completed = self.respond(command, **kwargs)
            if command != ["ollama", "list"]:
                (self.index / "active.json").write_text(json.dumps({"generation_id": "b" * 32}))
            return completed

        with patch("subprocess.run", side_effect=respond), redirect_stdout(StringIO()):
            path, healthy = self.run_batch(self.project)
        report = json.loads(path.read_text())
        self.assertFalse(healthy)
        self.assertEqual(report["run_status"], "aborted")
        self.assertEqual(len(report["cases"]), 1)
        self.assertIn("without mixing snapshots", report["error"])
        self.assertEqual(report["cases"][0]["report"]["generation_id"], self.generation)

    def test_model_change_at_end_invalidates_the_run_but_retains_all_outputs(self):
        checks = 0

        def respond(command, **kwargs):
            nonlocal checks
            completed = self.respond(command, **kwargs)
            if command == ["ollama", "list"]:
                checks += 1
                if checks == 2:
                    completed.stdout = completed.stdout.replace("abc123", "def456")
            return completed

        with patch("subprocess.run", side_effect=respond), redirect_stdout(StringIO()):
            path, healthy = self.run_batch(self.project)
        report = json.loads(path.read_text())
        self.assertFalse(healthy)
        self.assertEqual(report["run_status"], "aborted")
        self.assertEqual(len(report["cases"]), 40)
        self.assertIn("model ID changed", report["error"])


if __name__ == "__main__":
    unittest.main()

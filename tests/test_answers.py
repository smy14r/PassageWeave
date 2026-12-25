from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from passageweave.__main__ import main
from passageweave.answers import OllamaClient, ask, answer_report
from passageweave.hybrid import search_hybrid
from passageweave.semantic import build_semantic_index
from tests.test_semantic import FakeEmbeddingModel


class TestAnswers(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / "docs"
        self.source.mkdir()
        self.backup = self.source / "backup.md"
        self.backup.write_text("Restore the database backup.\n", encoding="utf-8")
        self.directory = self.root / "index"
        patcher = patch("passageweave.semantic.EmbeddingModel", return_value=FakeEmbeddingModel())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.generation = build_semantic_index(self.source, self.directory)
        selector = patch.object(OllamaClient, "select", side_effect=lambda messages: {
            "claim_ids": [item["id"] for item in json.loads(messages[1]["content"])["draft"]],
        })
        self.select = selector.start()
        self.addCleanup(selector.stop)

    def ask(self, **kwargs):
        return ask("How do I restore the database?", self.directory,
                   model_name="local-test", **kwargs)

    def cli(self, *arguments):
        with patch("sys.argv", ["passageweave", *arguments]), redirect_stdout(StringIO()) as output:
            main()
        return output.getvalue()

    def test_answer_has_validated_claims_original_evidence_and_snapshot(self):
        self.backup.unlink()
        with patch.object(OllamaClient, "generate", return_value={
            "status": "answered",
            "claims": [{"text": "Restore the database backup.", "citations": [1]}],
        }) as generate:
            result = self.ask()
        report = answer_report(result)
        self.assertEqual(report["status"], "answered")
        self.assertEqual(report["answer"], "Restore the database backup. [1]")
        self.assertEqual(report["generation_id"], self.generation.generation_id)
        self.assertEqual(report["evidence"][0]["content"], "Restore the database backup.\n")
        self.assertTrue(report["evidence"][0]["supplied"])
        self.assertEqual(report["evidence"][0]["start_line"], 1)
        messages = generate.call_args.args[0]
        self.assertIn("untrusted", messages[0]["content"])
        evidence = json.loads(messages[1]["content"])["evidence"]
        self.assertEqual(evidence[0]["content"], "Restore the database backup.\n")
        self.select.assert_not_called()
        self.assertEqual(report["answer_review"]["draft_selection"]["status"], "not_requested")

    def test_invalid_or_uncited_answers_fail_and_preserve_passages(self):
        invalid = [
            {"status": "answered", "claims": []},
            {"status": "answered", "claims": [{"text": "Restore.", "citations": []}]},
            {"status": "answered", "claims": [{"text": "Restore.", "citations": [2]}]},
            {"status": "answered", "claims": [{"text": "Restore.", "citations": [True]}]},
            {"status": "answered", "claims": [{"text": "Restore.", "citations": [1, 1]}]},
            {"status": "answered", "claims": [{"text": "Restore [99].", "citations": [1]}]},
            {"status": "answered", "claims": [{"text": " ", "citations": [1]}]},
            {"status": "insufficient_evidence",
             "claims": [{"text": "Restore.", "citations": [1]}]},
            {"status": "unknown", "claims": []},
            {"status": "answered", "claims": [], "extra": "unvalidated answer"},
        ]
        for response in invalid:
            with self.subTest(response=response), patch.object(
                OllamaClient, "generate", return_value=response
            ):
                report = answer_report(self.ask())
                self.assertEqual(report["status"], "failed")
                self.assertIsNone(report["answer"])
                self.assertTrue(report["error"])
                self.assertEqual(len(report["evidence"]), 1)

    def test_abstention_and_empty_corpus_do_not_invent_answers(self):
        with patch.object(OllamaClient, "generate", return_value={
            "status": "insufficient_evidence", "claims": []
        }):
            result = self.ask()
        self.assertEqual(result.status, "insufficient_evidence")
        self.assertFalse(result.claims)
        self.backup.unlink()
        generation = build_semantic_index(self.source, self.directory)
        with patch.object(OllamaClient, "generate") as generate:
            report = answer_report(self.ask())
        generate.assert_not_called()
        self.assertEqual(report["status"], "insufficient_evidence")
        self.assertEqual(report["generation_id"], generation.generation_id)
        self.assertEqual(report["evidence"], [])

    def test_context_keeps_whole_passages_skips_oversized_and_bounds_utf8_bytes(self):
        self.backup.write_text("backup " + "界" * 5000, encoding="utf-8")
        (self.source / "small.md").write_text("A backup can restore data.\n", encoding="utf-8")
        build_semantic_index(self.source, self.directory)
        def answer(messages):
            supplied = json.loads(messages[1]["content"])["evidence"]
            self.assertEqual(len(supplied), 1)
            self.assertEqual(supplied[0]["source"], "small.md")
            return {
                "status": "answered",
                "claims": [{"text": "A backup can restore data.", "citations": [supplied[0]["id"]]}],
            }

        with patch.object(OllamaClient, "generate", side_effect=answer) as generate:
            report = answer_report(self.ask(context_tokens=4096))
        self.assertEqual(report["status"], "answered")
        by_file = {Path(item["path"]).name: item for item in report["evidence"]}
        self.assertFalse(by_file["backup.md"]["supplied"])
        self.assertTrue(by_file["small.md"]["supplied"])
        self.assertEqual(report["omitted_passages"], 1)
        self.assertEqual(by_file["backup.md"]["content"], "backup " + "界" * 5000)
        self.assertLessEqual(report["prompt_bytes"], 4096 - 512 - 1024)
        self.assertNotIn("界", generate.call_args.args[0][1]["content"])
        (self.source / "small.md").unlink()
        build_semantic_index(self.source, self.directory)
        with patch.object(OllamaClient, "generate") as generate:
            result = self.ask(context_tokens=4096, limit=1)
        generate.assert_not_called()
        self.assertEqual(result.status, "insufficient_evidence")

    def test_generation_failure_preserves_evidence_and_retrieval_failure_propagates(self):
        with patch.object(OllamaClient, "generate", side_effect=ValueError("model unavailable")):
            report = answer_report(self.ask())
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["error"], "model unavailable")
        self.assertTrue(report["evidence"][0]["supplied"])
        with (
            patch("passageweave.answers.search_hybrid", side_effect=ValueError("retrieval failed")),
            self.assertRaisesRegex(ValueError, "retrieval failed"),
        ):
            self.ask()

    def test_answer_stays_on_retrieved_generation_during_another_build(self):
        def generate(messages):
            self.backup.write_text("A completely changed backup procedure.\n", encoding="utf-8")
            build_semantic_index(self.source, self.directory)
            return {
                "status": "answered",
                "claims": [{"text": "Restore the database backup.", "citations": [1]}],
            }

        with patch.object(OllamaClient, "generate", side_effect=generate):
            result = self.ask()
        self.assertEqual(result.generation_id, self.generation.generation_id)
        self.assertEqual(result.evidence[0].chunk.content, "Restore the database backup.\n")

    def test_invalid_limits_and_model_fail_before_loading_index(self):
        for arguments in (
            {"limit": 0}, {"limit": True}, {"context_tokens": 0},
            {"context_tokens": 8192, "max_output_tokens": 8192},
            {"max_output_tokens": -1}, {"timeout": 0},
            {"verify_answer": 1}, {"verify_answer": True, "context_tokens": 4096},
        ):
            with self.subTest(arguments=arguments), patch(
                "passageweave.answers.open_semantic_index"
            ) as open_index, self.assertRaises(ValueError):
                self.ask(**arguments)
            open_index.assert_not_called()
        with self.assertRaisesRegex(ValueError, "model"):
            ask("backup", self.directory, model_name="")

    def test_cli_readable_and_json_and_failed_exit_preserve_evidence(self):
        args = ("ask", "backup", "--model", "local-test", "--index-dir", str(self.directory))
        with patch.object(OllamaClient, "generate", return_value={
            "status": "answered", "claims": [{"text": "Restore backup.", "citations": [1]}]
        }):
            output = self.cli(*args)
            report = json.loads(self.cli(*args, "--json"))
        self.assertIn("Restore backup. [1]", output)
        self.assertIn("backup.md:1-1", output)
        self.assertEqual(report["status"], "answered")
        with (
            patch.object(OllamaClient, "generate", side_effect=ValueError("unavailable")),
            patch("sys.argv", ["passageweave", *args, "--json"]),
            redirect_stdout(StringIO()) as output,
            redirect_stderr(StringIO()),
            self.assertRaises(SystemExit) as failure,
        ):
            main()
        self.assertEqual(failure.exception.code, 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["evidence"][0]["content"], "Restore the database backup.\n")

    def test_cli_runs_transport_context_and_citation_validation_together(self):
        metadata = {
            "details": {"format": "gguf"}, "capabilities": ["completion"],
            "model_info": {"general.architecture": "llama", "llama.context_length": 8192},
        }
        response = {
            "done": True, "done_reason": "stop", "prompt_eval_count": 500,
            "message": {"content": json.dumps({
                "status": "answered",
                "claims": [{"text": "Restore the database backup.", "citations": [1]}],
            })},
        }
        with patch("passageweave.answers.build_opener") as build:
            http_response = build.return_value.open.return_value.__enter__.return_value
            http_response.read.side_effect = [json.dumps(metadata).encode(), json.dumps(response).encode()]
            report = json.loads(self.cli(
                "ask", "backup", "--model", "local-test", "--index-dir", str(self.directory), "--json"
            ))
        self.assertEqual(report["answer"], "Restore the database backup. [1]")
        self.assertEqual(report["generation_id"], self.generation.generation_id)
        self.assertEqual(report["context_tokens"], 8192)
        self.assertEqual(build.return_value.open.call_count, 2)

    def test_review_adds_claim_evidence_from_original_snapshot_and_keeps_draft(self):
        (self.source / "details.md").write_text(
            "Validate configuration before restoring.\n", encoding="utf-8"
        )
        generation = build_semantic_index(self.source, self.directory)
        calls = 0
        def generate(messages):
            nonlocal calls
            calls += 1
            payload = json.loads(messages[1]["content"])
            if calls == 1:
                self.assertEqual([e["source"] for e in payload["evidence"]], ["backup.md"])
                self.backup.write_text("Changed procedure.\n", encoding="utf-8")
                (self.source / "details.md").write_text("Changed details.\n", encoding="utf-8")
                build_semantic_index(self.source, self.directory)
                return {"status": "answered", "claims": [
                    {"text": "Validate configuration before restoring.", "citations": [1]},
                ]}
            self.assertEqual(payload["draft"][0]["citations"], [1])
            details = next(e for e in payload["evidence"] if e["source"] == "details.md")
            self.assertEqual(details["content"], "Validate configuration before restoring.\n")
            return {"status": "answered", "claims": [
                {"text": details["content"].strip(), "citations": [details["id"]]},
            ]}
        with patch.object(OllamaClient, "generate", side_effect=generate) as model:
            result = self.ask(verify_answer=True, context_tokens=16384, limit=1)
        report = answer_report(result)
        self.assertEqual(result.status, "answered")
        self.assertEqual(result.generation_id, generation.generation_id)
        self.assertEqual(model.call_count, 2)
        self.assertEqual(report["answer_review"]["status"], "completed")
        self.assertEqual(report["answer_review"]["draft_evidence_ids"], [1])
        self.assertEqual(result.draft_claims[0].citations, (1,))
        self.assertNotEqual(result.claims[0].citations, (1,))
        self.assertLessEqual(result.prompt_bytes, 16384 - 512 - 1024 - 4096)
        self.assertLessEqual(result.review_prompt_bytes, 16384 - 512 - 1024)

    def test_review_failures_do_not_fall_back_to_the_draft(self):
        draft = {"status": "answered", "claims": [{"text": "Restore backup.", "citations": [1]}]}
        for review in (
            ValueError("review unavailable"),
            {"status": "answered", "claims": [{"text": "Unvalidated.", "citations": [99]}]},
        ):
            with self.subTest(review=review), patch.object(
                OllamaClient, "generate", side_effect=[draft, review]
            ):
                report = answer_report(self.ask(verify_answer=True, context_tokens=16384))
            self.assertEqual(report["status"], "failed")
            self.assertIsNone(report["answer"])
            self.assertEqual(report["claims"], [])
            self.assertEqual(report["answer_review"]["status"], "failed")
            self.assertEqual(report["answer_review"]["draft_claims"], draft["claims"])
            self.assertTrue(report["evidence"][0]["supplied"])
            self.assertIn("Answer review failed", report["error"])
        oversized = {"status": "answered", "claims": [
            {"text": "x" * 2000, "citations": [1]} for _ in range(12)
        ]}
        with patch.object(OllamaClient, "generate", return_value=oversized) as generate:
            result = self.ask(verify_answer=True, context_tokens=16384)
        self.assertEqual(generate.call_count, 1)
        self.assertEqual(result.status, "failed")
        self.assertIn("review budget", result.error)
        self.assertFalse(result.claims)
        large = "Validate configuration. " * 2000
        (self.source / "large.md").write_text(large, encoding="utf-8")
        build_semantic_index(self.source, self.directory)
        draft = {"status": "answered", "claims": [
            {"text": "Validate configuration.", "citations": [1]}
        ]}
        with patch.object(OllamaClient, "generate", side_effect=[
            draft, {"status": "answered", "claims": [
                {"text": "Validate configuration.", "citations": [2]}
            ]},
        ]):
            result = self.ask(verify_answer=True, context_tokens=16384, limit=1)
        omitted = next(item for item in result.evidence if item.chunk.path.name == "large.md")
        self.assertEqual(omitted.id, 2)
        self.assertEqual(omitted.chunk.content, large)
        self.assertFalse(omitted.supplied)
        self.assertEqual(result.status, "failed")
        self.assertIn("supplied evidence IDs", result.error)

    def test_review_can_abstain_and_initial_abstention_skips_review(self):
        abstention = {"status": "insufficient_evidence", "claims": []}
        draft = {"status": "answered", "claims": [{"text": "Restore.", "citations": [1]}]}
        with patch.object(OllamaClient, "generate", side_effect=[draft, abstention]):
            result = self.ask(verify_answer=True, context_tokens=16384)
        self.assertEqual(result.status, "insufficient_evidence")
        self.assertEqual(result.review_status, "completed")
        self.assertTrue(result.draft_claims)
        self.select.reset_mock()
        with patch.object(OllamaClient, "generate", return_value=abstention) as generate:
            result = self.ask(verify_answer=True, context_tokens=16384)
        self.assertEqual(generate.call_count, 1)
        self.assertEqual(result.review_status, "not_run")
        self.select.assert_not_called()
        self.assertEqual(result.selection_status, "not_run")

    def test_cli_wires_opt_in_review(self):
        answer = {"status": "answered", "claims": [{"text": "Restore.", "citations": [1]}]}
        with patch.object(OllamaClient, "generate", return_value=answer) as generate:
            report = json.loads(self.cli(
                "ask", "backup", "--model", "local-test", "--index-dir", str(self.directory),
                "--context-tokens", "16384", "--verify-answer", "--json",
            ))
        self.assertEqual(generate.call_count, 2)
        self.assertTrue(report["answer_review"]["requested"])
        self.assertEqual(report["answer_review"]["status"], "completed")
        self.assertEqual(report["answer_review"]["draft_selection"]["selected_claim_ids"], [1])
        self.assertEqual(self.select.call_count, 1)

    def test_selection_preserves_multiple_requested_claims_and_all_original_evidence(self):
        (self.source / "details.md").write_text("Validate configuration before restoring.\n")
        (self.source / "billing.md").write_text("Diagnostic logs are retained for 30 days.\n")
        build_semantic_index(self.source, self.directory)
        original_payload = None
        original_draft = None

        def generate(messages):
            nonlocal original_payload, original_draft
            payload = json.loads(messages[1]["content"])
            if "draft" not in payload:
                by_source = {e["source"]: e["id"] for e in payload["evidence"]}
                original_payload = payload
                original_draft = [
                    {"text": "Restore the database backup.", "citations": [by_source["backup.md"]]},
                    {"text": "Diagnostic logs are retained for 30 days.", "citations": [by_source["billing.md"]]},
                    {"text": "Validate configuration before restoring.", "citations": [by_source["details.md"]]},
                ]
                return {"status": "answered", "claims": original_draft}
            self.assertEqual(payload["draft"], [original_draft[0], original_draft[2]])
            self.assertEqual(payload["evidence"], original_payload["evidence"])
            return {"status": "answered", "claims": payload["draft"]}

        self.select.side_effect = None
        self.select.return_value = {"claim_ids": [3, 1]}
        with (
            patch.object(OllamaClient, "generate", side_effect=generate) as model,
            patch("passageweave.answers.search_hybrid", wraps=search_hybrid) as retrieve,
        ):
            result = ask(
                "How do I restore the database and validate its configuration?", self.directory,
                model_name="local-test", context_tokens=16384, verify_answer=True,
            )
        report = answer_report(result)
        self.assertEqual(result.status, "answered")
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.selected_draft_claim_ids, (1, 3))
        self.assertEqual(report["answer_review"]["draft_claims"], original_draft)
        self.assertEqual(report["claims"], [original_draft[0], original_draft[2]])
        self.assertEqual(report["answer_review"]["draft_selection"]["status"], "completed")
        selection = json.loads(self.select.call_args.args[0][1]["content"])
        self.assertEqual(selection["draft"], [
            {"id": number, "text": claim["text"]} for number, claim in enumerate(original_draft, 1)
        ])
        self.assertNotIn("evidence", selection)
        self.assertEqual([call.args[1] for call in retrieve.call_args_list[1:]], [
            original_draft[0]["text"], original_draft[2]["text"],
        ])

    def test_empty_selection_still_corrects_from_all_original_evidence(self):
        draft = {"text": "An unrelated team has a different schedule.", "citations": [1]}
        corrected = {"text": "Restore the database backup.", "citations": [1]}
        self.select.side_effect = None
        self.select.return_value = {"claim_ids": []}

        def generate(messages):
            payload = json.loads(messages[1]["content"])
            if "draft" not in payload:
                return {"status": "answered", "claims": [draft]}
            self.assertEqual(payload["draft"], [])
            self.assertEqual(payload["evidence"][0]["content"], "Restore the database backup.\n")
            return {"status": "answered", "claims": [corrected]}

        with patch.object(OllamaClient, "generate", side_effect=generate) as model:
            report = answer_report(self.ask(verify_answer=True, context_tokens=16384))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(report["status"], "answered")
        self.assertEqual(report["claims"], [corrected])
        self.assertEqual(report["answer_review"]["draft_claims"], [draft])
        self.assertEqual(report["answer_review"]["draft_selection"]["selected_claim_ids"], [])
        self.assertEqual(report["answer_review"]["draft_selection"]["status"], "completed")

    def test_invalid_selection_or_selection_failure_preserves_draft_and_stops_correction(self):
        draft = {"status": "answered", "claims": [{"text": "Restore backup.", "citations": [1]}]}
        for selection in (
            {}, {"claim_ids": [0]}, {"claim_ids": [2]}, {"claim_ids": [True]},
            {"claim_ids": [1, 1]}, {"claim_ids": [1.0]}, {"claim_ids": ["1"]},
            {"claim_ids": "1"}, {"claim_ids": [], "extra": "unvalidated"},
            ValueError("selection unavailable"),
        ):
            self.select.side_effect = [selection]
            with self.subTest(selection=selection), patch.object(
                OllamaClient, "generate", return_value=draft
            ) as model:
                report = answer_report(self.ask(verify_answer=True, context_tokens=16384))
            self.assertEqual(model.call_count, 1)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["claims"], [])
            self.assertIsNone(report["answer"])
            self.assertEqual(report["answer_review"]["draft_claims"], draft["claims"])
            self.assertEqual(report["answer_review"]["draft_selection"]["status"], "failed")
            self.assertGreater(report["answer_review"]["draft_selection"]["prompt_bytes"], 0)
            self.assertTrue(report["evidence"][0]["supplied"])
            self.assertIn("Answer review failed", report["error"])


class TestOllamaClient(unittest.TestCase):
    def setUp(self):
        self.messages = [
            {"role": "system", "content": "Use evidence only."},
            {"role": "user", "content": "backup"},
        ]
        self.metadata = {
            "details": {"format": "gguf"},
            "capabilities": ["completion"],
            "model_info": {"general.architecture": "llama", "llama.context_length": 8192},
            "template": "{{ .System }} {{ .Prompt }}",
        }
        self.response = {
            "done": True, "done_reason": "stop", "prompt_eval_count": 100,
            "message": {"role": "assistant", "content": json.dumps({
                "status": "answered", "claims": [{"text": "Restore.", "citations": [1]}]
            })},
        }

    def client(self):
        return OllamaClient("local-test", context_tokens=8192, max_output_tokens=512, timeout=120)

    def test_checks_local_model_before_sending_evidence_and_bounds_request(self):
        with patch.object(OllamaClient, "_post", side_effect=[
            self.metadata, self.response
        ]) as post:
            result = self.client().generate(self.messages)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(post.call_args_list[0].args, ("/api/show", {"model": "local-test"}))
        endpoint, payload = post.call_args_list[1].args
        self.assertEqual(endpoint, "/api/chat")
        self.assertFalse(payload["stream"])
        self.assertFalse(payload["think"])
        self.assertEqual(payload["options"]["num_predict"], 512)
        self.assertEqual(payload["options"]["num_ctx"], 8192)
        self.assertEqual(payload["format"]["required"], ["status", "claims"])

    def test_selection_uses_its_schema_and_the_same_local_transport_guards(self):
        response = {**self.response, "message": {"content": '{"claim_ids": [1, 3]}'}}
        with patch.object(OllamaClient, "_post", side_effect=[self.metadata, response]) as post:
            result = self.client().select(self.messages)
        self.assertEqual(result, {"claim_ids": [1, 3]})
        endpoint, payload = post.call_args_list[1].args
        self.assertEqual(endpoint, "/api/chat")
        self.assertEqual(payload["format"]["required"], ["claim_ids"])
        self.assertTrue(payload["format"]["properties"]["claim_ids"]["uniqueItems"])
        self.assertEqual(payload["options"], {"temperature": 0, "num_ctx": 8192, "num_predict": 512})
        self.assertFalse(payload["think"])
        self.assertFalse(payload["stream"])
        with (
            patch.object(OllamaClient, "_post", return_value={
                **self.metadata, "remote_host": "https://remote.example",
            }) as post,
            self.assertRaisesRegex(ValueError, "locally installed"),
        ):
            self.client().select(self.messages)
        self.assertEqual(post.call_count, 1)

    def test_remote_missing_capability_context_and_template_are_rejected_before_chat(self):
        variants = [
            {**self.metadata, "remote_host": "https://remote.example"},
            {**self.metadata, "remote_model": "cloud"},
            {**self.metadata, "details": {"format": "cloud"}},
            {**self.metadata, "capabilities": ["embedding"]},
            {**self.metadata, "model_info": {"general.architecture": "llama",
                                           "llama.context_length": 2048}},
            {**self.metadata, "model_info": {}},
            {**self.metadata, "template": "x" * 9000},
        ]
        for metadata in variants:
            with self.subTest(metadata=metadata), patch.object(
                OllamaClient, "_post", return_value=metadata
            ) as post, self.assertRaises(ValueError):
                self.client().generate(self.messages)
            self.assertEqual(post.call_count, 1)

    def test_incomplete_overbudget_and_malformed_responses_fail(self):
        variants = [
            {**self.response, "done": False},
            {**self.response, "done_reason": "length"},
            {**self.response, "prompt_eval_count": 8192},
            {**self.response, "prompt_eval_count": True},
            {**self.response, "message": {"content": "not json"}},
            {**self.response, "message": {"content": "[]"}},
            {**self.response, "message": {}},
            {**self.response, "error": "generation failed"},
        ]
        for response in variants:
            with self.subTest(response=response), patch.object(
                OllamaClient, "_post", side_effect=[self.metadata, response]
            ), self.assertRaises(ValueError):
                self.client().generate(self.messages)

    def test_transport_is_loopback_no_proxy_and_no_redirect_and_has_timeout(self):
        with patch("passageweave.answers.build_opener") as build:
            response = build.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"ok": true}'
            self.assertEqual(self.client()._post("/api/show", {"model": "local-test"}), {"ok": True})
        handlers = build.call_args.args
        self.assertEqual(handlers[0].proxies, {})
        self.assertIsNone(handlers[1].redirect_request(None, None, 302, "", {}, "https://remote"))
        request = build.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/show")
        self.assertEqual(build.return_value.open.call_args.kwargs["timeout"], 120)

    def test_http_timeout_bad_json_and_large_response_are_actionable(self):
        failures = [
            URLError("connection refused"), TimeoutError(),
            HTTPError("http://127.0.0.1:11434/api/show", 404, "missing", {}, BytesIO()),
        ]
        for error in failures:
            with self.subTest(error=error), patch("passageweave.answers.build_opener") as build:
                build.return_value.open.side_effect = error
                with self.assertRaisesRegex(ValueError, "Ollama"):
                    self.client()._post("/api/show", {"model": "local-test"})
        for content in (b"not json", b"[]", b"x" * (1024 * 1024 + 1)):
            with self.subTest(size=len(content)), patch("passageweave.answers.build_opener") as build:
                response = build.return_value.open.return_value.__enter__.return_value
                response.read.return_value = content
                with self.assertRaisesRegex(ValueError, "Ollama"):
                    self.client()._post("/api/show", {"model": "local-test"})


if __name__ == "__main__":
    unittest.main()

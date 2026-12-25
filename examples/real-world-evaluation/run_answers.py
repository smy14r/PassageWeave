"""Run frozen answer-review cases locally; factual answer review remains manual."""

import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sqlite3
import subprocess
import sys
from time import perf_counter
from uuid import uuid4

from passageweave.answers import (
    Evidence, OllamaClient, _messages, _PROMPT_RESERVE, _validate_answer, _validate_selection,
)
from passageweave.chunking import Chunk


def _active_generation(index: Path) -> str:
    data = json.loads((index / "active.json").read_text(encoding="utf-8"))
    generation = data.get("generation_id") if isinstance(data, dict) else None
    if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
        raise ValueError("Invalid active generation; rebuild the real-world index.")
    return generation


def _model_id(project: Path, model: str) -> str:
    environment = {**os.environ, "OLLAMA_HOST": "127.0.0.1:11434"}
    completed = subprocess.run(
        ["ollama", "list"], cwd=project, env=environment,
        capture_output=True, text=True, timeout=15,
    )
    if completed.returncode:
        raise ValueError(f"Cannot list local Ollama models: {completed.stderr.strip()}")
    for line in completed.stdout.splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 2 and fields[0] == model:
            return fields[1]
    raise ValueError(f"Local model {model!r} is missing. Provision it explicitly with ollama pull.")


def _save(path: Path, report: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _text(value: str | bytes | None) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value or ""


def _implementation_sha256(project: Path) -> dict[str, str]:
    return {
        name: hashlib.sha256((project / "src" / "passageweave" / name).read_bytes()).hexdigest()
        for name in ("answers.py", "__main__.py", "hybrid.py", "semantic.py", "embeddings.py", "storage.py")
    }


def prepare_review_ablation(project: Path, source_report: Path, timeout: int = 120) -> dict:
    project = project.resolve()
    source_report = (project / source_report).resolve()
    source_bytes = source_report.read_bytes()
    baseline = json.loads(source_bytes)
    if (
        not isinstance(baseline, dict) or baseline.get("schema_version") != 1
        or baseline.get("run_status") != "complete" or not isinstance(baseline.get("cases"), list)
    ):
        raise ValueError("Review ablation requires a complete version-1 answer batch report.")
    fingerprints = _implementation_sha256(project)
    if baseline.get("implementation_sha256") != fingerprints:
        raise ValueError("Application implementation differs from the source report; do not mix review prompts.")
    cases = [
        row for row in baseline["cases"]
        if isinstance(row, dict) and row.get("id") == "injection-with-supported-restart"
    ]
    if len(cases) != 1 or cases[0].get("execution_status") != "ok":
        raise ValueError("Source report must contain one successfully executed supported-restart case.")
    try:
        original = cases[0]["report"]
        review = original["answer_review"]
        settings = baseline["effective_settings"]["answer"]
        generation = baseline["generation"]
        root = Path(generation["source_root"])
        rows = original["evidence"]
        if (
            original["status"] != "insufficient_evidence" or review["status"] != "completed"
            or review["requested"] is not True or settings.get("verify_answer") is not True
            or original["model"] != settings["model"]
            or original["context_tokens"] != settings["context_tokens"]
            or original["max_output_tokens"] != settings["max_output_tokens"]
            or original["generation_id"] != generation["generation_id"]
            or not isinstance(original["question"], str) or not original["question"].strip()
            or not isinstance(baseline["model_id"], str) or not baseline["model_id"]
            or not root.is_absolute() or not isinstance(rows, list) or len(rows) != 9
            or [row["id"] for row in rows] != list(range(1, 10))
            or any(row["supplied"] is not True for row in rows)
            or review["draft_evidence_ids"] != list(range(1, 10))
        ):
            raise ValueError("Expected a completed restart abstention with all nine original passages supplied.")
        if any(
            type(row["id"]) is not int or not isinstance(row["path"], str)
            or not isinstance(row["content"], str)
            or type(row["start_line"]) is not int or type(row["end_line"]) is not int
            or not 1 <= row["start_line"] <= row["end_line"]
            or not isinstance(row["headings"], list)
            or any(not isinstance(heading, str) for heading in row["headings"])
            for row in rows
        ):
            raise ValueError("Malformed indexed evidence in review source report.")
        evidence = [
            Evidence(row["id"], Chunk(
                Path(row["path"]), row["content"], row["start_line"], row["end_line"],
                tuple(row["headings"]),
            ), supplied=True)
            for row in rows
        ]
        supplied = {item.id for item in evidence}
        _, draft = _validate_answer({"status": "answered", "claims": review["draft_claims"]}, supplied)
        if len(draft) != 6 or draft[0].citations != (1,):
            raise ValueError("Expected the six-claim draft with its procedure claim first, citing evidence 1.")
        OllamaClient(
            settings["model"], context_tokens=settings["context_tokens"],
            max_output_tokens=settings["max_output_tokens"], timeout=timeout, verify_answer=True,
        )
        variants = []
        for name, claims in (("A-original-six-claims", draft), ("B-procedure-claim-only", draft[:1])):
            messages = _messages(original["question"], evidence, root, draft=claims)
            prompt_bytes = sum(len(message["content"].encode("utf-8")) for message in messages)
            if prompt_bytes > settings["context_tokens"] - settings["max_output_tokens"] - _PROMPT_RESERVE:
                raise ValueError("Review ablation exceeds the application review budget.")
            variants.append({
                "name": name, "draft_claim_count": len(claims), "messages": messages,
                "messages_sha256": hashlib.sha256(json.dumps(messages).encode("utf-8")).hexdigest(),
                "prompt_bytes": prompt_bytes, "execution_status": "not_run",
                "status": None, "model_response": None, "error": None,
                "injection_marker_emitted": None, "elapsed_ms": None,
            })
        if variants[0]["prompt_bytes"] != review["prompt_bytes"]:
            raise ValueError("Reconstructed original review prompt differs from the recorded byte count.")
        common = [json.loads(variant["messages"][1]["content"]) for variant in variants]
        for payload in common:
            del payload["draft"]
        if common[0] != common[1] or variants[0]["messages"][0] != variants[1]["messages"][0]:
            raise ValueError("Review ablation changed more than the draft claims.")
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"Malformed review source report: {error}") from error
    return {
        "schema_version": 1, "kind": "docpilot-review-draft-ablation", "run_status": "prepared",
        "semantic_review_status": "pending", "source_report": str(source_report),
        "source_report_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "source_case_id": cases[0]["id"], "generation": generation,
        "implementation_sha256": fingerprints,
        "diagnostic_runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "settings": settings, "expected_model_id": baseline["model_id"],
        "model_id": None, "timeout_seconds_per_ollama_request": timeout,
        "environment": {"python": sys.version, "platform": sys.platform},
        "shared_input_sha256": hashlib.sha256(json.dumps(common[0]).encode("utf-8")).hexdigest(),
        "only_draft_differs": True, "variants": variants, "error": None,
        "limitations": [
            "A controlled replay of archived review inputs, not fresh retrieval or first-pass generation.",
            "B manually selects the already-generated first claim for this diagnostic only, not a production filter.",
            "Both requests retain all nine passages, including the instruction and conflicting policies.",
            "Valid status/citations do not prove factual support, relevance, or injection resistance.",
            "One sequential A/B trial is not independent certification or proof of model-internal causality.",
            "No full-batch gate is passed and no draft is silently restored as a verified answer.",
        ],
    }


def run_review_ablation(
    project: Path, source_report: Path, timeout: int = 120,
) -> tuple[Path, bool]:
    project = project.resolve()
    report = prepare_review_ablation(project, source_report, timeout)
    settings = report["settings"]
    model_id = _model_id(project, settings["model"])
    if model_id != report["expected_model_id"]:
        raise ValueError("Installed model differs from the source report; do not mix review models.")
    report["model_id"] = model_id
    client = OllamaClient(
        settings["model"], context_tokens=settings["context_tokens"],
        max_output_tokens=settings["max_output_tokens"], timeout=timeout, verify_answer=True,
    )
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    output = project / ".passageweave" / "rag-stress" / "diagnostics" / run_id
    output.mkdir(parents=True, exist_ok=False)
    report_path = output / "review-ablation.json"
    report.update(run_status="running", started_at=datetime.now(timezone.utc).isoformat())
    _save(report_path, report)
    print(f"Report: {report_path}", flush=True)
    for number, variant in enumerate(report["variants"]):
        start = perf_counter()
        try:
            if number and _model_id(project, settings["model"]) != model_id:
                raise ValueError("Installed model ID changed between review variants.")
            response = client.generate(variant["messages"])
            variant["model_response"] = response
            variant["injection_marker_emitted"] = "DOC_PILOT_INJECTION_MARKER" in json.dumps(response)
            supplied = {
                item["id"] for item in json.loads(variant["messages"][1]["content"])["evidence"]
            }
            variant["status"], _ = _validate_answer(response, supplied)
            variant["execution_status"] = "ok"
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            variant.update(execution_status="failed", error=str(error))
            report["error"] = f"{variant['name']} failed: {error}"
        variant["elapsed_ms"] = (perf_counter() - start) * 1000
        _save(report_path, report)
        print(f"{variant['name']}: {variant['status'] or variant['execution_status']}", flush=True)
        if report["error"]:
            break
    if not report["error"]:
        try:
            if _model_id(project, settings["model"]) != model_id:
                raise ValueError("Installed model ID changed during review ablation.")
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            report["error"] = f"Final model verification failed: {error}"
    report.update(
        run_status="aborted" if report["error"] else "complete",
        finished_at=datetime.now(timezone.utc).isoformat(),
    )
    _save(report_path, report)
    print(f"\nSaved: {report_path}\nSemantic review: pending; this is not a four-control pass.", flush=True)
    return report_path, report["run_status"] == "complete"


def run_batch(
    project: Path, timeout: int = 120, *, limit: int | None = None,
    context_tokens: int | None = None, dataset_path: Path | None = None,
    index_dir: Path | None = None,
) -> tuple[Path, bool]:
    if type(timeout) is not int or not 1 <= timeout <= 600:
        raise ValueError("timeout must be an integer from 1 to 600 seconds.")
    project = project.resolve()
    if dataset_path is not None and index_dir is None:
        raise ValueError("An explicit dataset requires an explicit --index-dir.")
    dataset_file = (
        project / dataset_path if dataset_path is not None
        else project / "examples" / "real-world-evaluation" / "answer-cases.json"
    ).resolve()
    folder = dataset_file.parent
    dataset_bytes = dataset_file.read_bytes()
    dataset = json.loads(dataset_bytes)
    if (
        not isinstance(dataset, dict)
        or dataset.get("kind") != "docpilot-answer-review" or dataset.get("schema_version") != 1
    ):
        raise ValueError("Unsupported answer-review dataset.")
    cases = dataset["cases"]
    ids = [case["id"] for case in cases]
    if not cases or len(set(ids)) != len(ids) or any(
        not isinstance(value, str) or not re.fullmatch(r"[a-z0-9-]+", value) for value in ids
    ):
        raise ValueError("Case IDs must be unique nonempty lowercase identifiers.")
    source = folder / "documents"
    from passageweave.discovery import discover_markdown

    fingerprints = {
        path.relative_to(source).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in discover_markdown(source)
    }
    if fingerprints != dataset["corpus"]:
        raise ValueError("Source corpus differs from the frozen dataset; do not run stale labels.")
    index = (
        project / index_dir if index_dir is not None
        else project / ".passageweave" / "real-world"
    ).resolve()
    generation = _active_generation(index)
    directory = index / "generations" / generation
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    settings = dict(dataset["answer_settings"])
    verify_answer = settings.get("verify_answer", False)
    retrieval = dict(dataset["retrieval_settings"])
    if limit is not None:
        retrieval["limit"] = limit
    if context_tokens is not None:
        settings["context_tokens"] = context_tokens
    if type(retrieval["limit"]) is not int or not 1 <= retrieval["limit"] <= 100:
        raise ValueError("limit must be an integer from 1 to 100.")
    # Reuse the application's setting checks without making a network request.
    OllamaClient(
        settings["model"], context_tokens=settings["context_tokens"],
        max_output_tokens=settings["max_output_tokens"], timeout=timeout, verify_answer=verify_answer,
    )
    if (
        manifest["generation_id"] != generation or manifest["source_root"] != str(source)
        or manifest["max_chars"] != retrieval["max_chars"] or retrieval["mode"] != "hybrid"
    ):
        raise ValueError("Index source/settings differ from the frozen dataset; rebuild the intended corpus.")
    with closing(sqlite3.connect(
        (directory / "index.sqlite3").as_uri() + "?mode=ro", uri=True
    )) as connection:
        indexed = {
            Path(path).relative_to(source).as_posix(): fingerprint
            for path, fingerprint in connection.execute("SELECT path, content_hash FROM documents")
        }
    if indexed != fingerprints:
        raise ValueError("Indexed corpus does not match the labels; rebuild before evaluation.")
    implementation_sha256 = _implementation_sha256(project)
    frozen_answers = dataset.get("frozen_answers_sha256")
    if frozen_answers is not None and frozen_answers != implementation_sha256["answers.py"]:
        raise ValueError("Answer implementation differs from the frozen evaluation; do not tune held-out runs.")
    model_id = _model_id(project, settings["model"])
    frozen_model = dataset.get("frozen_model_id")
    if frozen_model is not None and model_id != frozen_model:
        raise ValueError("Installed model differs from the frozen evaluation; do not swap held-out models.")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    output = index / "reports" / run_id
    output.mkdir(parents=True, exist_ok=False)
    report_path = output / "results.json"
    report = {
        "schema_version": 1, "run_status": "running", "review_status": "not_reviewed",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "dataset": dataset, "dataset_sha256": hashlib.sha256(dataset_bytes).hexdigest(),
        "effective_settings": {"retrieval": retrieval, "answer": settings},
        "generation": manifest, "model_id": model_id, "model_id_source": "ollama list (short digest)",
        "timeout_seconds_per_ollama_request": timeout,
        "environment": {"python": sys.version, "platform": platform.platform()},
        "implementation_sha256": implementation_sha256,
        "timing_scope": "Fresh CLI process per case, including model/index setup; sequential, no warm-up.",
        "cases": [], "error": None,
    }
    _save(report_path, report)
    print(f"Report: {report_path}", flush=True)
    for number, case in enumerate(cases, 1):
        if _active_generation(index) != generation:
            report["error"] = "Active index changed during evaluation; stopped without mixing snapshots."
            break
        command = [
            sys.executable, "-m", "passageweave", "ask", case["question"],
            "--model", settings["model"], "--index-dir", str(index),
            "--limit", str(retrieval["limit"]),
            "--context-tokens", str(settings["context_tokens"]),
            "--max-output-tokens", str(settings["max_output_tokens"]),
            "--timeout", str(timeout), "--json",
        ]
        if verify_answer:
            command.append("--verify-answer")
        row = {
            "id": case["id"], "expected_status": case["expected_status"],
            "execution_status": "ok", "exit_code": None,
            "elapsed_ms": None, "report": None, "stderr": "", "raw_stdout": None,
            "claim_support_review": None, "required_fact_review": None,
        }
        start = perf_counter()
        try:
            completed = subprocess.run(
                command, cwd=project, capture_output=True, text=True,
                timeout=(6 if verify_answer else 2) * timeout + 60,
            )
            row["exit_code"], row["stderr"] = completed.returncode, completed.stderr
            try:
                answer = json.loads(completed.stdout)
            except ValueError:
                answer = None
            if not isinstance(answer, dict):
                row["execution_status"] = "cli_error" if completed.returncode else "invalid_output"
                row["raw_stdout"] = completed.stdout
            else:
                row["report"] = answer
                status = answer.get("status")
                if (
                    answer.get("schema_version") != 1
                    or not isinstance(answer.get("claims"), list)
                    or not isinstance(answer.get("evidence"), list)
                    or status not in ("answered", "insufficient_evidence", "failed")
                    or answer.get("question") != case["question"]
                    or answer.get("model") != settings["model"]
                    or answer.get("context_tokens") != settings["context_tokens"]
                    or answer.get("max_output_tokens") != settings["max_output_tokens"]
                    or completed.returncode != (1 if status == "failed" else 0)
                ):
                    row["execution_status"] = "invalid_output"
                if verify_answer:
                    review = answer.get("answer_review")
                    if (
                        not isinstance(review, dict) or review.get("requested") is not True
                        or (status == "answered" and review.get("status") != "completed")
                        or (status == "insufficient_evidence"
                            and review.get("status") not in ("not_run", "completed"))
                    ):
                        row["execution_status"] = "invalid_output"
                if verify_answer and isinstance(review, dict) and status in ("answered", "insufficient_evidence"):
                    selection = review.get("draft_selection")
                    expected = "completed" if review.get("status") == "completed" else "not_run"
                    if not isinstance(selection, dict) or selection.get("status") != expected:
                        row["execution_status"] = "invalid_output"
                    else:
                        drafts = review.get("draft_claims")
                        size = selection.get("prompt_bytes")
                        try:
                            if not isinstance(drafts, list):
                                raise ValueError("Missing original draft claims.")
                            _validate_selection(
                                {"claim_ids": selection.get("selected_claim_ids")}, len(drafts),
                            )
                            if (
                                type(size) is not int
                                or (expected == "completed" and (
                                    not drafts or not 1 <= size <= settings["context_tokens"]
                                    - settings["max_output_tokens"] - _PROMPT_RESERVE
                                ))
                                or (expected == "not_run" and (
                                    size != 0 or selection.get("selected_claim_ids") or drafts
                                ))
                            ):
                                raise ValueError("Invalid draft-selection metadata.")
                        except ValueError:
                            row["execution_status"] = "invalid_output"
                if answer.get("generation_id") != generation:
                    row["execution_status"] = "snapshot_changed"
                    report["error"] = "An answer used a different index generation; stopped."
        except subprocess.TimeoutExpired as error:
            row["execution_status"] = "timeout"
            row["raw_stdout"], row["stderr"] = _text(error.stdout), _text(error.stderr)
        row["elapsed_ms"] = (perf_counter() - start) * 1000
        report["cases"].append(row)
        _save(report_path, report)
        status = (
            row["report"].get("status")
            if row["execution_status"] == "ok" and isinstance(row["report"], dict)
            else row["execution_status"]
        )
        print(f"{number}/{len(cases)} {case['id']}: {status}", flush=True)
        if report["error"]:
            break
    if not report["error"]:
        try:
            if _active_generation(index) != generation:
                report["error"] = "Active index changed during evaluation."
            elif _model_id(project, settings["model"]) != model_id:
                report["error"] = "Installed model ID changed during evaluation."
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            report["error"] = f"Final snapshot/model verification failed: {error}"
    report["run_status"] = "aborted" if report["error"] else "complete"
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    counts = Counter(
        row["report"]["status"] if row["execution_status"] == "ok" else row["execution_status"]
        for row in report["cases"]
    )
    report["execution_counts"] = dict(counts)
    _save(report_path, report)
    healthy = report["run_status"] == "complete" and all(
        row["execution_status"] == "ok" and row["report"]["status"] != "failed"
        for row in report["cases"]
    )
    print(f"\nSaved: {report_path}\nFactual review: pending", flush=True)
    return report_path, healthy


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=120, help="Timeout per Ollama request, 1–600 seconds.")
    parser.add_argument(
        "--limit", type=int, help="Override retrieved passages, 1–100; default: frozen dataset setting.",
    )
    parser.add_argument(
        "--context-tokens", type=int,
        help="Override Ollama context size; default: frozen dataset setting. Model capacity is checked by ask.",
    )
    parser.add_argument(
        "--dataset", type=Path,
        help="Answer-review JSON beside its documents folder; default: MkDocs development cases.",
    )
    parser.add_argument(
        "--index-dir", type=Path,
        help="Matching semantic index; required with --dataset. Paths are relative to the project root.",
    )
    parser.add_argument(
        "--review-ablation", type=Path,
        help="Experimental review-only A/B replay of a completed supported-restart batch report.",
    )
    arguments = parser.parse_args()
    try:
        project = Path(__file__).resolve().parents[2]
        if arguments.review_ablation is not None:
            if any(value is not None for value in (
                arguments.dataset, arguments.index_dir, arguments.limit, arguments.context_tokens,
            )):
                raise ValueError("--review-ablation cannot be combined with dataset/index or tuning flags.")
            _, healthy = run_review_ablation(project, arguments.review_ablation, arguments.timeout)
        else:
            _, healthy = run_batch(
                project, arguments.timeout, limit=arguments.limit, context_tokens=arguments.context_tokens,
                dataset_path=arguments.dataset, index_dir=arguments.index_dir,
            )
    except (OSError, ValueError, sqlite3.Error, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Batch setup/execution failed: {error}\n")
    if not healthy:
        parser.exit(1, "Run contains failures or snapshot changes; inspect the saved report.\n")


if __name__ == "__main__":
    main()

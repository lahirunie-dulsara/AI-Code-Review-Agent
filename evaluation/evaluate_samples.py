"""Offline rule-level evaluation of static analyzers on labeled sample repositories."""
from __future__ import annotations
import json
import time
from pathlib import Path
from typing import Any
from services.report_generator import render_markdown_report
from tools.file_analyzer import run_selected_analyses
from tools.repository_loader import load_repository
from agents.verifier import verify_findings

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "evaluation" / "expectations.json"
REPORT_DIR = ROOT / "docs" / "example-reports"

def _key(tool: str, rule: str, path: str) -> tuple[str, str, str]:
    return tool, rule, path

def evaluate_samples(write_reports: bool = True) -> dict[str, Any]:
    """Run only static tools, compare their rule IDs to labels, and validate evidence."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sample_results: list[dict[str, Any]] = []
    all_expected: set[tuple[str, str, str]] = set()
    all_detected: set[tuple[str, str, str]] = set()
    total_seconds = 0.0
    total_findings = 0
    total_supported = 0
    total_rejected = 0
    for sample in manifest["samples"]:
        repository = load_repository(str(ROOT / sample["path"]))
        started = time.perf_counter()
        tool_results = run_selected_analyses(repository.source_files, ["ast", "ruff", "bandit"], timeout=30)
        elapsed = time.perf_counter() - started
        expected = {_key(item["tool"], item["rule_id"], item["file_path"]) for item in sample["expected_rules"]}
        detected = {_key(tool, finding.rule_id, finding.file_path) for tool, result in tool_results.items() for finding in result.findings}
        supported, rejected = verify_findings(repository, tool_results, [])
        all_expected.update(expected)
        all_detected.update(detected)
        total_seconds += elapsed
        total_findings += sum(len(result.findings) for result in tool_results.values())
        total_supported += len(supported)
        total_rejected += len(rejected)
        summary = f"Offline deterministic evaluation; LLM review was not invoked. Expected rules detected: {len(expected & detected)}/{len(expected)}. Evidence accepted: {len(supported)}/{sum(len(result.findings) for result in tool_results.values())}."
        state = {"repository": repository, "repository_overview": f"{repository.display_name}: {len(repository.files)} Python file(s), {repository.total_bytes} source bytes.", "review_summary": summary, "tool_results": tool_results, "verified_findings": supported, "errors": [error for result in tool_results.values() for error in result.errors] + [f"Rejected unsupported evidence: {item.finding_id}" for item in rejected]}
        if write_reports:
            REPORT_DIR.mkdir(parents=True, exist_ok=True)
            report_path = REPORT_DIR / f"{sample['name']}.md"
            report_path.write_text(render_markdown_report(state), encoding="utf-8", newline="")
        sample_results.append({"name": sample["name"], "elapsed_seconds": round(elapsed, 4), "expected": len(expected), "detected_expected": len(expected & detected), "false_positives": len(detected - expected), "false_negatives": len(expected - detected), "finding_count": sum(len(result.findings) for result in tool_results.values()), "evidence_supported": len(supported), "evidence_rejected": len(rejected), "tool_status": {name: result.status for name, result in tool_results.items()}, "unexpected_rules": [{"tool": tool, "rule_id": rule, "file_path": path} for tool, rule, path in sorted(detected - expected)]})
    true_positive = len(all_expected & all_detected)
    false_positive = len(all_detected - all_expected)
    false_negative = len(all_expected - all_detected)
    denominator = true_positive + false_positive
    metrics = {"true_positive": true_positive, "false_positive": false_positive, "false_negative": false_negative, "precision": round(true_positive / denominator, 4) if denominator else 1.0, "recall": round(true_positive / (true_positive + false_negative), 4) if true_positive + false_negative else 1.0, "evidence_supported": total_supported, "evidence_rejected": total_rejected, "finding_count": total_findings, "evidence_support_rate": round(total_supported / total_findings, 4) if total_findings else 1.0, "static_analysis_seconds": round(total_seconds, 4), "samples": sample_results}
    if write_reports:
        (ROOT / "reports").mkdir(parents=True, exist_ok=True)
        (ROOT / "reports" / "evaluation.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8", newline="")
    return metrics

if __name__ == "__main__":
    print(json.dumps(evaluate_samples(), indent=2))

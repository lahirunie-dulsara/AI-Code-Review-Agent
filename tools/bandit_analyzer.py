"""Bandit adapter using temporary source files and never executing project code."""
from __future__ import annotations
import json
import subprocess
import tempfile
from pathlib import Path
from collections.abc import Mapping
from models.findings import Severity
from tools.analysis_common import AnalysisResult, make_finding, tool_command_prefix

def _severity(value: str) -> Severity:
    return {"HIGH": Severity.HIGH, "MEDIUM": Severity.MEDIUM, "LOW": Severity.LOW}.get(value.upper(), Severity.INFORMATIONAL)

def _confidence(value: str) -> float:
    return {"HIGH": 0.9, "MEDIUM": 0.7, "LOW": 0.5}.get(value.upper(), 0.4)

def analyze_bandit(source_files: Mapping[str, str], timeout: int = 30) -> AnalysisResult:
    """Run Bandit on copied source text in a temporary directory and map paths back."""
    command_prefix = tool_command_prefix("bandit", "bandit")
    if command_prefix is None:
        return AnalysisResult(tool="bandit", status="unavailable", errors=["Bandit executable was not found on PATH."])
    if not source_files:
        return AnalysisResult(tool="bandit", status="completed")
    errors: list[str] = []
    findings = []
    with tempfile.TemporaryDirectory(prefix="code-review-bandit-") as temp_dir:
        root = Path(temp_dir)
        mapping: dict[str, tuple[str, str]] = {}
        paths: list[str] = []
        for index, (original_path, source) in enumerate(source_files.items()):
            staged = root / f"source_{index:05d}.py"
            staged.write_text(source, encoding="utf-8", errors="replace")
            mapping[str(staged)] = (original_path, source)
            paths.append(str(staged))
        try:
            result = subprocess.run([*command_prefix, "--format", "json", "--quiet", *paths], cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False, shell=False)
        except subprocess.TimeoutExpired:
            return AnalysisResult(tool="bandit", status="failed", errors=["Bandit analysis timed out."])
        except OSError:
            return AnalysisResult(tool="bandit", status="failed", errors=["Bandit could not be started."])
        try:
            payload = json.loads(result.stdout.decode("utf-8")) if result.stdout.strip() else {}
            if not isinstance(payload, dict):
                raise ValueError("expected JSON object")
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            return AnalysisResult(tool="bandit", status="failed", errors=[f"Bandit returned malformed output (exit code {result.returncode})."])
        if result.returncode not in (0, 1):
            return AnalysisResult(tool="bandit", status="failed", errors=[f"Bandit failed (exit code {result.returncode})."])
        for item in payload.get("results", []):
            staged_name = str(Path(str(item.get("filename", ""))).resolve())
            source_info = mapping.get(staged_name)
            if source_info is None:
                errors.append("Bandit returned a result for an unknown temporary file.")
                continue
            original_path, source = source_info
            line = int(item.get("line_number") or 1)
            line_range = item.get("line_range") or [line]
            rule = str(item.get("test_id") or "BANDIT")
            title = str(item.get("issue_text") or item.get("test_name") or rule)
            severity = _severity(str(item.get("issue_severity") or "LOW"))
            findings.append(make_finding(tool="bandit", rule=rule, title=f"{rule}: {title}", category="Security", severity=severity, path=original_path, start=line, end=int(line_range[-1]), source=source, description=title, why="Bandit identified a security-sensitive pattern that may be unsafe depending on its inputs and runtime context.", fix="Review the data flow and replace or constrain the flagged operation using the safest option for this use case.", confidence=_confidence(str(item.get("issue_confidence") or "LOW"))))
        if payload.get("errors"):
            errors.append(f"Bandit reported {len(payload['errors'])} file-level analysis error(s).")
    return AnalysisResult(tool="bandit", status="failed" if errors else "completed", findings=findings, errors=errors)

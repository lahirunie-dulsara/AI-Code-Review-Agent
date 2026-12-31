"""Ruff adapter that analyzes source text without executing repository code."""
from __future__ import annotations
import json
import subprocess
from collections.abc import Mapping
from models.findings import Severity
from tools.analysis_common import AnalysisResult, make_finding, tool_command_prefix

def analyze_ruff(source_files: Mapping[str, str], timeout: int = 30) -> AnalysisResult:
    """Run isolated Ruff checks over supplied source text and normalize diagnostics."""
    command_prefix = tool_command_prefix("ruff", "ruff")
    if command_prefix is None:
        return AnalysisResult(tool="ruff", status="unavailable", errors=["Ruff executable was not found on PATH."])
    findings = []
    errors: list[str] = []
    for path, source in source_files.items():
        command = [*command_prefix, "check", "--isolated", "--output-format=json", "--select", "E4,E7,E9,F", "--stdin-filename", path, "-"]
        try:
            result = subprocess.run(command, input=source.encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False, shell=False)
        except subprocess.TimeoutExpired:
            errors.append(f"Ruff timed out while analyzing {path}.")
            continue
        except OSError:
            errors.append("Ruff could not be started.")
            continue
        try:
            diagnostics = json.loads(result.stdout.decode("utf-8")) if result.stdout.strip() else []
            if not isinstance(diagnostics, list):
                raise ValueError("expected a JSON list")
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            errors.append(f"Ruff returned malformed output for {path} (exit code {result.returncode}).")
            continue
        if result.returncode not in (0, 1):
            errors.append(f"Ruff failed for {path} (exit code {result.returncode}).")
            continue
        for item in diagnostics:
            code = str(item.get("code") or "RUFF")
            location = item.get("location") or {}
            end_location = item.get("end_location") or location
            line = int(location.get("row") or 1)
            end_line = int(end_location.get("row") or line)
            message = str(item.get("message") or "Ruff reported a diagnostic.")
            severity = Severity.HIGH if code in {"F821", "F823", "E999"} else Severity.LOW
            category = "Bug" if code in {"F821", "F823", "E999"} else "Code quality"
            findings.append(make_finding(tool="ruff", rule=code, title=f"{code}: {message}", category=category, severity=severity, path=path, start=line, end=end_line, source=source, description=message, why="Static analysis detected a Python lint issue that may indicate a defect or reduce maintainability.", fix="Apply the Ruff diagnostic and review the surrounding code for unintended behavior.", confidence=0.88 if severity == Severity.HIGH else 0.78))
    return AnalysisResult(tool="ruff", status="failed" if errors else "completed", findings=findings, errors=errors)

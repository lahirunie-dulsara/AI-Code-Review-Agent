"""Shared finding construction and result models for static analyzers."""
from __future__ import annotations
import hashlib
import importlib.util
import shutil
import sys
from typing import Literal
from pydantic import BaseModel, Field
from models.findings import Finding, Severity, VerificationStatus

def tool_command_prefix(module: str, executable: str) -> list[str] | None:
    """Prefer the analyzer installed beside this Python interpreter."""
    if importlib.util.find_spec(module) is not None:
        return [sys.executable, "-m", module]
    found = shutil.which(executable)
    return [found] if found else None


class AnalysisResult(BaseModel):
    """Outcome of one analyzer, including tool failures that must remain visible."""
    tool: str
    status: Literal["completed", "unavailable", "failed"]
    findings: list[Finding] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)

def source_snippet(source: str, start: int, end: int | None = None, context: int = 0) -> str:
    """Return a bounded source excerpt around one-based line numbers."""
    lines = source.splitlines()
    if not lines:
        return ""
    first = max(1, start - context)
    last = min(len(lines), max(start, end or start) + context)
    return "\n".join(f"{number}: {lines[number - 1]}" for number in range(first, last + 1))[:4000]

def make_finding(*, tool: str, rule: str, title: str, category: str, severity: Severity, path: str, start: int, end: int | None, source: str, description: str, why: str, fix: str, confidence: float) -> Finding:
    """Build a deterministic finding ID and validate the complete record."""
    identity = f"{tool}|{rule}|{path}|{start}|{title}".encode("utf-8")
    finding_id = hashlib.sha256(identity).hexdigest()[:16]
    lines = source.splitlines()
    line_start = max(1, min(start, max(1, len(lines))))
    line_end = max(line_start, min(end or line_start, max(1, len(lines))))
    return Finding(finding_id=finding_id, title=title, category=category, rule_id=rule, severity=severity, file_path=path, line_start=line_start, line_end=line_end, code_snippet=source_snippet(source, line_start, line_end), description=description, why_it_is_a_problem=why, suggested_fix=fix, confidence=confidence, verification_status=VerificationStatus.UNVERIFIED)

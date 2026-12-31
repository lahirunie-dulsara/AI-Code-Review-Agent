"""Redacted Markdown and JSON serialization for completed review state."""
from __future__ import annotations
import json
import re
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

_SECRET_ASSIGNMENT = re.compile(r"(?i)([\"']?(?:api[_-]?key|access[_-]?token|token|password|secret)[\"']?\s*[:=]\s*[\"']?)([^\"'\s,}\]]{6,})")
_GITHUB_TOKEN = re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")
_AWS_KEY = re.compile(r"\bAKIA[0-9A-Z]{16}\b")

def redact_sensitive_text(value: str) -> str:
    """Mask common credential assignments and token formats before display/export."""
    value = _SECRET_ASSIGNMENT.sub(r"\1[REDACTED]", value)
    value = _GITHUB_TOKEN.sub("[REDACTED_TOKEN]", value)
    return _AWS_KEY.sub("[REDACTED_AWS_KEY]", value)

def _dump(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value

def _finding_data(finding: Any, approved_ids: set[str]) -> dict[str, Any]:
    item = _dump(finding)
    for field in ("title", "code_snippet", "description", "why_it_is_a_problem", "suggested_fix"):
        item[field] = redact_sensitive_text(str(item.get(field, "")))
    item["approved_for_human_use"] = item["finding_id"] in approved_ids
    return item

def build_report_data(state: Mapping[str, Any], approved_ids: Iterable[str] = ()) -> dict[str, Any]:
    """Create a JSON-safe, credential-redacted report from final graph state."""
    approved = set(approved_ids)
    repository = state.get("repository")
    results = state.get("tool_results", {})
    findings = [_finding_data(item, approved) for item in state.get("verified_findings", [])]
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository": {
            "name": redact_sensitive_text(getattr(repository, "display_name", "unknown")),
            "source": getattr(repository, "source", "unknown"),
            "language": getattr(repository, "language", "Python"),
            "python_files": len(getattr(repository, "files", [])),
            "source_bytes": getattr(repository, "total_bytes", 0),
        },
        "overview": redact_sensitive_text(str(state.get("repository_overview", ""))),
        "review_summary": redact_sensitive_text(str(state.get("review_summary", ""))),
        "tool_results": {name: {"status": result.status, "finding_count": len(result.findings), "errors": [redact_sensitive_text(error) for error in result.errors]} for name, result in results.items()},
        "findings": findings,
        "errors": [redact_sensitive_text(str(error)) for error in state.get("errors", [])],
    }

def render_markdown_report(state: Mapping[str, Any], approved_ids: Iterable[str] = ()) -> str:
    """Render grouped findings and analysis coverage as a Markdown report."""
    data = build_report_data(state, approved_ids)
    findings = data["findings"]
    order = ["Critical", "High", "Medium", "Low", "Informational"]
    counts = {severity: sum(item["severity"] == severity for item in findings) for severity in order}
    lines = [f"# Code review: {data['repository']['name']}", "", f"Generated: {data['generated_at']}", "", "## Overview", "", data["overview"] or "No repository overview available.", "", data["review_summary"], "", "## Finding summary", ""]
    lines.extend(f"- **{severity}:** {counts[severity]}" for severity in order)
    lines.extend(["", "## Findings", ""])
    for severity in order:
        group = [item for item in findings if item["severity"] == severity]
        if not group:
            continue
        lines.extend([f"### {severity}", ""])
        categories = sorted({item["category"] for item in group})
        for category in categories:
            lines.extend([f"#### {category}", ""])
            for item in (entry for entry in group if entry["category"] == category):
                lines.extend([f"##### {item['title']}", "", f"**Location:** `{item['file_path']}:{item['line_start']}-{item['line_end']}`", f"**Confidence:** {item['confidence']:.0%} ? **Status:** {item['verification_status']}", f"**Human approval:** {'Approved' if item['approved_for_human_use'] else 'Not approved'}", "", item["description"], "", f"**Why it matters:** {item['why_it_is_a_problem']}", "", "**Evidence:**", "", "```python", item["code_snippet"], "```", "", f"**Suggested fix:** {item['suggested_fix']}", ""])
    if not findings:
        lines.append("No source-backed findings were verified.")
    lines.extend(["", "## Static analysis coverage", ""])
    for name, result in data["tool_results"].items():
        lines.append(f"- **{name}:** {result['status']} ({result['finding_count']} finding(s))")
    if data["errors"]:
        lines.extend(["", "## Workflow notes", "", *[f"- {error}" for error in data["errors"]]])
    return "\n".join(lines).strip() + "\n"

def render_json_report(state: Mapping[str, Any], approved_ids: Iterable[str] = ()) -> str:
    """Render a stable, indented JSON report without secrets from source evidence."""
    return json.dumps(build_report_data(state, approved_ids), indent=2, ensure_ascii=False) + "\n"

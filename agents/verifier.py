"""Deterministic evidence, line-range, and duplicate checks for candidate findings."""
from __future__ import annotations
import re
from models.findings import Finding, VerificationStatus
from tools.analysis_common import AnalysisResult
from tools.repository_loader import RepositorySnapshot

def _clean_snippet(value: str) -> str:
    lines = []
    for line in value.splitlines():
        line = re.sub(r"^\s*\d+:\s?", "", line)
        if line.strip():
            lines.append(line.strip())
    return "\n".join(lines)

def _evidence_matches(finding: Finding, source: str) -> bool:
    rows = source.splitlines()
    actual = "\n".join(line.strip() for line in rows[finding.line_start - 1:finding.line_end])
    excerpt = _clean_snippet(finding.code_snippet)
    if not actual or not excerpt:
        return False
    normalized_actual = re.sub(r"\s+", " ", actual)
    normalized_excerpt = re.sub(r"\s+", " ", excerpt)
    return normalized_excerpt == normalized_actual or normalized_excerpt in normalized_actual

def verify_findings(repository: RepositorySnapshot, static_results: dict[str, AnalysisResult], candidates: list[Finding]) -> tuple[list[Finding], list[Finding]]:
    """Return unique supported findings and rejected claims for transparent diagnostics."""
    pool = [finding for result in static_results.values() for finding in result.findings] + list(candidates)
    accepted: list[Finding] = []
    rejected: list[Finding] = []
    seen: set[tuple[str, int, int, str]] = set()
    for finding in pool:
        source = repository.source_files.get(finding.file_path)
        valid_range = source is not None and finding.line_start <= finding.line_end <= len(source.splitlines())
        if not valid_range or not _evidence_matches(finding, source or ""):
            rejected.append(finding.model_copy(update={"verification_status": VerificationStatus.REJECTED}))
            continue
        status = VerificationStatus.VERIFIED if finding.confidence >= 0.65 else VerificationStatus.MANUAL_REVIEW
        verified = finding.model_copy(update={"verification_status": status})
        key = (finding.file_path, finding.line_start, finding.line_end, re.sub(r"\W+", " ", finding.title.lower()).strip())
        if key in seen:
            continue
        seen.add(key)
        accepted.append(verified)
    accepted.sort(key=lambda item: ({"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Informational": 4}[item.severity.value], item.file_path, item.line_start))
    return accepted, rejected

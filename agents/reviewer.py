"""LLM code review over bounded source and deterministic analysis context."""
from __future__ import annotations
import hashlib
from pydantic import BaseModel, ConfigDict, Field
from models.findings import Finding, Severity, VerificationStatus
from tools.analysis_common import AnalysisResult
from tools.repository_loader import RepositorySnapshot
from config.settings import Settings, settings
from agents.llm import get_chat_model
from agents.prompts import INVESTIGATION_SYSTEM, REVIEW_SYSTEM

class CandidateFinding(BaseModel):
    """An LLM claim before source-evidence verification."""
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=240)
    category: str = Field(min_length=2, max_length=80)
    severity: Severity
    file_path: str
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    code_snippet: str = Field(min_length=1, max_length=4000)
    description: str
    why_it_is_a_problem: str
    suggested_fix: str
    confidence: float = Field(ge=0.0, le=1.0)

class ReviewOutput(BaseModel):
    """Structured AI review response."""
    model_config = ConfigDict(extra="forbid")
    findings: list[CandidateFinding] = Field(default_factory=list, max_length=30)
    summary: str = ""

def _source_context(repository: RepositorySnapshot, paths: list[str], budget: int = 70_000) -> str:
    pieces: list[str] = []
    used = 0
    for path in paths:
        source = repository.source_files.get(path)
        if source is None or used >= budget:
            continue
        excerpt = source[: budget - used]
        pieces.append(f"\n--- FILE {path} ---\n{excerpt}")
        used += len(excerpt)
    return "".join(pieces)

def _tool_context(results: dict[str, AnalysisResult], *, budget: int = 30_000, finding_limit: int = 100) -> str:
    lines: list[str] = []
    for tool, result in results.items():
        lines.append(f"{tool}: {result.status}; findings={len(result.findings)}; errors={result.errors}")
        for finding in result.findings[:finding_limit]:
            lines.append(f"- {finding.file_path}:{finding.line_start} {finding.title}: {finding.description}")
    return "\n".join(lines)[:budget]

def review_source(repository: RepositorySnapshot, paths: list[str], results: dict[str, AnalysisResult], *, investigation_findings: list[Finding] | None = None, config: Settings = settings) -> tuple[list[Finding], str]:
    """Review source with bounded retries and return unverified candidate findings."""
    model = get_chat_model(config)
    if model is None:
        return [], "No LLM credentials or local Ollama configuration were supplied; static analysis results are available."
    focused = investigation_findings or []
    local_mode = config.llm_provider.strip().lower() == "ollama"
    source_budget = 5_500 if local_mode else 70_000
    tool_budget = 3_000 if local_mode else 30_000
    tool_finding_limit = 12 if local_mode else 100
    prompt = {"source": _source_context(repository, paths, budget=source_budget), "static_analysis": _tool_context(results, budget=tool_budget, finding_limit=tool_finding_limit), "uncertain_findings": [item.model_dump(mode="json") for item in focused[:5 if local_mode else 30]]}
    system = INVESTIGATION_SYSTEM if focused else REVIEW_SYSTEM
    last_error: Exception | None = None
    for _ in range(2):
        try:
            output = model.with_structured_output(ReviewOutput).invoke([("system", system), ("human", str(prompt))])
            available = set(repository.files)
            findings: list[Finding] = []
            output_findings = output.findings[:5] if local_mode else output.findings
            for item in output_findings:
                if item.file_path not in available:
                    continue
                identity = f"llm|{item.file_path}|{item.line_start}|{item.title}".encode("utf-8")
                findings.append(Finding(finding_id=hashlib.sha256(identity).hexdigest()[:16], rule_id="AI_REVIEW", **item.model_dump(), verification_status=VerificationStatus.UNVERIFIED))
            return findings, output.summary
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f"Structured code review failed after 2 attempts ({type(last_error).__name__}).")

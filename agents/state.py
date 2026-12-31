"""Typed LangGraph state shared by the review workflow nodes."""
from __future__ import annotations
from operator import add
from typing import Annotated, TypedDict
from models.findings import Finding
from tools.analysis_common import AnalysisResult
from tools.repository_loader import RepositorySnapshot
from agents.planner import ReviewPlan

class ReviewState(TypedDict, total=False):
    """Serializable review state; only errors and conversation append across nodes."""
    review_id: str
    repository: RepositorySnapshot
    repository_overview: str
    plan: ReviewPlan
    selected_tools: list[str]
    selected_files: list[str]
    completed_tools: list[str]
    tool_results: dict[str, AnalysisResult]
    candidate_findings: list[Finding]
    verified_findings: list[Finding]
    review_summary: str
    investigation_count: int
    max_investigations: int
    investigation_targets: list[str]
    errors: Annotated[list[str], add]
    conversation_context: Annotated[list[dict[str, str]], add]

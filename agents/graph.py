"""LangGraph workflow for an explainable, bounded Python code review."""
from __future__ import annotations
import sqlite3
from pathlib import Path
from typing import Literal
from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from models.findings import VerificationStatus
from tools.ast_analyzer import analyze_ast
from tools.bandit_analyzer import analyze_bandit
from tools.ruff_analyzer import analyze_ruff
from config.settings import Settings, settings
from agents.planner import deterministic_plan, plan_review
from agents.reviewer import review_source
from agents.state import ReviewState
from agents.verifier import verify_findings


def analyze_repository_node(state: ReviewState) -> dict:
    """Summarize inventory and source shape without importing repository modules."""
    repository = state["repository"]
    entry_candidates = [path for path in repository.files if Path(path).name in {"main.py", "app.py", "cli.py", "__main__.py"}]
    modules = [path for path in repository.files if Path(path).name == "__init__.py"]
    overview = (
        f"Repository: {repository.display_name}\n"
        f"Python files: {len(repository.files)}; source bytes: {repository.total_bytes}\n"
        f"Likely entry points: {entry_candidates[:20] or ['not identified']}\n"
        f"Package markers: {modules[:30] or ['not identified']}\n"
        f"Inventory:\n{repository.structure}"
    )
    return {"repository_overview": overview, "completed_tools": [], "tool_results": {}, "investigation_count": 0, "max_investigations": min(1, state.get("max_investigations", 1))}


def plan_review_node(state: ReviewState) -> dict:
    """Build a validated plan, falling back to deterministic tool selection."""
    repository = state["repository"]
    try:
        plan = plan_review(repository, state.get("repository_overview", ""), settings)
        errors: list[str] = []
    except Exception as exc:
        plan = deterministic_plan(repository)
        errors = [f"LLM planning failed; deterministic plan used ({type(exc).__name__})."]
    return {"plan": plan, "selected_tools": list(plan.selected_tools), "selected_files": list(plan.selected_files), "errors": errors}


def _run_tool_node(state: ReviewState, name: Literal["ruff", "bandit", "ast"], config: Settings = settings) -> dict:
    """Run one selected analyzer and merge its result into shared state."""
    if name == "ruff":
        result = analyze_ruff(state["repository"].source_files, timeout=config.analysis_timeout_seconds)
    elif name == "bandit":
        result = analyze_bandit(state["repository"].source_files, timeout=config.analysis_timeout_seconds)
    else:
        result = analyze_ast(state["repository"].source_files)
    results = dict(state.get("tool_results", {}))
    results[name] = result
    return {"tool_results": results, "completed_tools": [*state.get("completed_tools", []), name], "errors": result.errors}


def ruff_analysis_node(state: ReviewState) -> dict:
    """Run Ruff if it was selected by the planner."""
    return _run_tool_node(state, "ruff")


def bandit_analysis_node(state: ReviewState) -> dict:
    """Run Bandit if it was selected by the planner."""
    return _run_tool_node(state, "bandit")


def ast_analysis_node(state: ReviewState) -> dict:
    """Run Python AST checks if they were selected by the planner."""
    return _run_tool_node(state, "ast")


def route_next_tool(state: ReviewState) -> str:
    """Route to the next selected tool in stable order, then the AI reviewer."""
    complete = set(state.get("completed_tools", []))
    for name in state.get("selected_tools", []):
        if name not in complete and name in {"ruff", "bandit", "ast"}:
            return name
    return "review"


def route_after_plan(state: ReviewState) -> str:
    """Route directly to the first selected analyzer, or to review if none."""
    for tool in state.get("selected_tools", []):
        if tool in {"ruff", "bandit", "ast"}:
            return tool
    return "review"


def review_code_node(state: ReviewState) -> dict:
    """Run a bounded AI review or a focused second investigation pass."""
    repository = state["repository"]
    is_investigation = state.get("investigation_count", 0) > 0
    if is_investigation:
        paths = state.get("investigation_targets", [])
        uncertain = [item for item in state.get("verified_findings", []) if item.verification_status == VerificationStatus.MANUAL_REVIEW]
    else:
        paths = state.get("selected_files", repository.files)
        uncertain = []
    try:
        findings, summary = review_source(repository, paths, state.get("tool_results", {}), investigation_findings=uncertain, config=settings)
        errors: list[str] = []
    except Exception as exc:
        findings = []
        summary = "AI review could not complete; deterministic analysis findings remain available."
        errors = [f"LLM review failed after bounded retries ({type(exc).__name__})."]
    return {"candidate_findings": findings, "review_summary": summary, "errors": errors}


def verify_findings_node(state: ReviewState) -> dict:
    """Validate paths, line ranges, source evidence, and duplicate findings."""
    candidates = list(state.get("candidate_findings", []))
    if state.get("investigation_count", 0) > 0:
        candidates.extend(item for item in state.get("verified_findings", []) if item.verification_status == VerificationStatus.VERIFIED)
    accepted, rejected = verify_findings(state["repository"], state.get("tool_results", {}), candidates)
    errors = [f"Verifier rejected unsupported finding {item.finding_id}." for item in rejected]
    return {"verified_findings": accepted, "errors": errors}


def investigate_node(state: ReviewState) -> dict:
    """Choose focused context for at most one re-review of uncertain findings."""
    repository = state["repository"]
    uncertain = [item for item in state.get("verified_findings", []) if item.verification_status == VerificationStatus.MANUAL_REVIEW]
    targets = list(dict.fromkeys(item.file_path for item in uncertain))
    # Include files that appear to import a target module, capped to keep the pass bounded.
    module_names = {Path(path).with_suffix("").as_posix().replace("/", ".") for path in targets}
    for path, source in repository.source_files.items():
        if path in targets:
            continue
        if any(name in source for name in module_names) and len(targets) < 6:
            targets.append(path)
    return {"investigation_count": state.get("investigation_count", 0) + 1, "investigation_targets": targets}


def route_after_verification(state: ReviewState) -> str:
    """Allow one investigation pass when evidence remains uncertain."""
    has_uncertain = any(item.verification_status == VerificationStatus.MANUAL_REVIEW for item in state.get("verified_findings", []))
    if has_uncertain and state.get("investigation_count", 0) < state.get("max_investigations", 1):
        return "investigate"
    return "done"


def build_review_graph(checkpoint_path: str | Path = "reports/reviews.sqlite", *, checkpointer=None):
    """Compile the review StateGraph with a SQLite checkpoint saver by default."""
    builder = StateGraph(ReviewState)
    builder.add_node("analyze_repository", analyze_repository_node)
    builder.add_node("plan_review", plan_review_node)
    builder.add_node("ruff_analysis", ruff_analysis_node)
    builder.add_node("bandit_analysis", bandit_analysis_node)
    builder.add_node("ast_analysis", ast_analysis_node)
    builder.add_node("review_code", review_code_node)
    builder.add_node("verify_findings", verify_findings_node)
    builder.add_node("investigate", investigate_node)

    builder.add_edge(START, "analyze_repository")
    builder.add_edge("analyze_repository", "plan_review")
    builder.add_conditional_edges("plan_review", route_after_plan, {"ruff": "ruff_analysis", "bandit": "bandit_analysis", "ast": "ast_analysis", "review": "review_code"})
    builder.add_conditional_edges("ruff_analysis", route_next_tool, {"ruff": "ruff_analysis", "bandit": "bandit_analysis", "ast": "ast_analysis", "review": "review_code"})
    builder.add_conditional_edges("bandit_analysis", route_next_tool, {"ruff": "ruff_analysis", "bandit": "bandit_analysis", "ast": "ast_analysis", "review": "review_code"})
    builder.add_conditional_edges("ast_analysis", route_next_tool, {"ruff": "ruff_analysis", "bandit": "bandit_analysis", "ast": "ast_analysis", "review": "review_code"})
    builder.add_edge("review_code", "verify_findings")
    builder.add_conditional_edges("verify_findings", route_after_verification, {"investigate": "investigate", "done": END})
    builder.add_edge("investigate", "review_code")

    if checkpointer is None:
        from langgraph.checkpoint.sqlite import SqliteSaver
        path = Path(checkpoint_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(path), check_same_thread=False)
        safe_types = [
            ("agents.planner", "ReviewPlan"),
            ("models.findings", "Finding"),
            ("models.findings", "Severity"),
            ("models.findings", "VerificationStatus"),
            ("tools.analysis_common", "AnalysisResult"),
            ("tools.repository_loader", "RepositorySnapshot"),
        ]
        serializer = JsonPlusSerializer(allowed_msgpack_modules=safe_types)
        checkpointer = SqliteSaver(connection, serde=serializer)
    return builder.compile(checkpointer=checkpointer)

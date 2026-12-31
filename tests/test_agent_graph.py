from models.findings import Severity
from tools.analysis_common import make_finding
from tools.repository_loader import RepositorySnapshot
from agents.verifier import verify_findings

def test_verifier_checks_source_evidence_and_rejects_bad_line() -> None:
    source = "def run():\n    return 3\n"
    repository = RepositorySnapshot(source="local", display_name="sample", files=["main.py"], source_files={"main.py": source}, structure="main.py", total_bytes=len(source))
    supported = make_finding(tool="ast", rule="test", title="Return expression", category="Code quality", severity=Severity.LOW, path="main.py", start=2, end=2, source=source, description="d", why="w", fix="f", confidence=0.8)
    invalid = supported.model_copy(update={"finding_id": "invalid000000000", "line_start": 8, "line_end": 8})
    accepted, rejected = verify_findings(repository, {}, [supported, invalid])
    assert len(accepted) == 1 and accepted[0].verification_status == "verified"
    assert len(rejected) == 1 and rejected[0].verification_status == "rejected"

def test_verifier_marks_low_confidence_evidence_for_manual_review() -> None:
    source = "value = 1\n"
    repository = RepositorySnapshot(source="local", display_name="sample", files=["main.py"], source_files={"main.py": source}, structure="main.py", total_bytes=len(source))
    candidate = make_finding(tool="llm", rule="x", title="Consider edge case", category="Bug", severity=Severity.MEDIUM, path="main.py", start=1, end=1, source=source, description="d", why="w", fix="f", confidence=0.4)
    accepted, _ = verify_findings(repository, {}, [candidate])
    assert accepted[0].verification_status == "manual_review"


def test_graph_routes_selected_tool_and_checkpoints(monkeypatch) -> None:
    from langgraph.checkpoint.memory import InMemorySaver
    from agents import graph as graph_module
    from agents.planner import ReviewPlan

    source = "value = 1\n"
    repository = RepositorySnapshot(source="local", display_name="sample", files=["main.py"], source_files={"main.py": source}, structure="main.py", total_bytes=len(source))
    monkeypatch.setattr(graph_module, "plan_review", lambda repository, overview, config: ReviewPlan(selected_tools=["ast"], selected_files=["main.py"], rationale="test"))
    monkeypatch.setattr(graph_module, "review_source", lambda *args, **kwargs: ([], "review complete"))
    workflow = graph_module.build_review_graph(checkpointer=InMemorySaver())
    run_config = {"configurable": {"thread_id": "stage4-test"}}
    result = workflow.invoke({"repository": repository, "review_id": "stage4-test"}, run_config)
    assert result["completed_tools"] == ["ast"]
    assert result["tool_results"]["ast"].status == "completed"
    assert workflow.get_state(run_config).values["review_summary"] == "review complete"


def test_default_sqlite_checkpointer_restores_pydantic_state(monkeypatch) -> None:
    from agents import graph as graph_module
    from agents.planner import ReviewPlan

    source = "value = 1\n"
    repository = RepositorySnapshot(source="local", display_name="sample", files=["main.py"], source_files={"main.py": source}, structure="main.py", total_bytes=len(source))
    monkeypatch.setattr(graph_module, "plan_review", lambda repository, overview, config: ReviewPlan(selected_tools=["ast"], selected_files=["main.py"], rationale="sqlite test"))
    monkeypatch.setattr(graph_module, "review_source", lambda *args, **kwargs: ([], "sqlite checkpoint complete"))
    workflow = graph_module.build_review_graph(":memory:")
    run_config = {"configurable": {"thread_id": "sqlite-stage4-test"}}
    result = workflow.invoke({"repository": repository}, run_config)
    restored = workflow.get_state(run_config).values
    assert result["repository"].display_name == "sample"
    assert restored["repository"].source_files["main.py"] == source
    assert restored["review_summary"] == "sqlite checkpoint complete"

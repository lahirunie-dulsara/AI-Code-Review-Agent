from models.findings import Severity
from services.report_generator import build_report_data, render_json_report, render_markdown_report
from tools.analysis_common import make_finding
from tools.repository_loader import RepositorySnapshot

def test_reports_group_findings_and_redact_credentials() -> None:
    source = "api_key = 'abcdefghijk'\n"
    repository = RepositorySnapshot(source="local", display_name="demo", files=["main.py"], source_files={"main.py": source}, structure="main.py", total_bytes=len(source))
    finding = make_finding(tool="test", rule="x", title="Secret assignment", category="Security", severity=Severity.HIGH, path="main.py", start=1, end=1, source=source, description="A credential is exposed.", why="It can be reused.", fix="Read the secret from a protected environment variable.", confidence=0.9)
    state = {"repository": repository, "repository_overview": "demo", "verified_findings": [finding], "tool_results": {}, "errors": []}
    data = build_report_data(state, {finding.finding_id})
    assert data["findings"][0]["approved_for_human_use"] is True
    assert "abcdefghijk" not in render_json_report(state)
    assert "### High" in render_markdown_report(state)


def test_offline_followups_answer_tools_and_pathlib_distinctly(monkeypatch) -> None:
    from services import followup_service
    from tools.analysis_common import AnalysisResult

    monkeypatch.setattr(followup_service, "get_chat_model", lambda config: None)
    source = "from pathlib import Path\n\ndef load(path: str) -> str:\n    \"\"\"Read a file.\"\"\"\n    return Path(path).read_text()\n"
    repository = RepositorySnapshot(source="local", display_name="demo", files=["main.py"], source_files={"main.py": source}, structure="main.py", total_bytes=len(source))
    state = {"repository": repository, "verified_findings": [], "tool_results": {"ruff": AnalysisResult(tool="ruff", status="completed", findings=[]), "ast": AnalysisResult(tool="ast", status="completed", findings=[])}}
    tools_answer = followup_service.answer_followup("what are the tools used", state)
    path_answer = followup_service.answer_followup("what is pathlib.Path", state)
    assert "Ruff" in tools_answer or "ruff" in tools_answer
    assert "object for working with filesystem paths" in path_answer
    assert tools_answer != path_answer

def test_offline_practice_followup_separates_issues_and_positive_evidence(monkeypatch) -> None:
    from services import followup_service

    monkeypatch.setattr(followup_service, "get_chat_model", lambda config: None)
    source = "def greet(name: str) -> str:\n    \"\"\"Return a greeting.\"\"\"\n    return f'Hello {name}'\n"
    repository = RepositorySnapshot(source="local", display_name="demo", files=["main.py"], source_files={"main.py": source}, structure="main.py", total_bytes=len(source))
    finding = make_finding(tool="ruff", rule="F821", title="Undefined name", category="Bug", severity=Severity.HIGH, path="main.py", start=3, end=3, source=source, description="A name is not defined.", why="The function can fail at runtime.", fix="Use a defined variable.", confidence=0.9)
    state = {"repository": repository, "verified_findings": [finding], "tool_results": {}}
    answer = followup_service.answer_followup("what are the bad and good coding practices", state)
    assert "Bad practices flagged" in answer
    assert "Positive practices visible" in answer
    assert "Type annotations" in answer

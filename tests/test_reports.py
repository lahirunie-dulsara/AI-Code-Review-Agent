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

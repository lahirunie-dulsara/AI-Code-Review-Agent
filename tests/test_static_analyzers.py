from models.findings import Severity
from tools.ast_analyzer import analyze_ast
from tools.analysis_common import make_finding

def test_ast_reports_syntax_error_with_valid_location() -> None:
    result = analyze_ast({"broken.py": "def f(:\n    pass\n"})
    assert result.status == "completed"
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.file_path == "broken.py"
    assert finding.line_start == 1
    assert finding.severity == Severity.HIGH

def test_ast_reports_mutable_default_and_bare_except() -> None:
    result = analyze_ast({"sample.py": "def collect(items=[]):\n    try:\n        return items\n    except:\n        return []\n"})
    assert {finding.title for finding in result.findings} == {"Mutable default argument in collect", "Bare except clause"}

def test_finding_ids_are_stable_and_snippets_are_bounded_to_source() -> None:
    args = dict(tool="ruff", rule="F821", title="undefined name", category="Bug", severity=Severity.HIGH, path="pkg/a.py", start=4, end=8, source="a\nb\nc\nd\n", description="d", why="w", fix="f", confidence=0.8)
    first = make_finding(**args)
    second = make_finding(**args)
    assert first.finding_id == second.finding_id
    assert first.line_start == 4 and first.line_end == 4
    assert first.code_snippet == "4: d"

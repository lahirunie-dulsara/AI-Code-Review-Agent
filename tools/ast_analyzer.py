"""Deterministic Python syntax and structural checks using the standard-library AST."""
from __future__ import annotations
import ast
from collections import Counter
from collections.abc import Mapping
from models.findings import Severity
from tools.analysis_common import AnalysisResult, make_finding

def analyze_ast(source_files: Mapping[str, str]) -> AnalysisResult:
    """Parse source without importing it and report syntax and common structural risks."""
    findings = []
    errors: list[str] = []
    for path, source in source_files.items():
        try:
            tree = ast.parse(source, filename=path, type_comments=True)
        except SyntaxError as exc:
            line = max(1, exc.lineno or 1)
            details = exc.msg or "Invalid Python syntax."
            findings.append(make_finding(tool="ast", rule="PY-SYNTAX", title="Python syntax error", category="Bug", severity=Severity.HIGH, path=path, start=line, end=exc.end_lineno or line, source=source, description=details, why="Python cannot parse this file, so code at or after the syntax error cannot be loaded normally.", fix="Correct the syntax at the reported line and confirm the file parses.", confidence=0.99))
            continue
        top_level = [node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        for name, count in Counter(top_level).items():
            if count > 1:
                node = next(node for node in tree.body if getattr(node, "name", None) == name)
                findings.append(make_finding(tool="ast", rule="PY-DUPLICATE-DEF", title=f"Duplicate top-level definition: {name}", category="Bug", severity=Severity.MEDIUM, path=path, start=node.lineno, end=getattr(node, "end_lineno", node.lineno), source=source, description=f"The module defines {name!r} more than once at top level.", why="A later definition replaces the earlier binding and can silently change which implementation callers use.", fix="Rename or remove the duplicate definition, or make the intended override explicit.", confidence=0.84))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                defaults = [*node.args.defaults, *(item for item in node.args.kw_defaults if item is not None)]
                mutable = next((item for item in defaults if isinstance(item, (ast.List, ast.Dict, ast.Set))), None)
                if mutable is not None:
                    findings.append(make_finding(tool="ast", rule="PY-MUTABLE-DEFAULT", title=f"Mutable default argument in {node.name}", category="Bug", severity=Severity.MEDIUM, path=path, start=mutable.lineno, end=getattr(mutable, "end_lineno", mutable.lineno), source=source, description=f"Function {node.name!r} uses a list, dict, or set as a default argument.", why="Python creates default objects once, so mutations can leak between calls.", fix="Use None as the default and create a new mutable object inside the function.", confidence=0.92))
            elif isinstance(node, ast.ExceptHandler) and node.type is None:
                findings.append(make_finding(tool="ast", rule="PY-BARE-EXCEPT", title="Bare except clause", category="Code quality", severity=Severity.MEDIUM, path=path, start=node.lineno, end=getattr(node, "end_lineno", node.lineno), source=source, description="This handler catches every exception, including process-control exceptions.", why="Unexpected failures can be hidden and interrupts such as KeyboardInterrupt may be swallowed.", fix="Catch the narrow exception types expected at this point and handle or re-raise them explicitly.", confidence=0.9))
    return AnalysisResult(tool="ast", status="completed", findings=findings, errors=errors)

"""Dispatch selected deterministic analyzers over a repository source snapshot."""
from collections.abc import Mapping, Sequence
from tools.analysis_common import AnalysisResult
from tools.ast_analyzer import analyze_ast
from tools.bandit_analyzer import analyze_bandit
from tools.ruff_analyzer import analyze_ruff

def run_selected_analyses(source_files: Mapping[str, str], selected_tools: Sequence[str], timeout: int = 30) -> dict[str, AnalysisResult]:
    """Run only requested tools and return a result for each selected tool name."""
    runners = {"ruff": lambda: analyze_ruff(source_files, timeout), "bandit": lambda: analyze_bandit(source_files, timeout), "ast": lambda: analyze_ast(source_files)}
    results: dict[str, AnalysisResult] = {}
    for name in dict.fromkeys(selected_tools):
        runner = runners.get(name.lower())
        results[name] = runner() if runner else AnalysisResult(tool=name, status="unavailable", errors=[f"Unknown analyzer: {name}."])
    return results

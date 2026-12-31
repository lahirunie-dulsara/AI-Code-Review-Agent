"""Structured review planning and deterministic fallback decisions."""
from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from tools.repository_loader import RepositorySnapshot
from config.settings import Settings, settings
from agents.llm import get_chat_model
from agents.prompts import PLANNER_SYSTEM

ToolName = Literal["ruff", "bandit", "ast"]
class ReviewPlan(BaseModel):
    """Validated tool selection and file scope produced by the planner."""
    model_config = ConfigDict(extra="forbid")
    selected_tools: list[ToolName] = Field(min_length=1)
    selected_files: list[str]
    focus_areas: list[str] = Field(default_factory=list)
    rationale: str = ""

def _signals(repository: RepositorySnapshot) -> list[str]:
    terms = ("subprocess", "os.system", "eval(", "exec(", "pickle", "yaml.load", "shell=true", "sqlite", "password", "token")
    joined = "\n".join(repository.source_files.values()).lower()
    return [term for term in terms if term in joined]

def deterministic_plan(repository: RepositorySnapshot) -> ReviewPlan:
    """Choose safe baseline analyzers and add Bandit when security signals appear."""
    selected = ["ast", "ruff"]
    signals = _signals(repository)
    if signals:
        selected.append("bandit")
    return ReviewPlan(selected_tools=selected, selected_files=list(repository.files), focus_areas=["syntax and structure", "bugs and code quality", *( ["security-sensitive patterns"] if signals else [])], rationale="AST and Ruff run for Python sources; Bandit is added when common security-sensitive operations are present.")

def plan_review(repository: RepositorySnapshot, overview: str, config: Settings = settings) -> ReviewPlan:
    """Ask the configured model for tool/file selection, with deterministic fallback."""
    fallback = deterministic_plan(repository)
    model = get_chat_model(config)
    if model is None:
        return fallback
    local_mode = config.llm_provider.strip().lower() == "ollama"
    context = {"repository": repository.display_name, "files": repository.files[:80] if local_mode else repository.files, "overview": overview[:2500] if local_mode else overview, "available_tools": ["ast", "ruff", "bandit"], "signals": _signals(repository)}
    last_error: Exception | None = None
    for _ in range(2):
        try:
            proposed = model.with_structured_output(ReviewPlan).invoke([("system", PLANNER_SYSTEM), ("human", str(context))])
            allowed = set(repository.files)
            files = [path for path in proposed.selected_files if path in allowed]
            tools = list(dict.fromkeys(proposed.selected_tools))
            if "ast" not in tools:
                tools.append("ast")
            if not files:
                files = fallback.selected_files
            return ReviewPlan(selected_tools=tools, selected_files=files, focus_areas=proposed.focus_areas, rationale=proposed.rationale)
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f"Structured review planning failed after 2 attempts ({type(last_error).__name__}).")

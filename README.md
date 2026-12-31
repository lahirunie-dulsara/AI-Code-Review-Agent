# AI Code Review Agent

A Python-only agentic code review application that combines deterministic static analysis with bounded LLM reasoning. It accepts a public GitHub repository URL or local directory, reviews Python source, verifies evidence, and produces a downloadable Markdown or JSON report.

The application treats repositories as untrusted input. It does not install their dependencies or execute their code, tests, setup scripts, or other project files.

## Features

- Load a public GitHub repository or local directory with file-count and file-size limits.
- Exclude common generated, dependency, and VCS directories.
- Select Ruff, Bandit, and AST analysis conditionally from repository signals and the review plan.
- Use a configurable OpenAI-compatible endpoint or local Ollama model. Static analysis still works without an LLM.
- Return structured findings with severity, file and line, evidence, explanation, fix suggestion, confidence, and verification status.
- Verify paths, line ranges, and quoted source evidence; deduplicate supported findings and allow one bounded investigation pass.
- Display review progress, severity summaries, suggested fixes, and human approval controls in Streamlit. Approval records a decision; it never edits repository files.
- Export redacted Markdown and JSON reports and ask follow-up questions about a saved review.
- Persist graph state in SQLite for follow-up conversation context.

## Architecture

```mermaid
flowchart TD
    A[GitHub URL or local directory] --> B[Bounded repository loader]
    B --> C[Repository analyzer]
    C --> D[Review planner]
    D -->|conditional route| E[Ruff]
    D -->|conditional route| F[Bandit]
    D -->|conditional route| G[Python AST]
    E --> H[AI code reviewer]
    F --> H
    G --> H
    H --> I[Finding verifier]
    I -->|uncertain, at most once| J[Focused investigation]
    J --> H
    I --> K[Report and follow-up]
    K --> L[Streamlit and SQLite checkpoint]
```

The workflow is implemented with LangGraph `StateGraph`. A typed shared state carries the repository snapshot, plan, tool results, findings, errors, and conversation turns. The planner selects tools and files; each selected analyzer runs as its own node. The AI reviewer uses the same configured chat model as the planner and returns Pydantic-validated candidates. The verifier checks source-backed evidence before findings reach the report.

See [docs/architecture.md](docs/architecture.md) for the evaluation method and diagram.

## Requirements

- Python 3.11 or newer
- Git (needed for GitHub URL ingestion)
- Windows, macOS, or Linux
- An LLM endpoint is optional. Ollama is supported for local inference; no GPU is required.

## Setup

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If `.env` already exists, keep it and edit the values below as needed.

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

## Configure model inference

Edit `.env`. Do not commit this file; `.gitignore` excludes it.

### Local Ollama

```dotenv
LLM_PROVIDER=ollama
LLM_MODEL=qwen2.5:3b
OLLAMA_BASE_URL=http://localhost:11434/v1
```

The model must be available in Ollama. If needed, pull it with `ollama pull qwen2.5:3b`. The app uses shorter prompts for Ollama to fit a laptop-sized context window. Local inference runs on the machine and does not require an API key.

### OpenAI-compatible endpoint

```dotenv
LLM_PROVIDER=openai
LLM_MODEL=your-model-name
LLM_BASE_URL=https://your-provider.example/v1
LLM_API_KEY=your-key
```

Set the endpoint and key for the provider you use. The project does not assume that any provider offers a free tier. With no model configured, the app uses deterministic planning and static checks; AI code review is skipped and follow-up answers use the available report data.

## Run the application

```powershell
# Windows, from the project directory, with .venv activated
python -m streamlit run app.py
```

Or, without activating the virtual environment:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local address printed by Streamlit. Enter either a public URL such as `https://github.com/owner/repository` or a local repository directory, then select **Start review**.

The UI shows the repository inventory, current workflow stages, findings by severity, source references, suggested fixes, tool status, and report downloads. The follow-up area can answer questions about the findings, tool results, severity, file priority, and common source symbols. Broader code-aware answers require an LLM endpoint.

## Run tests and sample evaluation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.evaluate_samples
```

The tests cover repository loading limits, analyzer normalization, evidence verification, graph routing and checkpointing, report redaction, follow-up fallbacks, and labeled evaluation samples. The evaluator runs only static tools against the samples; it never executes sample code. It refreshes the example reports in `docs/example-reports/` and writes a machine-readable summary to `reports/evaluation.json`.

The included two-repository fixture set currently has 6 labeled rule/path pairs: 6 detected, 0 missed, and 2 additional low-severity Bandit import findings (counted as false positives against the narrow labels). This yields 0.75 rule-level precision and 1.00 recall for these fixtures. Evidence was supported for all 8 emitted findings, and static analysis took about 2.86 seconds in the measured local run. This tiny synthetic set is useful for regression checks but does not estimate real-world accuracy or LLM reasoning quality.

Example reports:

- [Buggy Python sample](docs/example-reports/buggy_python.md)
- [Security sample](docs/example-reports/security_python.md)

## Safety and persistence

- GitHub ingestion uses a shallow clone without checking out repository files; Python blobs are read as data.
- Ruff, Bandit, and AST inspect source and do not run it.
- File count, per-file size, aggregate source size, and subprocess time are bounded through settings.
- Repository text is treated as untrusted evidence in LLM prompts.
- Reports redact common credential patterns. This is output redaction, not a complete secret scanner.
- The default SQLite checkpoint is `reports/reviews.sqlite`. It can contain repository source, findings, and follow-up turns; keep it local and protected. Runtime reports and checkpoints are ignored by Git.

## Project structure

```text
app.py                         Streamlit interface
agents/                        LangGraph state, nodes, prompts, planner, reviewer, verifier
config/settings.py             Environment-backed settings
models/findings.py             Pydantic finding schema
tools/                         Repository loader and Ruff/Bandit/AST adapters
services/                      Reports, follow-up answers, repository service
evaluation/                    Labeled offline evaluation harness
sample_repositories/           Intentionally buggy and vulnerable fixtures
tests/                         Unit and workflow tests
docs/                          Architecture notes and example reports
```

## CV project entry

**AI Code Review Agent - Agentic Python Code Review System**

AI Engineering - Personal Portfolio Project

December 2026

- **Solved Problem:** Automates a first-pass review of Python repositories by identifying syntax, code-quality, security, and likely logic issues with source-backed evidence.
- **Project Specialties:** Built a conditional LangGraph workflow that plans Ruff, Bandit, and AST analysis, reviews selected source with a configurable LLM, verifies finding paths and line evidence, and permits one bounded investigation pass. Added safe repository ingestion without executing project code, SQLite checkpoints, human approval controls, follow-up questions, and redacted report exports.
- **Evaluation:** Added labeled buggy and security-focused sample repositories with rule-level precision/recall and evidence checks; 14 automated tests cover loaders, analyzers, graph behavior, persistence, reports, and follow-ups.
- **Key Technologies:** Python, LangChain, LangGraph, Streamlit, Pydantic, Ruff, Bandit, Python AST, Git, SQLite, Pytest, Ollama, OpenAI-compatible APIs

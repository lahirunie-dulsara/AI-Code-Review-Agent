# AI Code Review Agent

A Python-only agentic code review application built with LangChain, LangGraph, deterministic static analysis, and Streamlit. Repository ingestion treats source as untrusted data and never executes project code.

## Stage 2: setup and repository ingestion

Use Python 3.11+ and Git. Install dependencies from `requirements.txt` in a virtual environment, then copy `.env.example` to `.env` to configure inference. The loader accepts a local directory or public `https://github.com/owner/repository` URL. It inventories bounded Python source while excluding common generated and dependency directories.

No repository `setup.py`, dependency command, script, or test is run during ingestion. GitHub retrieval uses a shallow clone without checkout and reads Python blobs through Git.

Windows PowerShell setup: create a virtual environment with python -m venv .venv, activate it with .\.venv\Scripts\Activate.ps1, install packages with python -m pip install -r requirements.txt, then copy .env.example to .env. Run the automated tests with `python -m pytest` and start the app with `streamlit run app.py`.


## Stage 4: LangGraph workflow

The `agents` package uses a typed `StateGraph` with repository analysis, structured planning, conditional Ruff/Bandit/AST routing, bounded AI review, source-evidence verification, and at most one focused investigation pass. A configured OpenAI-compatible model or Ollama is shared by the planner and reviewer; deterministic planning remains available without model credentials.

The default graph checkpointer stores review state in `reports/reviews.sqlite`. Pass a stable `thread_id` in LangGraph's configurable run settings to resume or inspect a review. Checkpoint data can include repository source and findings, so keep the local database in a protected workspace.


## Stage 5: Streamlit, reports, and human review

Run the interface with `streamlit run app.py`. It accepts a public GitHub URL or local directory, shows workflow progress and verified findings, and downloads redacted Markdown or JSON reports. Reviewers can mark a recommendation approved in the UI; this records a human decision and never edits repository files. Follow-up conversation turns are stored in the graph checkpoint for that review thread.


## Stage 6: evaluation and documentation

Run the offline labeled sample evaluation with `python -m evaluation.evaluate_samples`. It writes a machine-readable summary to the ignored `reports/evaluation.json` and refreshes the example reports. Run all tests with `python -m pytest -q`. Neither command executes code from the sample repositories.

On the included two-repository fixture set, the latest run detected all 6 labeled rule/path pairs (6 true positives, 0 false negatives), with 2 additional low-severity Bandit import warnings (counted as 2 false positives against the narrow labels). That gives rule-level precision 0.75 and recall 1.00 on these fixtures. The verifier accepted evidence for all 8 findings (100%), and static analysis took 2.77 seconds in the local Python 3.12 environment. These are regression-fixture measurements, not estimates of real-world accuracy; the extra Bandit import warnings are surfaced for manual judgment.

Architecture and evaluation method: [docs/architecture.md](docs/architecture.md). Example reports: [buggy Python sample](docs/example-reports/buggy_python.md) and [security sample](docs/example-reports/security_python.md).

# Architecture and evaluation

```mermaid
flowchart TD
    A[URL or local path] --> B[Bounded repository loader]
    B --> C[Repository analyzer]
    C --> D[Review planner]
    D -->|conditional selection| E[Ruff]
    D -->|conditional selection| F[Bandit]
    D -->|conditional selection| G[Python AST]
    E --> H[AI code reviewer]
    F --> H
    G --> H
    H --> I[Evidence verifier]
    I -->|uncertain, once| J[Focused investigation]
    J --> H
    I --> K[Report and follow-up]
    K --> L[Streamlit UI and SQLite checkpoint]
```

## Evaluation method

`python -m evaluation.evaluate_samples` runs Ruff, Bandit, and AST against two intentionally flawed sample repositories. The expected rule set is declared in `evaluation/expectations.json`. Rule-level precision and recall are exact only for those labeled patterns; additional tool findings are counted as false positives for this small fixture set. The evaluator also runs the source-evidence verifier and records accepted/rejected evidence counts and static-analysis elapsed time. It does not invoke an LLM or execute sample code.

These fixtures are regression examples, not a representative benchmark. They cannot estimate real-world recall for bugs that have no deterministic signature.

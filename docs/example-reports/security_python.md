# Code review: security_python

Generated: 2026-12-31T09:11:36.022034+00:00

## Overview

security_python: 1 Python file(s), 415 source bytes.

Offline deterministic evaluation; LLM review was not invoked. Expected rules detected: 2/2. Evidence accepted: 4/4.

## Finding summary

- **Critical:** 0
- **High:** 1
- **Medium:** 1
- **Low:** 2
- **Informational:** 0

## Findings

### High

#### Security

##### B602: subprocess call with shell=True identified, security issue.

**Location:** `src/unsafe.py:11-11`
**Confidence:** 90% ? **Status:** verified
**Human approval:** Not approved

subprocess call with shell=True identified, security issue.

**Why it matters:** Bandit identified a security-sensitive pattern that may be unsafe depending on its inputs and runtime context.

**Evidence:**

```python
11:     return subprocess.run(command, shell=True, check=False, capture_output=True)
```

**Suggested fix:** Review the data flow and replace or constrain the flagged operation using the safest option for this use case.

### Medium

#### Security

##### B301: Pickle and modules that wrap it can be unsafe when used to deserialize untrusted data, possible security issue.

**Location:** `src/unsafe.py:7-7`
**Confidence:** 90% ? **Status:** verified
**Human approval:** Not approved

Pickle and modules that wrap it can be unsafe when used to deserialize untrusted data, possible security issue.

**Why it matters:** Bandit identified a security-sensitive pattern that may be unsafe depending on its inputs and runtime context.

**Evidence:**

```python
7:     return pickle.loads(payload)
```

**Suggested fix:** Review the data flow and replace or constrain the flagged operation using the safest option for this use case.

### Low

#### Security

##### B403: Consider possible security implications associated with pickle module.

**Location:** `src/unsafe.py:2-2`
**Confidence:** 90% ? **Status:** verified
**Human approval:** Not approved

Consider possible security implications associated with pickle module.

**Why it matters:** Bandit identified a security-sensitive pattern that may be unsafe depending on its inputs and runtime context.

**Evidence:**

```python
2: import pickle
```

**Suggested fix:** Review the data flow and replace or constrain the flagged operation using the safest option for this use case.

##### B404: Consider possible security implications associated with the subprocess module.

**Location:** `src/unsafe.py:3-3`
**Confidence:** 90% ? **Status:** verified
**Human approval:** Not approved

Consider possible security implications associated with the subprocess module.

**Why it matters:** Bandit identified a security-sensitive pattern that may be unsafe depending on its inputs and runtime context.

**Evidence:**

```python
3: import subprocess
```

**Suggested fix:** Review the data flow and replace or constrain the flagged operation using the safest option for this use case.


## Static analysis coverage

- **ast:** completed (0 finding(s))
- **ruff:** completed (0 finding(s))
- **bandit:** completed (4 finding(s))

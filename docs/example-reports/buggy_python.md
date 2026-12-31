# Code review: buggy_python

Generated: 2026-12-31T09:11:34.486098+00:00

## Overview

buggy_python: 1 Python file(s), 377 source bytes.

Offline deterministic evaluation; LLM review was not invoked. Expected rules detected: 4/4. Evidence accepted: 4/4.

## Finding summary

- **Critical:** 0
- **High:** 1
- **Medium:** 2
- **Low:** 1
- **Informational:** 0

## Findings

### High

#### Bug

##### F821: Undefined name `user_name`

**Location:** `src/buggy.py:12-12`
**Confidence:** 88% ? **Status:** verified
**Human approval:** Not approved

Undefined name `user_name`

**Why it matters:** Static analysis detected a Python lint issue that may indicate a defect or reduce maintainability.

**Evidence:**

```python
12:     return "Hello, " + user_name
```

**Suggested fix:** Apply the Ruff diagnostic and review the surrounding code for unintended behavior.

### Medium

#### Bug

##### Mutable default argument in cached_names

**Location:** `src/buggy.py:3-3`
**Confidence:** 92% ? **Status:** verified
**Human approval:** Not approved

Function 'cached_names' uses a list, dict, or set as a default argument.

**Why it matters:** Python creates default objects once, so mutations can leak between calls.

**Evidence:**

```python
3: def cached_names(names=[]):
```

**Suggested fix:** Use None as the default and create a new mutable object inside the function.

#### Code quality

##### Bare except clause

**Location:** `src/buggy.py:7-8`
**Confidence:** 90% ? **Status:** verified
**Human approval:** Not approved

This handler catches every exception, including process-control exceptions.

**Why it matters:** Unexpected failures can be hidden and interrupts such as KeyboardInterrupt may be swallowed.

**Evidence:**

```python
7:     except:
8:         return []
```

**Suggested fix:** Catch the narrow exception types expected at this point and handle or re-raise them explicitly.

### Low

#### Code quality

##### E722: Do not use bare `except`

**Location:** `src/buggy.py:7-7`
**Confidence:** 78% ? **Status:** verified
**Human approval:** Not approved

Do not use bare `except`

**Why it matters:** Static analysis detected a Python lint issue that may indicate a defect or reduce maintainability.

**Evidence:**

```python
7:     except:
```

**Suggested fix:** Apply the Ruff diagnostic and review the surrounding code for unintended behavior.


## Static analysis coverage

- **ast:** completed (2 finding(s))
- **ruff:** completed (2 finding(s))
- **bandit:** completed (0 finding(s))

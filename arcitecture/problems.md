# TestSense – Engineering Challenges & Solutions

This document captures the real-world problems encountered while building **TestSense** and how they were resolved. It reflects practical backend and systems engineering decisions made during development.

---

## 1. Webhook Not Receiving Events

### Problem

After setting up the FastAPI server, no webhook events were received when pushing code.

### Root Cause

* GitHub App was not installed on the repository
* Or webhook URL was incorrect (ngrok URL mismatch)

### Solution

* Installed GitHub App on the target repository
* Updated webhook URL with correct ngrok endpoint (`/webhook`)
* Verified using GitHub “Deliveries” tab and ngrok dashboard

---

## 2. ngrok Connection Errors

### Problem

ngrok failed with errors like:

```
failed to fetch CRL / reconnecting
```

### Root Cause

* Network restrictions (college WiFi / firewall)

### Solution

* Switched to mobile hotspot
* Ensured ngrok auth token was configured
* Restarted ngrok cleanly

---

## 3. Webhook Deliveries Failing (500 Error)

### Problem

GitHub showed failed webhook deliveries with:

```
500 Internal Server Error
```

### Root Cause

* Backend code crashed due to unhandled exceptions
* Missing files (e.g., `coverage.xml`)
* Unsafe parsing logic

### Solution

* Wrapped webhook logic in try-catch
* Added defensive checks (`if not diff`, file existence checks)
* Logged errors explicitly for debugging

---

## 4. Coverage File Not Found

### Problem

```
FileNotFoundError: coverage.xml
```

### Root Cause

* Backend attempted to read `coverage.xml` locally
* Coverage file actually belongs to the repository being tested

### Solution

* Removed dependency on local `coverage.xml`
* Introduced **mock coverage data** for MVP:

```python
coverage_data = {"test.txt": [1]}
```

* Planned future integration via CI artifacts

---

## 5. No Tests in Repository

### Problem

Running pytest produced:

```
collected 0 items
No data was collected
```

### Root Cause

* Repository had no test cases

### Solution

* Recognized this as a valid real-world scenario
* Defined behavior:

  * Do NOT block PRs
  * Only WARN when no coverage exists

---

## 6. Incorrect Assumption About Coverage Flow

### Problem

Assumed:

```
Backend can directly access repo coverage.xml
```

### Reality

* Backend and repository are separate systems

### Solution

Redesigned architecture:

```
Repo → CI → coverage.xml → artifact → backend fetches
```

For MVP:

* Simulated coverage instead of integrating CI

---

## 7. Diff Parsing Complexity

### Problem

Git diff includes:

* Binary files
* Deleted files
* Non-code files

Example:

```
Binary files differ
```

### Root Cause

* Parser assumed all diffs are text-based

### Solution

* Ignored binary lines
* Built a simple but robust line-based parser
* Focused only on `+` lines for added content

---

## 8. Noise from Non-Code Files

### Problem

Diff included irrelevant files:

* `.gitignore`
* `.coverage`

### Root Cause

* All files were treated equally

### Solution

Implemented filtering:

```python
VALID_EXTENSIONS = [".py", ".txt"]
```

Only processed relevant files.

---

## 9. Filename Mismatch Issues

### Problem

Coverage did not match changed files:

```
tesst.txt vs test.txt
```

### Root Cause

* Typo in filename

### Solution

* Enforced exact filename matching
* Cleaned repository
* Highlighted importance of consistency

---

## 10. Git Push vs Pull Request Confusion

### Problem

Pushing code did not trigger expected behavior.

### Root Cause

* Confusion between:

  * `git push` (updates branch)
  * Pull Request events (trigger webhooks)

### Solution

Clarified flow:

* PR must exist
* Push must be on PR branch
* Events triggered: `pull_request.synchronize`

---

## 11. Over-Reliance on Real Data Early

### Problem

Tried integrating real coverage too early.

### Root Cause

* Skipped incremental development approach

### Solution

Adopted staged development:

1. Webhook
2. Diff parsing
3. Mock coverage
4. Logic validation
5. Real integration later

---

## 12. Lack of Defensive Backend Design

### Problem

Single failure caused full system crash.

### Solution

* Added safe checks:

  * Null checks
  * File existence checks
  * Exception handling

---

## 🧠 Key Engineering Learnings

* Always separate **system logic** from **external dependencies**
* Build with **mock data first**, integrate later
* Handle **edge cases early** (no tests, binary files, etc.)
* Focus on **signal over noise** (filter irrelevant files)
* Never assume external data exists or is valid
* Design systems to **fail safely, not crash**

---

## 🚀 Final Outcome

The system evolved from:

❌ Basic webhook logger
→
✅ Diff-aware analysis engine with coverage comparison

---

## 📌 Next Steps

* Implement diff coverage percentage
* Build decision engine (ALLOW / WARN / BLOCK)
* Integrate real CI coverage artifacts
* Add GitHub status checks

---
# 🧪 TestSense – Engineering Challenges & Solutions

This document captures the key technical problems encountered while building **TestSense**, a GitHub App for enforcing **diff-based test coverage**, along with the solutions implemented.

---

## 🚀 Overview

TestSense evaluates pull requests by:

* Extracting changed lines from PR diffs
* Comparing them with test coverage data (`coverage.xml`)
* Computing **diff coverage**
* Making decisions: **ALLOW / WARN / BLOCK**
* Posting GitHub status checks and PR comments

---

# ⚠️ Problems & Solutions

---

## 1. ❌ GitHub Status Check – 401 Bad Credentials

### Problem

GitHub API returned:

```
401 Bad credentials
```

### Root Cause

* Token was truncated (length ~13 instead of ~40)
* Incorrect token type or missing permissions

### Solution

* Regenerated **Personal Access Token (classic)**
* Enabled scopes:

  * `repo`
  * `repo:status`
* Verified token length and format

---

## 2. ❌ Token Not Loading from Environment

### Problem

Token appeared masked or not loaded correctly.

### Root Cause

* `.env` not loaded properly
* Formatting issues (extra spaces/newlines)

### Solution

* Used `os.getenv("GITHUB_TOKEN")`
* Added debug:

  ```python
  print(len(token))
  ```
* Used:

  ```python
  token.strip()
  ```

---

## 3. ❌ Decision Logic Overwritten

### Problem

Correct decision logic was ignored.

### Root Cause

Decision was computed twice:

```python
decision = make_decision(...)
# overwritten later again
```

### Solution

* Ensured decision is computed **only once**
* Used proper conditional branching

---

## 4. ❌ Path Mismatch Between Diff and Coverage

### Problem

Coverage always showed `0%` despite valid coverage.

### Root Cause

Mismatch:

```
Diff → project/app/math_utils.py
Coverage → math_utils.py
```

### Solution

Normalized paths using:

```python
os.path.basename(filename)
```

---

## 5. ❌ Line Number Type Mismatch

### Problem

Covered lines not detected correctly.

### Root Cause

Line numbers stored as strings:

```
"5" vs 5
```

### Solution

Converted to integers:

```python
line_number = int(line.get("number"))
```

---

## 6. ❌ Coverage vs Diff Data Mismatch

### Problem

Correct lines were still marked uncovered.

### Root Cause

Coverage data was outdated relative to PR changes.

### Solution

Ensured correct workflow:

```
1. Modify code
2. Run tests → generate coverage.xml
3. Copy coverage.xml
4. Trigger PR
```

---

## 7. ❌ Incorrect File Filtering

### Problem

Non-relevant files affected coverage:

* tests
* requirements.txt
* config files

### Solution

Filtered only source files:

```python
if "test_" in filename or "tests" in file:
    continue
```

---

## 8. ❌ PR Comment Spam

### Problem

Each PR update created a new comment.

### Solution

* Introduced marker:

  ```html
  <!-- TESTSENSE_COMMENT -->
  ```
* Fetched existing comments
* Updated instead of creating new ones

---

## 9. ❌ GitHub Diff vs Coverage Filename Misalignment

### Problem

Even after basename normalization, mismatches occurred.

### Root Cause

Hidden whitespace / formatting issues.

### Solution

Used:

```python
filename = os.path.basename(filename).strip()
```

---

## 10. ❌ Misleading Coverage for Non-Code Changes

### Problem

Docs-only changes showed `100% coverage`.

### Solution

Introduced:

```
No relevant files changed
```

Handled as a special case.

---

## 11. ❌ Treating Test Files as Production Code

### Problem

Test files were included in coverage evaluation.

### Solution

Ignored:

* `tests/`
* `test_*.py`

---

## 12. ❌ Partial Coverage Not Reflected Correctly

### Problem

System returned `0%` instead of partial coverage.

### Root Cause

Mismatch in coverage lookup logic.

### Solution

Ensured:

```python
if line in covered_lines:
    covered += 1
```

---

## 13. ❌ Manual Coverage Integration Limitation

### Problem

Backend couldn't access `coverage.xml` from test repo.

### Solution (Temporary)

Manual workflow:

```
Test repo → generate coverage.xml → copy → backend
```

### Future Plan

* CI integration (GitHub Actions)
* Artifact/API-based retrieval

---

# 🧠 Key Learnings

---

## 1. Data Consistency is Critical

Coverage must match the exact commit being evaluated.

---

## 2. Path Normalization is Non-Trivial

Different systems represent file paths differently.

---

## 3. Diff-Based Coverage is Harder Than It Looks

Requires precise:

* line tracking
* file matching
* filtering

---

## 4. Developer Experience Matters

* PR comments must be clear
* Avoid spam
* Provide actionable feedback

---

## 5. Real Systems Require Robust Edge Handling

* deleted lines
* multi-hunk diffs
* renamed files

---

# 🚀 Current Status

TestSense now supports:

* ✅ Diff parsing
* ✅ Real coverage integration
* ✅ Accurate line-level comparison
* ✅ Decision engine
* ✅ GitHub status checks
* ✅ PR comments (update-based)

---

# 🔜 Next Steps

* CI-based coverage ingestion
* Risk engine (intelligence layer)
* Edge case handling (diff accuracy)
* Multi-language support

---

# 🔥 Conclusion

Building TestSense revealed that **diff-based coverage enforcement** is not just about parsing data—it requires careful handling of:

* file systems
* API behavior
* data synchronization
* developer workflows

This project evolved from a simple MVP into a **production-grade backend system design problem**.
# 🧪 TestSense – Problems Faced & Solutions

This document captures the key engineering challenges encountered while building **TestSense**, along with how each was debugged and resolved.

---

# 🚧 1. Diff Coverage Always Showing 0

## ❌ Problem

Even when coverage existed, system showed:

```text
Covered: 0
```

## 🔍 Root Cause

* Coverage data was mocked:

```python
coverage_data = {"test.txt": [1]}
```

* Real `coverage.xml` was not being used

## ✅ Solution

* Integrated actual parser:

```python
coverage_data = parse_coverage_xml("coverage.xml")
```

---

# 🚧 2. Filename Mismatch Between Diff & Coverage

## ❌ Problem

* Diff: `project/app/math_utils.py`
* Coverage: `math_utils.py`
* Lookup failed → coverage not found

## 🔍 Root Cause

Different path formats between:

* Git diff
* coverage.xml

## ✅ Solution

* Introduced path normalization:

```python
def normalize_path(path):
    return path.replace("\\", "/").split("/")[-1].strip()
```

* Applied everywhere (diff + coverage)

---

# 🚧 3. String vs Integer Line Mismatch

## ❌ Problem

Intersection returned empty even when lines matched

## 🔍 Root Cause

```python
changed_lines = [1,2]
covered_lines = ["1","2"]  # strings
```

## ✅ Solution

```python
set(map(int, lines))
```

---

# 🚧 4. Incorrect Coverage Calculation (Non-Executable Lines)

## ❌ Problem

Coverage % was lower than expected

## 🔍 Root Cause

* Counting all changed lines
* Including comments / blank lines
* Lines not present in coverage.xml

## ✅ Solution

* Introduced **measurable lines only** logic:

```python
measurable_changed = changed_set & all_lines
```

---

# 🚧 5. Missing Coverage Lines Treated as Uncovered

## ❌ Problem

Lines not present in XML were marked as uncovered

## 🔍 Root Cause

Only `covered_lines` stored, not full line set

## ✅ Solution

* Store both:

```python
{
  "covered": [...],
  "all": [...]
}
```

* Filter:

```python
measurable_changed = changed_set & all_lines
```

---

# 🚧 6. Data Structure Mismatch Crash

## ❌ Problem

```text
list indices must be integers or slices, not str
```

## 🔍 Root Cause

Coverage changed from:

```python
[file: [lines]]
```

to:

```python
[file: {"covered": [...], "all": [...]}]
```

But usage not updated everywhere

## ✅ Solution

* Updated all access points:

```python
file_cov["covered"]
file_cov["all"]
```

---

# 🚧 7. Rename Files Breaking Coverage

## ❌ Problem

Renamed files showed 0% coverage

## 🔍 Root Cause

Coverage still referenced old filename

## ✅ Solution

* Added fallback:

```python
if file not in coverage:
    file_cov = coverage_data.get(old_file)
```

---

# 🚧 8. Rename-Only PRs Causing Crashes

## ❌ Problem

Diff contained:

```diff
rename from a.py
rename to b.py
```

No hunks → parser failed

## 🔍 Root Cause

Parser expected `@@` hunks always

## ✅ Solution

* Skip rename-only files:

```python
if not data["lines"]:
    ignore
```

---

# 🚧 9. Mixed PR (Rename + Changes) Breaking System

## ❌ Problem

* Some files had hunks
* Some were rename-only
* System crashed or misbehaved

## 🔍 Root Cause

Logic applied at PR level instead of file level

## ✅ Solution

* Process files individually
* Remove empty-change files after parsing

---

# 🚧 10. Multi-Hunk Line Drift

## ❌ Problem

Incorrect line numbers when multiple hunks present

## 🔍 Root Cause

* Line counter not reset per hunk
* Continuous counting across hunks

## ✅ Solution

* Reset per hunk:

```python
if line.startswith("@@"):
    current_line = start_line
```

---

# 🚧 11. Incorrect Handling of Diff Line Types

## ❌ Problem

Extra incorrect line numbers appearing

## 🔍 Root Cause

All lines treated as context:

```python
else:
    current_line += 1
```

## ✅ Solution

Explicit handling:

```python
if line.startswith("+"):
elif line.startswith("-"):
elif line.startswith(" "):
```

---

# 🚧 12. Parser State Leakage Between Files

## ❌ Problem

Lines from one file affected another

## 🔍 Root Cause

State not reset on new file diff

## ✅ Solution

```python
if line.startswith("diff --git"):
    reset state
```

---

# 🚧 13. Duplicate Line Entries

## ❌ Problem

Same line counted multiple times

## 🔍 Root Cause

Appending without deduplication

## ✅ Solution

```python
set(lines)
```

---

# 🚧 14. Misleading Coverage Metrics

## ❌ Problem

Reported:

```text
Changed: 5
But evaluated: 4
```

## 🔍 Root Cause

Using `changed_set` instead of `measurable_changed`

## ✅ Solution

```python
"changed": len(measurable_changed)
```

---

# 🚧 15. Rename Fallback Not Triggering

## ❌ Problem

Fallback logic never executed

## 🔍 Root Cause

Default value masked condition:

```python
coverage_data.get(file, default)
```

## ✅ Solution

```python
file_cov = coverage_data.get(file)
if file_cov is None:
    fallback
```

---

# 🧠 Key Learnings

* Diff parsing is **stateful and fragile**
* Always normalize inputs (paths, types)
* Never assume coverage data completeness
* File-level logic > PR-level logic
* Handle edge cases:

  * rename-only
  * multi-hunk
  * missing coverage
* Always separate:

  * measurable vs non-measurable lines

---

# 🚀 Current System Strength

* Accurate diff parsing (multi-hunk safe)
* Correct coverage calculation
* Reliable GitHub integration
* Edge-case resilient pipeline

---

# 🎯 Next Challenges

* CI integration (coverage artifact fetch)
* Confidence system
* Risk scoring engine
* Persistence (SQLite)

---

# 📌 Summary

TestSense evolved from a simple diff-check tool into a **production-grade diff coverage engine** by systematically identifying and fixing edge cases in:

* parsing
* data consistency
* coverage logic
* real-world Git behavior

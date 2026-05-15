# TestSense Architecture

## 1. System Overview

TestSense is a GitHub App that analyzes pull requests for Python repositories and enforces merge gating based on patch-level test coverage and basic risk signals. For each PR update, it extracts changed lines from the base-to-head diff, maps those lines to line-level coverage data, computes diff coverage, applies risk scoring, and publishes a deterministic decision (ALLOW, WARN, BLOCK) through GitHub status checks and a single updatable PR comment. The system is PR-centric, uses diff coverage instead of function-level mapping, and defaults to non-blocking behavior when confidence is low.

## 2. High-Level Flow (End-to-End)

1. A pull request is opened, synchronized, or reopened.
2. GitHub sends a webhook to TestSense.
3. TestSense fetches PR metadata and base..head diff.
4. TestSense extracts changed files and changed line numbers from the patch.
5. TestSense retrieves coverage data (CI artifact first, fallback sources if needed).
6. TestSense computes diff coverage for changed lines only.
7. TestSense computes risk level for changed files.
8. TestSense runs decision logic and confidence checks.
9. TestSense posts or updates a single PR comment with summary and rationale.
10. TestSense sets a required status/check result (success, neutral, failure).

## 3. Diff Coverage Strategy (Critical)

### 3.1 Inputs

- Git diff from base commit to head commit for the PR
- Line-level coverage data (coverage XML or JSON)

### 3.2 Process

1. Parse each file patch hunk.
2. Build a set of added/modified target line numbers per file in head revision.
3. Load coverage entries by file path and executed line numbers.
4. For each changed line:
- If line is executable and covered, count as covered.
- If line is executable and not covered, count as uncovered.
- If line is non-executable (comment/blank), ignore from denominator.
5. Compute per-file and aggregate metrics:
- covered_lines
- uncovered_lines
- diff_coverage_percent = covered_lines / (covered_lines + uncovered_lines)

### 3.3 Output

Example:

- File: `payments.py`
- Changed lines: `40-55`
- Covered: `6`
- Uncovered: `10`
- Diff coverage: `37%`

Expected machine output shape:

```json
{
  "file": "payments.py",
  "changed_lines": [40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55],
  "covered_lines": 6,
  "uncovered_lines": 10,
  "diff_coverage_percent": 37.5
}
```

### 3.4 Why This Is Chosen

- Function-level mapping is fragile with decorators, dynamic dispatch, monkey patching, and generated code.
- Diff coverage works directly on changed lines and does not depend on AST-to-test linkage assumptions.
- CI tools already produce line-level coverage; this aligns with existing pipelines.
- Easier to validate and debug because line numbers map directly to patch hunks.

## 4. Coverage Data Sources

Priority order:

1. GitHub Actions artifacts (preferred)
2. Coverage XML/JSON files already present in workspace checkout
3. Fallback: run `pytest` with coverage in isolated local execution

### 4.1 GitHub Actions Artifacts

Process:

1. Query workflow runs for PR head SHA.
2. Select latest successful run for test workflow.
3. Download artifact archive containing coverage output (for example `coverage.xml` or `coverage.json`).
4. Extract artifact in temp directory.
5. Parse and cache by commit SHA.

### 4.2 Coverage XML Parsing

Use `coverage.py` XML format (`coverage.xml`):

1. Parse `<class filename="...">` blocks.
2. Read `<line number="N" hits="H">` entries.
3. Treat `hits > 0` as covered.
4. Normalize file paths to repository-relative paths for reliable matching.

### 4.3 Fallback Local Run

Only if artifact and checked-in coverage files are unavailable:

1. Checkout PR head in isolated workspace.
2. Run `pytest --cov --cov-report=xml` with timeout and resource limits.
3. Parse generated `coverage.xml`.
4. Mark reliability as MEDIUM, never HIGH.

## 5. Risk Scoring (Simplified for MVP)

Signals used in MVP only:

1. Cyclomatic complexity (`radon`)
2. File path sensitivity
3. External dependency detection

### 5.1 Cyclomatic Complexity

- Run `radon cc` for changed Python files.
- Use max complexity in changed regions as file risk driver.
- Suggested buckets:
- Low: 1-5
- Medium: 6-10
- High: 11+

### 5.2 File Path Sensitivity

Elevate risk when file path matches sensitive domains such as:

- `payments/`
- `auth/`
- `billing/`
- `security/`
- `core/`

### 5.3 External Dependency Detection

Scan changed lines for direct calls/imports tied to:

- Database writes/transactions
- External HTTP/API clients
- Queue publish/consume operations

If present, increase risk one level (up to CRITICAL).

### 5.4 Explicitly Excluded in MVP

- Call graph analysis (post-MVP)
- Historical defect/churn signals (post-MVP)

## 6. Decision Engine

Blocking condition must satisfy all of:

- Risk is HIGH or CRITICAL
- Diff coverage is below threshold (default `60%`)
- Confidence is HIGH

Decision matrix:

1. If risk HIGH/CRITICAL, diff coverage < 60, confidence HIGH -> BLOCK
2. If risk HIGH/CRITICAL, diff coverage < 60, confidence MEDIUM -> WARN
3. If risk HIGH/CRITICAL, diff coverage < 60, confidence LOW -> WARN
4. If risk HIGH/CRITICAL, diff coverage >= 60 -> ALLOW
5. If risk LOW/MEDIUM and diff coverage < 60 -> WARN
6. Otherwise -> ALLOW

Override rule:

- Manual override can bypass BLOCK only with required reason and approved reviewer.

## 7. Confidence System (Practical)

Confidence is categorical, not numeric.

### 7.1 Coverage Reliability

- HIGH: coverage from successful CI artifact for exact head SHA
- MEDIUM: coverage from local isolated fallback run
- LOW: missing, partial, stale, or mismatched coverage

### 7.2 Diff Parsing Reliability

- HIGH: patch parsed cleanly for all changed files
- MEDIUM: partial parse (some files unsupported or truncated)
- LOW: parse failure for key files

### 7.3 Final Confidence

- HIGH only if both coverage reliability and diff parsing reliability are HIGH
- MEDIUM if one is MEDIUM and none are LOW
- LOW if any core signal is LOW

Policy:

- BLOCK is allowed only when final confidence is HIGH.
- MEDIUM or LOW confidence cannot produce hard block.

## 8. Failure Handling (Important)

Rule: never hard-block when the system is uncertain.

### 8.1 Coverage Not Available

- Set decision to WARN.
- Set status check to neutral.
- Comment explains missing coverage source and next action.

### 8.2 CI Failed

- If no valid coverage artifact from head SHA, treat as low confidence.
- Do not BLOCK based on incomplete evidence.
- Return WARN with remediation instructions.

### 8.3 LLM Fails

- LLM is optional.
- Continue full decision flow without test suggestions.
- Log failure and emit WARN/ALLOW/BLOCK based only on deterministic signals.

### 8.4 GitHub API Fails

- Retry with bounded exponential backoff.
- If status/comment update fails after retries, persist pending action in DB for background retry.
- Do not silently drop decisions.

## 9. GitHub Integration

### 9.1 Webhooks

Use:

- `pull_request` (opened, synchronize, reopened, ready_for_review)
- `check_suite` / `check_run` (optional trigger to re-ingest coverage artifact when CI finishes)

### 9.2 Status Checks

Publish a required check named `testsense/risk-gate`:

- `success` -> ALLOW
- `neutral` -> WARN
- `failure` -> BLOCK

Include concise summary and link to detailed PR comment.

### 9.3 PR Comments

- Create one managed comment per PR (marker tag like `<!-- testsense:report -->`).
- On re-analysis, update same comment instead of posting a new one.
- Comment must include:
- Diff coverage summary
- Risk level summary
- Decision and confidence level
- Reason for warnings or block
- Override instruction when blocked

## 10. Minimal Data Model (SQLite)

Keep schema minimal and audit-friendly.

### 10.1 `pr_analysis`

- `id` INTEGER PRIMARY KEY
- `repo` TEXT NOT NULL
- `pr_number` INTEGER NOT NULL
- `head_sha` TEXT NOT NULL
- `base_sha` TEXT NOT NULL
- `diff_coverage_percent` REAL
- `risk_level` TEXT NOT NULL
- `confidence_level` TEXT NOT NULL
- `coverage_source` TEXT NOT NULL
- `created_at` DATETIME NOT NULL

### 10.2 `decisions`

- `id` INTEGER PRIMARY KEY
- `analysis_id` INTEGER NOT NULL
- `decision` TEXT NOT NULL  -- ALLOW/WARN/BLOCK
- `reason` TEXT NOT NULL
- `status_check_state` TEXT NOT NULL  -- success/neutral/failure
- `comment_id` INTEGER
- `created_at` DATETIME NOT NULL

### 10.3 `overrides`

- `id` INTEGER PRIMARY KEY
- `analysis_id` INTEGER NOT NULL
- `requested_by` TEXT NOT NULL
- `approved_by` TEXT NOT NULL
- `reason` TEXT NOT NULL
- `created_at` DATETIME NOT NULL

## 11. Performance Considerations

- Do not rerun `pytest` if CI artifact exists for same head SHA.
- Cache parsed coverage per commit SHA.
- Analyze changed files only; ignore untouched files.
- Short-circuit risk tooling for non-Python files.
- Set hard timeouts for artifact download, coverage parse, and fallback test execution.

## 12. Security Considerations

- Validate webhook signatures (`X-Hub-Signature-256`) before processing.
- Sanitize and normalize all repository paths from diff and coverage files.
- Do not execute repository code directly on host environment.
- Run fallback `pytest` in isolated execution (container or sandboxed worker).
- Use least-privilege GitHub App permissions.
- Store GitHub private key and tokens in secret manager, never in repo.

## 13. MVP Scope (Strict)

Included:

- Python-only support
- PR-based diff parsing
- Diff coverage computation
- Basic risk scoring (complexity, path sensitivity, external dependencies)
- Deterministic decision engine with confidence gating
- Merge blocking via required status check
- Single updatable PR comment

Explicitly excluded:

- Multi-language support
- Dashboards/analytics UI
- Advanced ML or model-based risk scoring
- Call graph and historical risk signals
- Automatic code/test commits

## 14. Implementation Order (Day-by-Day)

### Day 1-2: GitHub App + Webhook

Output:

- GitHub App registered and installed on test repo
- Webhook endpoint receives `pull_request` events
- Signature verification implemented

Testable milestone:

- Open test PR and verify event ingestion plus persisted PR metadata

### Day 3: Diff Parser

Output:

- Robust parser for unified diff hunks
- Per-file changed line extraction (head line numbers)

Testable milestone:

- Unit tests for added/modified line extraction across multiple hunk patterns

### Day 4: Coverage Ingestion

Output:

- Artifact fetch from GitHub Actions for head SHA
- Coverage XML parser with path normalization
- Source fallback order implemented

Testable milestone:

- Given artifact and given local file, parser returns consistent line-hit map

### Day 5: Diff Coverage Calculation

Output:

- Per-file and aggregate diff coverage computation
- Non-executable line exclusion logic

Testable milestone:

- Known fixture PR produces expected covered/uncovered counts and percentage

### Day 6: Risk Scoring

Output:

- Radon complexity integration
- Path sensitivity and external dependency heuristics
- Final risk bucket LOW/MEDIUM/HIGH/CRITICAL

Testable milestone:

- Fixture files map to expected risk levels

### Day 7: Decision Engine

Output:

- Decision matrix (ALLOW/WARN/BLOCK)
- Confidence classification (HIGH/MEDIUM/LOW)
- "Never hard-block on uncertainty" safeguards

Testable milestone:

- Table-driven tests for all decision combinations

### Day 8: PR Comments

Output:

- Managed PR comment create/update logic
- Stable markdown template with decision summary

Testable milestone:

- Re-push to same PR updates existing comment without duplication

### Day 9: Status Checks

Output:

- Required check integration (`testsense/risk-gate`)
- State mapping to success/neutral/failure

Testable milestone:

- BLOCK decision prevents merge when branch protection requires check

### Day 10: Polish + Testing

Output:

- Retry/backoff for API failures
- SQLite persistence completion
- Integration test suite and runbook

Testable milestone:

- End-to-end run on sample repo validates all core flows and failure fallbacks

# TestSense — GitHub App for High-Risk Code Detection & Test Gating

> **Build period:** April 16 – April 26, 2025 (10 days)  
> **Ship:** Deployed GitHub App with real repo testing by April 27  
> **Status:** MVP phase — enforces merge gating for risky, insufficiently exercised PR changes

---

## One-Line Pitch

**"GitHub App that analyzes changed lines in pull requests, computes diff coverage, and blocks high-risk changes when those lines are not exercised by tests."**

TestSense ensures that every code change is actually exercised by tests before it is merged.

---

## Problem Statement

### The Real Pain

Production bugs ship when risky changes are merged without tests executing the changed code.

**Real scenarios:**

1. **Payment bug:** A PR modifies fee calculation lines in `payments.py`. Existing test suite passes, but changed lines were never executed. Double-charge incident occurs in production.
2. **Auth bypass:** A PR updates token validation lines in `auth/middleware.py`. CI is green, but no test exercised the new conditional branch.
3. **Silent data loss:** A PR changes a database write path. Tests run, but updated lines in the transaction block were not covered.
4. **API regression:** A PR alters edge-case response lines in a shared endpoint. Downstream services fail because changed behavior was never exercised in tests.

### Why Current Tools Fail

- **Branch protection:** Usually checks that tests ran, not whether changed lines were exercised.
- **Repository coverage percentage:** High total coverage can hide uncovered changed lines.
- **Manual review:** Reviewers often cannot verify execution coverage of exact diff lines.
- **Generic test generation tools:** Optimize for volume, not for proving changed code execution.

### The Core Problem

Most teams cannot answer this during review: **"Were the changed lines in this PR executed by tests?"**

---

## Target Users (Narrow ICP)

### Primary: Backend Engineering Leads at Growth-Stage Startups

- **Company size:** 5–30 engineers
- **Workflow:** GitHub pull requests and CI
- **Metrics they care about:** production reliability, incident rate, safe merge velocity
- **Buying signal:** Recent incident caused by untested or under-tested PR changes

### Secondary: Risk-Sensitive Teams

- **Financial systems** (payments, billing)
- **Authentication and access control systems**
- **Data integrity-critical systems**

### Where They Work

- GitHub PR workflow
- CI/CD pipelines with coverage outputs
- On-call operational environments

### Why They Care

1. Risky changed code can pass CI without being exercised.
2. They need reliable merge gates, not another report.
3. They need low false positives to avoid developer friction.

---

## Core Solution

### What TestSense Does

TestSense is a merge gatekeeper based on **diff coverage** and **risk scoring**.

#### Step-by-Step Flow

1. **PR opened/updated** → GitHub webhook fires
2. **Extract changed lines** from PR diff (base → head)
3. **Retrieve coverage artifacts** (CI artifacts preferred; fallback sources if needed)
4. **Compute diff coverage** for changed lines only
5. **Apply risk scoring** on changed files
6. **Apply confidence levels** based on coverage reliability and diff parsing reliability
7. **Decision:**
   - HIGH/CRITICAL risk + low diff coverage + HIGH confidence → BLOCK
   - Otherwise → WARN or ALLOW
8. **Post or update PR comment** with risk summary, diff coverage, confidence levels, and actions
9. **Set required status check** (`success`, `neutral`, `failure`)

#### Key Principle

Reliability over completeness. The system must not hard-block on uncertain data.

---

## Change Impact Analysis

For MVP, change impact is inferred from changed file paths and direct external dependency usage in changed lines.

### Impact Signals (MVP)

1. **Sensitive file paths** — `payments/`, `auth/`, `billing/`, `security/`, `core/`
2. **External dependency usage** — DB writes, external HTTP/API calls, queue operations
3. **Diff concentration** — multiple high-risk changed lines in one patch

### Example Output

```
File: payments/processor.py
Changed lines: 40-55
Risk indicators:
  - Sensitive path: payments/
  - External dependency: payment API call changed
Impact summary:
  - Affects payment processing behavior
  - Likely used in checkout flow
  - Potential blast radius: HIGH
```

### Post-MVP Enhancement

- Call graph-based blast radius analysis
- Cross-module dependency tracing
- Historical defect/churn weighting

---

## System Architecture

### Components

```
┌─────────────────────────────────────────────────────────────┐
│                      GitHub Platform                        │
│      (pull_request, check_suite/check_run events)           │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
         ┌────────────────────────────────┐
         │ GitHub App (Webhook Listener)  │
         │ - Validate signature            │
         │ - Route PR events               │
         └────────────────┬────────────────┘
                         │
                         ▼
         ┌────────────────────────────────┐
         │ FastAPI Backend Service        │
         │ (Analyze PR + decide gate)     │
         └────────────────┬───────────────┘
                          │
      ┌───────────────────┼───────────────────┐
      │                   │                   │
      ▼                   ▼                   ▼
┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│ Diff Analyzer│   │ Coverage     │   │ Risk Engine  │
│ (changed     │   │ Ingestion    │   │              │
│  lines)      │   │ (artifacts)  │   │              │
└──────┬───────┘   └──────┬───────┘   └──────┬───────┘
       │                  │                  │
       └──────────────┬───┴──────────────────┘
                      ▼
         ┌────────────────────────────────┐
         │ Diff Coverage Engine           │
         │ + Confidence Evaluator         │
         └────────────────┬───────────────┘
                          ▼
         ┌────────────────────────────────┐
         │ Decision Engine                │
         │ (ALLOW / WARN / BLOCK)         │
         └────────────────┬───────────────┘
                          │
          ┌───────────────┼────────────────┐
          ▼               ▼                ▼
   ┌────────────┐  ┌──────────────┐  ┌──────────────┐
   │ PR Comment │  │ Status Check │  │ Optional LLM │
   │ Engine     │  │ Publisher    │  │ Suggestions  │
   └────────────┘  └──────────────┘  └──────────────┘
                          │
                          ▼
                 ┌────────────────────┐
                 │ SQLite Results DB  │
                 └────────────────────┘
```

### Component Details

| Component | Responsibility | Input | Output |
|---|---|---|---|
| **Diff Analyzer** | Extract changed lines from PR diff | PR API response (base..head) | Changed lines per file |
| **Coverage Ingestion** | Retrieve coverage artifacts with fallback order | CI artifacts / coverage files / local run | Line-level coverage map |
| **Diff Coverage Engine** | Compute diff coverage for changed lines | Changed lines + coverage map | covered_lines, uncovered_lines, diff coverage |
| **Risk Engine** | Score changed files using MVP risk signals | Changed files + source snippets | Risk level (LOW/MEDIUM/HIGH/CRITICAL) |
| **Confidence Evaluator** | Classify confidence levels | Coverage source reliability + diff parsing status | HIGH / MEDIUM / LOW |
| **Decision Engine** | Apply merge gating rules | Risk + diff coverage + confidence levels | ALLOW / WARN / BLOCK |
| **PR Comment Engine** | Create or update a single managed PR comment | Analysis outputs | PR comment |
| **Status Check Publisher** | Set required check result | Decision | success / neutral / failure |
| **Optional LLM Suggestions** | Suggest test scenarios or minimal test cases | Changed lines context + risk summary | Optional test suggestions |
| **SQLite DB** | Store analyses, decisions, overrides | All outputs | Auditable records |

---

## PR Workflow (User Experience)

### Happy Path: Low-Risk Patch with Acceptable Diff Coverage

```
Developer pushes PR:
├─ Changes utility code (LOW risk)
├─ Diff coverage for changed lines is acceptable
├─ App analyzes → decision: ALLOW
├─ Posts/updates comment with summary
├─ Status check = success
└─ Merge is available
```

### Critical Path: High-Risk Patch with Low Diff Coverage

```
Developer pushes PR:
├─ Changes lines in payments/processor.py
├─ Diff coverage for changed lines is 37%
├─ App analyzes:
│  ├─ Risk: CRITICAL
│  ├─ Confidence level: HIGH
│  └─ Decision: BLOCK
├─ Posts/updates PR comment with remediation
├─ Status check = failure (required check)
└─ Developer adds tests that execute changed lines, then pushes update
```

### Baseline Safety Rule (No Tests Case)

If repository baseline coverage is very low (for example, below 10%):

- Do not BLOCK merges based on diff coverage.
- Return WARN with guidance to establish baseline tests first.
- Keep confidence level visible to avoid false certainty.

### Example PR Comment

```
TESTSENSE MERGE GATE — ANALYSIS COMPLETE

Risk Summary
------------------------------------------------------------
This PR changes high-risk lines in payment processing. Current diff coverage is low for the changed lines, so the merge gate is blocking until tests execute this patch.

Coverage Source: GitHub Actions artifact (head SHA)
Confidence Level: HIGH

Patch Coverage Summary
------------------------------------------------------------
| File                  | Changed Lines | Covered | Uncovered | Diff Coverage | Risk     |
|-----------------------|---------------|---------|-----------|---------------|----------|
| payments/processor.py | 40-55         | 6       | 10        | 37%           | CRITICAL |
| payments/utils.py     | 12-18         | 5       | 1         | 83%           | MEDIUM   |

Merge Status: BLOCKED

Reason:
- High-risk change with diff coverage below threshold (60%)
- Confidence level is HIGH

What to do:
1. Add or update tests so changed lines are exercised.
2. Push commit; analysis runs again.
3. Merge after status is success or neutral.

Optional test suggestions:
- You can request suggested scenarios using `/testsense suggest`.

Override (exceptions only):
@testsense-bot override
reason: "required reason"
reviewer: @engineering-lead

Analysis ID: pr-1847-abc123
```

---

## Risk Scoring Logic

### MVP Risk Signals

Risk scoring in MVP uses only:

1. **Cyclomatic complexity** (`radon`) for changed Python files
2. **File path sensitivity** (`payments/`, `auth/`, `billing/`, `security/`, `core/`)
3. **External dependency detection** in changed lines (DB writes, external APIs, queues)

### Risk Categories

| Level | Definition | Typical Trigger |
|---|---|---|
| **LOW** | Low operational impact change | Low complexity, non-sensitive path, no external dependency |
| **MEDIUM** | Moderate impact change | Moderate complexity or one elevated signal |
| **HIGH** | Operationally sensitive change | High complexity plus sensitive path or external dependency |
| **CRITICAL** | Business-critical patch | Sensitive path plus high complexity and/or external dependency changes |

### Explicitly Out of MVP for Risk

- Call graph analysis (post-MVP)
- Historical signals (post-MVP)
- Function-level coverage mapping (not used)

### Confidence Levels

Confidence is categorical and practical:

- **HIGH**: coverage artifacts available for exact head SHA and diff parsing succeeded
- **MEDIUM**: fallback local coverage run used, diff parsing succeeded
- **LOW**: coverage missing/partial/stale or diff parsing incomplete

### Gating Rules (Decision Engine)

```
IF BASELINE_COVERAGE < 10%:
    DECISION = WARN

ELSE IF RISK IN [HIGH, CRITICAL] AND DIFF_COVERAGE < 60% AND CONFIDENCE == HIGH:
    DECISION = BLOCK

ELSE IF RISK IN [HIGH, CRITICAL] AND DIFF_COVERAGE < 60% AND CONFIDENCE IN [MEDIUM, LOW]:
    DECISION = WARN

ELSE IF RISK IN [LOW, MEDIUM] AND DIFF_COVERAGE < 60%:
    DECISION = WARN

ELSE:
    DECISION = ALLOW
```

Rule: never hard-block when confidence levels are MEDIUM or LOW.

---

## Risk Override System

Developers can override BLOCK decisions when exceptions are required.

### Override Mechanics

**Command in PR comment:**
```
@testsense-bot override
reason: "mandatory reason"
reviewer: @engineering-lead
```

### Requirements

1. Mandatory reason.
2. Approval by authorized reviewer.
3. Override logged in SQLite.
4. PR comment updated with override record.

### Override Logging

Each override records:

- PR number and commit SHA
- Requester and approver
- Reason
- Timestamp
- Original decision and confidence level

---

## Test Suggestion Philosophy

Test suggestions are optional and not required for system operation.

### Core Rule

If enabled, suggest 1–3 minimal test scenarios focused on uncovered changed lines in high-risk patches.

### What a Suggested Test Should Include

1. Edge case tied to changed lines.
2. Failure mode that would affect production behavior.
3. Brief reasoning for reviewer context.
4. Minimal runnable structure.

### Test Trust Rules

1. Suggestions are never auto-committed.
2. Developer review is always required.
3. Developers can edit or reject suggestions.
4. Merge gating logic does not depend on LLM output.

---

## What This Product Will NOT Do

**Out of scope for MVP:**

- No full-repository analysis.
- No function-level coverage mapping.
- No AST-dependent coverage-to-code matching.
- No call graph-based gating.
- No historical defect signal gating.
- No academic quality metrics.
- No automatic code or test commits.
- No dependence on LLM for core decisioning.

---

## Tech Stack

| Layer | Tool | Why |
|---|---|---|
| **Language** | Python 3.11 | Primary implementation language |
| **Web Framework** | FastAPI | Webhook and API handling |
| **GitHub App** | GitHub App API + REST | Native PR events and status checks |
| **Diff Parsing** | Unified diff parsing (`GitPython` or direct patch parser) | Changed lines extraction |
| **Coverage Ingestion** | GitHub Actions artifacts + `coverage.py` XML parser | Reliable line-level coverage |
| **Coverage Fallback** | `pytest --cov --cov-report=xml` | Fallback when artifacts unavailable |
| **Risk Scoring** | `radon` + path/dependency heuristics | Basic, deterministic risk model |
| **Storage** | SQLite | Auditable local persistence |
| **Optional Queue** | Redis/Celery (optional) | Async retries and scaling |
| **Deployment** | Docker + Railway/Render | Simple deployment |
| **Optional LLM** | Groq/OpenAI | Optional test scenario suggestions |

---

## 10-Day MVP Build Plan

### Day 1–2: GitHub App + Webhook

**Goal:** Receive PR events reliably.

**Deliverable:**
- GitHub App registration and installation on test repo
- Webhook endpoint with signature validation
- Persist PR metadata and head/base SHAs

**Code footprint:** `main.py`, `webhook.py`, `auth.py`

---

### Day 3: Diff Parser

**Goal:** Extract changed lines per file from PR diff.

**Deliverable:**
- Unified diff parser for added/modified lines
- Per-file changed line map
- Unit tests for multiple hunk patterns

**Code footprint:** `diff_parser.py`

---

### Day 4: Coverage Ingestion

**Goal:** Retrieve coverage artifacts with fallback order.

**Deliverable:**
- Fetch coverage artifacts from GitHub Actions
- Parse `coverage.xml`
- Fallback to repository coverage files, then local run

**Code footprint:** `coverage_ingestion.py`, `coverage_parser.py`

---

### Day 5: Diff Coverage Calculation

**Goal:** Compute patch coverage for changed lines.

**Deliverable:**
- `covered_lines`, `uncovered_lines`, `diff_coverage` per file and aggregate
- Ignore non-executable lines from denominator
- Fixture-based tests for deterministic outputs

**Code footprint:** `diff_coverage.py`

---

### Day 6: Risk Scoring

**Goal:** Apply MVP risk scoring signals.

**Deliverable:**
- Complexity scoring (`radon`)
- Path sensitivity checks
- External dependency detection
- Final risk level classification

**Code footprint:** `risk_engine.py`

---

### Day 7: Decision Engine

**Goal:** Produce ALLOW/WARN/BLOCK using confidence levels.

**Deliverable:**
- Confidence levels (HIGH/MEDIUM/LOW)
- Baseline safety rule (`baseline coverage < 10% => WARN`)
- Decision matrix implementation

**Code footprint:** `decision_engine.py`

---

### Day 8: PR Comment Engine

**Goal:** Post clear results without comment spam.

**Deliverable:**
- Create/update single managed PR comment
- Include risk summary, changed lines, diff coverage, confidence levels, decision

**Code footprint:** `pr_comment_engine.py`

---

### Day 9: Status Checks

**Goal:** Enforce merge gate via required check.

**Deliverable:**
- Publish `testsense/risk-gate`
- Decision mapping: ALLOW→`success`, WARN→`neutral`, BLOCK→`failure`
- Validate branch protection behavior

**Code footprint:** `status_checks.py`

---

### Day 10: Polish + Testing

**Goal:** Harden reliability and failure handling.

**Deliverable:**
- Retry/backoff for GitHub API operations
- Persist analysis/decision/override records
- End-to-end integration tests
- Optional LLM test suggestion endpoint (non-blocking feature)

**Code footprint:** `storage.py`, `retries.py`, optional `llm_suggestions.py`

---

## Success Metrics

**Track from Day 1:**

| Metric | Target | Why |
|---|---|---|
| PRs analyzed | 100+ in first month | Adoption signal |
| High-risk low-diff-coverage PRs flagged | 80%+ precision | Gate quality |
| False positive BLOCK rate | <5% | Developer trust |
| WARN/BLOCK resolution time | <30 minutes median | Team friction control |
| Override rate on BLOCK decisions | <10% | Signal quality |

**Do not optimize for:**
- Repository-wide coverage percentage
- Number of generated tests

---

## Future Expansion (Post-MVP)

### 1. CI Integration Beyond GitHub

Support GitLab and Bitbucket CI sources.

### 2. Advanced Risk Signals

Add call graph and historical defect/churn signals.

### 3. Team Dashboard

Operational dashboard for risk trends and overrides.

---

## Deployment Plan (Day 11–12)

### Step 1: Verify Locally
- Run FastAPI service
- Simulate webhooks
- Validate end-to-end on sample PR

### Step 2: Deploy
- Dockerize service
- Deploy on Railway or Render
- Store secrets in platform secret manager

### Step 3: Register GitHub App
- Configure webhook URL
- Permissions:
  - `pull_requests: read`
  - `contents: read`
  - `checks: write`
  - `statuses: write`

### Step 4: Install on Test Repo
- Install app
- Open PR
- Validate status check and comment updates

---

## Definition of Done (MVP Readiness)

**Ship when:**

- [ ] Webhook receives and validates PR events
- [ ] Diff parser extracts changed lines correctly
- [ ] Coverage ingestion prioritizes CI coverage artifacts
- [ ] Diff coverage computed correctly for changed lines
- [ ] Risk engine outputs LOW/MEDIUM/HIGH/CRITICAL
- [ ] Confidence levels output HIGH/MEDIUM/LOW
- [ ] Decision engine enforces baseline safety rule and uncertainty fallback
- [ ] PR comment updates in place (no spam)
- [ ] Required status check blocks merge only for valid BLOCK decisions
- [ ] Override flow works and is logged
- [ ] SQLite stores analysis, decisions, and overrides
- [ ] App runs end-to-end on at least one real repository

---

## Benchmark Targets (Measure Post-MVP)

After first month:

| Metric | Target | Notes |
|---|---|---|
| High-risk low-diff-coverage detection precision | 85%+ | Correctly flagged risky patches |
| False positive BLOCK rate | <5% | Avoid incorrect merge blocking |
| Time to resolve WARN/BLOCK | <30 min avg | Keep workflow efficient |
| Override frequency | <10% of BLOCKs | Validate trust in decisions |
| Install rate | 3+ organizations | Adoption signal |

---

## Rollout Checklist

**Week 1:**
- [ ] Install on internal test repository
- [ ] Run 10 real PRs through system
- [ ] Manually verify 5 decisions for correctness
- [ ] Gather developer feedback on friction

**Week 2–3:**
- [ ] Roll out to partner repository
- [ ] Tune thresholds and confidence handling
- [ ] Reduce false positives

**Week 4:**
- [ ] Publish setup documentation
- [ ] Publish operational runbook

---

## Success Vision (30 Days Post-Launch)

**Success condition:**

> A high-risk PR with low diff coverage is stopped before merge, developers add tests that execute the changed lines, and the PR merges safely after re-analysis.

This validates the core promise: enforce execution of changed code before merge.

---

*Document created: April 16, 2025*  
*Build start: April 16, 2025*  
*Ship target: April 27, 2025*

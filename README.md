# TestSense

**Diff-Aware Test Coverage Gatekeeper for GitHub Pull Requests**

---

##  Introduction

TestSense is a GitHub App that enforces **diff-based test coverage** and risk-aware merge gating for pull requests. Unlike traditional coverage tools that focus on overall repository metrics, TestSense analyzes **only the lines changed in a PR**, ensuring that every new or modified line is exercised by tests before merging.

**Why does this matter?**
- **Overall coverage is misleading:** High repo-wide coverage can hide untested, high-risk changes.
- **Diff coverage is actionable:** TestSense blocks or warns on risky, uncovered changes—empowering teams to ship safer code.
- **CI-native:** Integrates directly with GitHub Actions and your existing workflows.

---

##  Features

### GitHub App Integration
- Pull request webhook handling
- Status checks (success, warning, failure)
- Managed PR comments (no spam)
- Secure HMAC SHA256 webhook verification

### Production-Grade Diff Parser
- Multi-file, multi-hunk diff parsing
- Rename-only and rename+change support
- Accurate added/deleted/context line tracking
- Line drift and state leakage prevention

### Diff Coverage Engine
- Only measurable, executable lines considered
- Per-file and aggregate diff coverage
- Covered vs uncovered line detection
- Path normalization and rename fallback

### CI Integration
- GitHub Actions artifact discovery and download
- Workflow run and SHA matching
- Automated extraction and parsing of `coverage.xml`

### Risk Scoring Engine
- Path-based risk (e.g., `payments/`, `auth/`)
- Change-volume risk
- Cyclomatic complexity risk (via `radon`)

### Confidence System
- **HIGH:** CI artifact coverage
- **MEDIUM:** Local fallback
- **LOW:** Missing/partial coverage

### Decision Engine
- Never BLOCK on low confidence
- BLOCK only when risk is HIGH/CRITICAL and coverage is below threshold
- Otherwise WARN or ALLOW

---

##  Architecture

```
           ┌──────────────┐
           │  Developer   │
           └──────┬───────┘
                  │
        PR Opened/Synced on GitHub
                  │
           ┌──────▼───────┐
           │  GitHub App  │
           │ (TestSense)  │
           └──────┬───────┘
                  │
        Webhook (FastAPI /webhook)
                  │
           ┌──────▼───────┐
           │   Core Flow  │
           └──────┬───────┘
                  │
    ┌─────────────┼─────────────────────────────┐
    │             │                             │
    ▼             ▼                             ▼
Fetch PR Diff   Fetch coverage.xml        Risk/Confidence Engine
    │             │                             │
    └─────┬───────┴───────────────┬─────────────┘
          ▼                       ▼
   Diff Coverage Engine   Decision Engine (ALLOW/WARN/BLOCK)
          │                       │
          └──────────────┬────────┘
                         ▼
         GitHub Status Check + Managed PR Comment
```

---

##  Example PR Flow

1. **Developer opens a PR**
2. **CI runs and uploads `coverage.xml` as artifact**
3. **TestSense receives webhook, fetches diff and coverage**
4. **Diff coverage and risk are computed**
5. **Decision is made (ALLOW/WARN/BLOCK)**
6. **Status check and PR comment are posted/updated**

---

##  Example Output

### Status Check

```
✔ testsense/risk-gate — BLOCKED: Diff coverage 37% (CRITICAL risk)
```

### PR Comment

```markdown
<!-- TESTSENSE_COMMENT -->
##  TestSense Merge Gate — Analysis Complete

**Risk Summary:**  
This PR changes high-risk lines in `payments/processor.py`. Diff coverage is **low** for the changed lines, so the merge gate is **BLOCKED** until tests exercise this patch.

**Coverage Source:** GitHub Actions artifact (head SHA)  
**Confidence Level:** HIGH

| File                  | Changed Lines | Covered | Uncovered | Diff Coverage | Risk     |
|-----------------------|---------------|---------|-----------|---------------|----------|
| payments/processor.py | 40-55         | 6       | 10        | 37%           | CRITICAL |
| payments/utils.py     | 12-18         | 5       | 1         | 83%           | MEDIUM   |

**Merge Status:** BLOCKED

**Reason:**  
- High-risk change with diff coverage below threshold (60%)
- Confidence level is HIGH

**What to do:**  
Add or update tests to cover the changed lines, then push to this PR.
```

### Uncovered Lines Output

```
Uncovered lines:
- payments/processor.py: 41, 43, 44, 47, 50, 52, 53, 54, 55
```

---

##  Engineering Challenges Solved

- **Multi-hunk diff parsing:** Handles complex, real-world diffs with multiple hunks and files.
- **Rename-only PRs:** Correctly tracks file renames and changes.
- **Measurable coverage:** Ignores non-executable lines for accurate denominator.
- **Artifact matching:** Ensures coverage is for the exact commit under review.
- **Line drift prevention:** Robust state management prevents off-by-one and leakage bugs.

---

## ⚡ Installation & Setup

1. **Clone the repo:**
   ```
   git clone https://github.com/your-org/testsense.git
   cd testsense
   ```
2. **Create and activate a virtual environment:**
   ```
   python -m venv venv
   source venv/bin/activate  # or venv\Scripts\activate on Windows
   ```
3. **Install dependencies:**
   ```
   pip install -r requirements.txt
   ```
4. **Configure environment variables:**
   - Copy `.env.example` to `.env` and fill in:
     - `GITHUB_TOKEN`
     - `GITHUB_WEBHOOK_SECRET`
5. **Run the FastAPI server:**
   ```
   uvicorn app.main:app --reload
   ```
6. **Expose your server (e.g., with ngrok) and set up the GitHub App webhook.**

---

##  GitHub Actions Setup

Add this to `.github/workflows/coverage.yml`:

```yaml
name: Test Coverage
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run tests with coverage
        run: |
          pytest --cov --cov-report=xml
      - name: Upload coverage artifact
        uses: actions/upload-artifact@v4
        with:
          name: coverage
          path: coverage.xml
```

---

##  Project Structure

```
app/
  api/              # FastAPI routers (webhook)
  core/             # Diff and coverage logic
  integrations/     # GitHub and CI integrations
  models/           # Data models
  services/         # Business logic (risk, decision, PR)
  utils/            # Logging
arcitecture/
  ARCHITECTURE.md   # System design
  PROJECT.md        # Project overview
  problems.md       # Engineering challenges
logs/               # Log files
testsense/          # Virtual environment (should be gitignored)
coverage.xml        # Coverage artifact (should be gitignored)
requirements.txt    # Python dependencies
.env                # Environment variables (should be gitignored)
```

---

##  Future Improvements

- SQLite/Postgres persistence for auditability and analytics
- Async workers for scaling and reliability
- Dashboard and analytics UI
- GitHub App installation token authentication
- Dockerization and deployment scripts
- Advanced risk/confidence heuristics
- Multi-language and monorepo support

---

##  Resume-Worthy Engineering Highlights

- **Correctness-First Engineering:** Multi-hunk, multi-file, and rename-safe diff parsing; measurable line filtering; robust denominator logic.
- **CI Orchestration:** Automated artifact discovery, download, and exact SHA matching for reliable coverage.
- **Webhook Security:** HMAC SHA256 signature verification and secret management.
- **Edge-Case Handling:** Handles rare diff/coverage edge cases, prevents comment spam, and never blocks on low-confidence data.
- **Developer Tooling Design:** Clean, updatable PR comments; actionable status checks; production-grade integration with GitHub APIs.

---

**TestSense** brings production-grade, diff-aware test coverage gating to your GitHub workflow.  
_Ship safer code. Catch risky changes. Automate your merge gate with confidence._

---

import json
import os

from app.core.diff_coverage import calculate_diff_coverage
from app.core.diff_parser import parse_diff
from app.integrations.github import (
    create_status_check,
    get_pr_comments,
    get_pr_diff,
    post_pr_comment,
    update_comment,
)
from app.models.models import DecisionResult, DiffCoverageResult
from app.services.coverage_service import get_confidence, get_coverage_data
from app.decision_engine import make_decision
from app.services.risk_service import calculate_risk
from app.utils.logger import get_logger


processed_events = set()
logger = get_logger(__name__)


def filter_files(changed_lines: dict):
    valid_extensions = (".py", ".txt")
    filtered = {}

    for file, lines in changed_lines.items():
        normalized = file.replace("\\", "/")
        filename = normalized.split("/")[-1]

        if "test_" in filename or "tests" in file:
            continue

        if file.endswith(valid_extensions):
            filtered[file] = {
                "lines": lines["lines"],
                "old_file": lines["old_file"],
            }

    return filtered


def process_pr(diff_text: str, coverage_data: dict):
    if "rename from" in diff_text and "@@" not in diff_text:
        logger.info("Rename-only PR detected, skipping coverage")
        return DiffCoverageResult(
            total_changed=0,
            total_covered=0,
            coverage=100,
            files={},
        )

    changed_lines = parse_diff(diff_text)

    if os.getenv("DEBUG") == "true":
        logger.debug("Changed lines: %s", changed_lines)

    filtered = filter_files(changed_lines)

    if os.getenv("DEBUG") == "true":
        logger.debug("Filtered files: %s", filtered)

    coverage_result = calculate_diff_coverage(filtered, coverage_data)
    return coverage_result, filtered


def map_decision_to_status(decision: str, reason: str):
    if decision == "ALLOW":
        return "success", reason
    if decision == "WARN":
        return "success", f"⚠️ {reason}"
    if decision == "BLOCK":
        return "failure", reason
    return "failure", reason


def build_comment(result, decision):
    if result.total_changed == 0:
        return "<!-- TESTSENSE_COMMENT -->\n✅ No relevant files changed. Nothing to check."

    lines = []
    lines.append("<!-- TESTSENSE_COMMENT -->")
    lines.append("## 🧪 TestSense Report\n")
    lines.append(f"**Decision:** {decision.decision}")
    lines.append(f"**Coverage:** {decision.coverage}%")
    lines.append(f"**Confidence:** {decision.confidence}\n")
    lines.append(f"**Risk Level:** {decision.risk}")

    if decision.confidence != "HIGH":
        lines.append("⚠️ Coverage data is not from CI. Results may be inaccurate.\n")

    for file, stats in result.files.items():
        if stats["uncovered"] > 0:
            lines.append(f"###  {file}")
            lines.append(f"Uncovered lines: {stats['uncovered_lines']}\n")

    if decision.decision == "BLOCK":
        lines.append(" This PR is blocked due to insufficient test coverage.")

    return "\n".join(lines)


def analyze_pr(repo, pr_number, sha, head_branch, token):
    coverage_data, source = get_coverage_data(repo, pr_number, sha, head_branch, token)

    logger.info("Processing PR %s in repo %s", pr_number, repo)

    diff = get_pr_diff(repo, pr_number, token)
    if not diff:
        return None

    if os.getenv("DEBUG") == "true":
        logger.debug("Raw diff (truncated): %s", diff[:300])

    result, filtered = process_pr(diff, coverage_data)
    risk = calculate_risk(filtered)
    confidence = get_confidence(source)

    if result.total_changed == 0:
        decision = DecisionResult(
            decision="ALLOW",
            reason="No relevant files changed (only non-code files)",
            coverage=100,
            risk=risk,
            confidence=confidence,
        )
    else:
        decision = make_decision(
            coverage=result.coverage,
            risk=risk,
            confidence=confidence,
        )

    return {
        "result": result,
        "decision": decision,
        "source": source,
    }


def finalize_pr(repo: str, pr_number: int, sha: str, decision, result, token: str):
    state, description = map_decision_to_status(decision.decision, decision.reason)

    create_status_check(
        repo=repo,
        sha=sha,
        state=state,
        description=description,
        token=token,
    )

    comment = build_comment(result, decision)
    if not comment:
        logger.warning("Empty comment generated, skipping comment update")
        return

    comments = get_pr_comments(repo, pr_number, token)
    existing_comment = None

    for c in comments:
        if "<!-- TESTSENSE_COMMENT -->" in c.get("body", ""):
            existing_comment = c
            break

    if existing_comment:
        update_comment(
            repo=repo,
            comment_id=existing_comment["id"],
            body=comment,
            token=token,
        )
    else:
        post_pr_comment(
            repo=repo,
            pr_number=pr_number,
            body=comment,
            token=token,
        )


def handle_webhook_event(payload: dict, headers):
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise Exception("Missing GITHUB_TOKEN")

    event = headers.get("x-github-event")

    logger.info("Received GitHub event: %s", event)

    if event != "pull_request":
        return {"status": "processed"}

    event_id = headers.get("X-GitHub-Delivery") or headers.get("x-github-delivery")
    if event_id:
        if event_id in processed_events:
            logger.warning("Duplicate event ignored: %s", event_id)
            return {"status": "duplicate"}
        processed_events.add(event_id)

    action = payload.get("action")
    logger.info("Webhook action: %s", action)

    if action == "opened":
        logger.info("CI likely not ready yet for opened action")
        return {"status": "waiting"}

    if action not in ["opened", "synchronize", "reopened"]:
        logger.info("Skipping unsupported action: %s", action)
        return {"status": "ignored"}

    pr = payload.get("pull_request", {})
    repo = payload.get("repository", {}).get("full_name")
    pr_number = pr.get("number")
    sha = pr.get("head", {}).get("sha")
    head_branch = pr.get("head", {}).get("ref")

    if os.getenv("DEBUG") == "true":
        logger.debug(
            "Webhook PR context: %s",
            json.dumps(
                {
                    "repo": repo,
                    "pr_number": pr_number,
                    "head_sha": sha,
                    "head_branch": head_branch,
                    "base_branch": pr.get("base", {}).get("ref"),
                    "action": action,
                },
                indent=2,
                sort_keys=True,
                default=str,
            ),
        )

    analysis = analyze_pr(repo, pr_number, sha, head_branch, token)
    if not analysis:
        return {"status": "error"}

    result = analysis["result"]
    decision = analysis["decision"]

    logger.info(
        "Diff coverage summary changed=%s covered=%s coverage=%s",
        result.total_changed,
        result.total_covered,
        result.coverage,
    )
    logger.info(
        "Decision=%s reason=%s coverage=%s risk=%s confidence=%s",
        decision.decision,
        decision.reason,
        decision.coverage,
        decision.risk,
        decision.confidence,
    )

    if os.getenv("DEBUG") == "true":
        logger.debug("Per-file stats: %s", result.files)

    finalize_pr(repo, pr_number, sha, decision, result, token)

    return {"status": "processed"}

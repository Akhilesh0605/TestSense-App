import io
import json
import os
import time
import zipfile

import requests
from app.utils.logger import get_logger


logger = get_logger(__name__)

REQUEST_TIMEOUT_SECONDS = 10
RETRY_ATTEMPTS = 3


def _request_with_retry(method, url, *, headers=None):
	for attempt in range(1, RETRY_ATTEMPTS + 1):
		try:
			response = requests.request(
				method,
				url,
				headers=headers,
				timeout=REQUEST_TIMEOUT_SECONDS,
			)

			if response.status_code in (429, 500, 502, 503, 504) and attempt < RETRY_ATTEMPTS:
				time.sleep(attempt)
				continue

			return response
		except requests.RequestException as exc:
			logger.warning(
				"GitHub CI request failed (attempt %s/%s): %s %s error=%s",
				attempt,
				RETRY_ATTEMPTS,
				method,
				url,
				exc,
			)
			if attempt < RETRY_ATTEMPTS:
				time.sleep(attempt)

	return None


def _pretty_json(data):
	return json.dumps(data, indent=2, sort_keys=True, default=str)


def _run_summary(run):
	return {
		"id": run.get("id"),
		"name": run.get("name"),
		"event": run.get("event"),
		"status": run.get("status"),
		"conclusion": run.get("conclusion"),
		"head_sha": run.get("head_sha"),
		"head_branch": run.get("head_branch"),
		"workflow_id": run.get("workflow_id"),
		"run_number": run.get("run_number"),
		"created_at": run.get("created_at"),
		"updated_at": run.get("updated_at"),
		"pull_requests": [
			{
				"number": pr.get("number"),
				"head_sha": pr.get("head_sha"),
				"head_ref": pr.get("head_ref"),
				"base_ref": pr.get("base_ref"),
			}
			for pr in run.get("pull_requests", [])
		],
	}


def get_workflow_runs(repo, token):
	url = f"https://api.github.com/repos/{repo}/actions/runs?per_page=30"

	headers = {
		"Authorization": f"token {token.strip()}",
		"Accept": "application/vnd.github+json",
	}

	response = _request_with_retry("GET", url, headers=headers)

	if response is None:
		logger.error("Failed to fetch workflow runs: request failed after retries")
		return []

	if response.status_code != 200:
		logger.error("Failed to fetch workflow runs: status=%s body=%s", response.status_code, response.text)
		return []

	runs = response.json().get("workflow_runs", [])

	logger.info("Found %s runs from Actions API", len(runs))
	return runs


def select_best_matching_run(runs, pr_number, pr_head_sha, pr_head_branch):
	successful_runs = [
		run
		for run in runs
		if run.get("status") == "completed" and run.get("conclusion") == "success"
	]

	successful_runs = sorted(
		successful_runs,
		key=lambda run: run.get("created_at", ""),
		reverse=True,
	)

	exact_sha_matches = [
		run
		for run in successful_runs
		if run.get("head_sha") == pr_head_sha
		or any(
			pr.get("number") == pr_number and pr.get("head_sha") == pr_head_sha
			for pr in run.get("pull_requests", [])
		)
	]
	if exact_sha_matches:
		logger.info("Exact SHA match found")
		return exact_sha_matches[0]

	fallback_branch_matches = [
		run
		for run in successful_runs
		if run.get("head_branch") == pr_head_branch
		and run.get("event") == "pull_request"
		and any(pr.get("number") == pr_number for pr in run.get("pull_requests", []))
	]
	if fallback_branch_matches:
		logger.warning("Using fallback branch match; coverage may be stale")
		return fallback_branch_matches[0]

	logger.warning("No valid workflow run found")
	return None


def log_runs_debug(runs, pr_number, sha, head_branch):
	logger.debug("Workflow match debug start")
	logger.debug(
		_pretty_json(
			{
				"expected_pr_number": pr_number,
				"expected_head_sha": sha,
				"expected_head_branch": head_branch,
				"total_runs": len(runs),
			}
		)
	)

	for run in runs:
		logger.debug("Run summary: %s", _pretty_json(_run_summary(run)))

	if os.getenv("PRINT_FULL_RUN_JSON", "false").lower() == "true":
		for run in runs:
			logger.debug("Full run JSON: %s", _pretty_json(run))


def get_artifacts(repo, run_id, token):
	url = f"https://api.github.com/repos/{repo}/actions/runs/{run_id}/artifacts"

	headers = {
		"Authorization": f"token {token.strip()}",
		"Accept": "application/vnd.github+json",
	}

	response = _request_with_retry("GET", url, headers=headers)

	if response is None:
		logger.error("Failed to fetch artifacts: request failed after retries")
		return []

	if response.status_code != 200:
		logger.error("Failed to fetch artifacts: status=%s body=%s", response.status_code, response.text)
		return []

	return response.json().get("artifacts", [])


def download_artifact(repo, artifact_id, token):
	url = f"https://api.github.com/repos/{repo}/actions/artifacts/{artifact_id}/zip"

	headers = {
		"Authorization": f"token {token.strip()}",
		"Accept": "application/vnd.github+json",
	}

	response = _request_with_retry("GET", url, headers=headers)

	if response is None:
		logger.error("Failed to download artifact: request failed after retries")
		return None

	if response.status_code != 200:
		logger.error("Failed to download artifact: status=%s body=%s", response.status_code, response.text)
		return None

	return response.content


def extract_coverage_xml(zip_bytes):
	with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
		for file in z.namelist():
			if file.endswith("coverage.xml"):
				return z.read(file).decode("utf-8")
	return None


def get_coverage_from_ci(repo, pr_number, sha, head_branch, token):
	logger.info("Fetching coverage from CI")

	for attempt in range(3):
		logger.info("CI artifact fetch attempt %s", attempt + 1)

		runs = get_workflow_runs(repo, token)
		if not runs:
			logger.warning("No workflow runs found; using fallback coverage")
			return None

		if os.getenv("DEBUG") == "true":
			log_runs_debug(runs, pr_number, sha, head_branch)

		run = select_best_matching_run(runs, pr_number, sha, head_branch)
		if run:
			logger.info("Using workflow run id=%s name=%s", run.get("id"), run.get("name"))
			artifacts = get_artifacts(repo, run["id"], token)

			if not artifacts:
				logger.warning("No artifacts found for matched run")
				time.sleep(3)
				continue

			if os.getenv("DEBUG") == "true":
				logger.debug(
					"Artifacts: %s",
					_pretty_json([
						{"id": a.get("id"), "name": a.get("name"), "expired": a.get("expired")}
						for a in artifacts
					]),
				)

			coverage_artifact = None
			for artifact in artifacts:
				name = (artifact.get("name") or "").lower()
				if "coverage" in name or name == "coverage.xml":
					coverage_artifact = artifact
					break

			if not coverage_artifact:
				logger.warning("No coverage artifact found in matched run")
				time.sleep(3)
				continue

			zip_data = download_artifact(repo, coverage_artifact["id"], token)
			if not zip_data:
				logger.warning("Failed to download coverage artifact")
				time.sleep(3)
				continue

			coverage_xml = extract_coverage_xml(zip_data)
			if coverage_xml:
				logger.info("coverage.xml extracted from artifact")
				return coverage_xml

			logger.warning("Artifact downloaded but coverage.xml not found")
			time.sleep(3)
			continue

		logger.info("Waiting briefly for CI")
		time.sleep(3)

	logger.warning("CI not ready after retries; using fallback coverage")
	return None

import logging
import time

import requests


logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 10
RETRY_ATTEMPTS = 3


def _request_with_retry(method, url, *, headers=None, json=None):
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            response = requests.request(
                method,
                url,
                headers=headers,
                json=json,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )

            if response.status_code in (429, 500, 502, 503, 504) and attempt < RETRY_ATTEMPTS:
                time.sleep(attempt)
                continue

            return response
        except requests.RequestException as exc:
            logger.warning(
                "GitHub request failed (attempt %s/%s): %s %s error=%s",
                attempt,
                RETRY_ATTEMPTS,
                method,
                url,
                exc,
            )
            if attempt < RETRY_ATTEMPTS:
                time.sleep(attempt)

    return None


def get_pr_diff(repo_full_name: str, pr_number: int, token: str):
    url = f"https://api.github.com/repos/{repo_full_name}/pulls/{pr_number}"

    headers = {
        "Accept": "application/vnd.github.v3.diff",
        "Authorization": f"token {token.strip()}",
    }

    response = _request_with_retry("GET", url, headers=headers)

    if response is None:
        logger.error("Error fetching diff: request failed after retries")
        return None

    if response.status_code != 200:
        logger.error("Error fetching diff: status=%s body=%s", response.status_code, response.text)
        return None

    return response.text


def create_status_check(repo: str, sha: str, state: str, description: str, token: str):
    url = f"https://api.github.com/repos/{repo}/statuses/{sha}"

    logger.debug("Status check request repo=%s sha=%s state=%s", repo, sha, state)

    headers = {
        "Authorization": f"token {token.strip()}",
        "Accept": "application/vnd.github+json",
    }

    payload = {
        "state": state,
        "description": description,
        "context": "testsense/risk-gate",
    }

    response = _request_with_retry("POST", url, headers=headers, json=payload)

    if response is None:
        logger.error("Failed to create status: request failed after retries")
        return

    logger.debug("Status API response code=%s", response.status_code)

    if response.status_code not in [200, 201]:
        logger.error("Failed to create status: status=%s body=%s", response.status_code, response.text)
    else:
        logger.info("Status check created")


def post_pr_comment(repo: str, pr_number: int, body: str, token: str):
    url = f"https://api.github.com/repos/{repo}/issues/{pr_number}/comments"

    headers = {
        "Authorization": f"token {token.strip()}",
        "Accept": "application/vnd.github+json",
    }

    payload = {"body": body}

    response = _request_with_retry("POST", url, headers=headers, json=payload)

    if response is None:
        logger.error("Failed to post comment: request failed after retries")
        return

    if response.status_code not in [200, 201]:
        logger.error("Failed to post comment: status=%s body=%s", response.status_code, response.text)
    else:
        logger.info("PR comment posted")


def get_pr_comments(repo: str, pr_number: int, token: str):
    url = f"https://api.github.com/repos/{repo}/issues/{pr_number}/comments"

    headers = {
        "Authorization": f"token {token.strip()}",
        "Accept": "application/vnd.github+json",
    }

    response = _request_with_retry("GET", url, headers=headers)

    if response is None:
        logger.error("Failed to fetch comments: request failed after retries")
        return []

    if response.status_code != 200:
        logger.error("Failed to fetch comments: status=%s", response.status_code)
        return []

    return response.json()


def update_comment(repo: str, comment_id: int, body: str, token: str):
    url = f"https://api.github.com/repos/{repo}/issues/comments/{comment_id}"

    headers = {
        "Authorization": f"token {token.strip()}",
        "Accept": "application/vnd.github+json",
    }

    payload = {"body": body}

    response = _request_with_retry("PATCH", url, headers=headers, json=payload)

    if response is None:
        logger.error("Failed to update comment: request failed after retries")
        return

    if response.status_code != 200:
        logger.error("Failed to update comment: status=%s body=%s", response.status_code, response.text)
    else:
        logger.info("Comment updated")

import os
import tempfile

from app.core.coverage_parser import parse_coverage_xml
from app.integrations.ci.github_actions import get_coverage_from_ci


def get_coverage_data(repo: str, pr_number: int, sha: str, head_branch: str, token: str):
    coverage_xml = get_coverage_from_ci(repo, pr_number, sha, head_branch, token)

    if coverage_xml:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xml") as tmp:
            tmp.write(coverage_xml.encode("utf-8"))
            tmp_path = tmp.name

        try:
            coverage_data = parse_coverage_xml(tmp_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        source = "artifact"
    else:
        print("⚠️ Falling back to local coverage.xml")
        coverage_data = parse_coverage_xml("coverage.xml")
        source = "local"

    return coverage_data, source


def get_confidence(source: str) -> str:
    if source == "artifact":
        return "HIGH"
    if source == "local":
        return "MEDIUM"
    return "LOW"

from app.models.models import DiffCoverageResult
from app.core.coverage_parser import normalize_path


def calculate_diff_coverage(changed_lines: dict, coverage_data: dict) -> DiffCoverageResult:
    total_changed = 0
    total_covered = 0
    file_stats = {}

    for file, data in changed_lines.items():
        lines = data["lines"]
        old_file = data.get("old_file")
        file_cov = coverage_data.get(file)

        if file_cov is None and old_file:
            old_filename = normalize_path(old_file)
            file_cov = coverage_data.get(old_filename)

        if file_cov is None:
            file_cov = {"covered": [], "all": []}

        changed_set = set(lines)
        all_lines = set(file_cov["all"])
        covered_set = set(file_cov["covered"])

        measurable_changed = changed_set & all_lines

        covered_lines = measurable_changed & covered_set
        uncovered_lines = measurable_changed - covered_set

        total_changed += len(measurable_changed)
        total_covered += len(covered_lines)

        file_stats[file] = {
            "changed": len(measurable_changed),
            "covered": len(covered_lines),
            "uncovered": len(uncovered_lines),
            "coverage": (
                (len(covered_lines) / len(measurable_changed)) * 100
                if measurable_changed else 100
            ),
            "uncovered_lines": list(uncovered_lines),
        }

    overall_coverage = (
        (total_covered / total_changed) * 100
        if total_changed > 0 else 100
    )

    return DiffCoverageResult(
        total_changed=total_changed,
        total_covered=total_covered,
        coverage=round(overall_coverage, 2),
        files=file_stats,
    )

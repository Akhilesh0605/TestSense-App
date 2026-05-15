import os


RISK_PRIORITY = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
}


def get_path_risk(file_path: str) -> str:
    normalized = file_path.lower()
    if normalized.startswith("app/main") or normalized.startswith("app/ci"):
        return "HIGH"
    if normalized.startswith("app/"):
        return "MEDIUM"
    return "LOW"


def get_change_risk(num_lines: int) -> str:
    if num_lines > 100:
        return "HIGH"
    if num_lines > 30:
        return "MEDIUM"
    return "LOW"


def get_complexity_risk(file_path: str) -> str:
    if not file_path.endswith(".py"):
        return "LOW"

    repo_root = os.getcwd()
    full_path = os.path.join(repo_root, file_path)

    if not os.path.exists(full_path):
        return "LOW"

    try:
        from radon.complexity import cc_visit

        with open(full_path, "r", encoding="utf-8") as f:
            source = f.read()

        blocks = cc_visit(source)
        if not blocks:
            return "LOW"

        complexity = max(block.complexity for block in blocks)
    except Exception:
        return "LOW"

    if complexity > 10:
        return "HIGH"
    if complexity > 5:
        return "MEDIUM"
    return "LOW"


def combine_risk(path_risk: str, change_risk: str, complexity_risk: str) -> str:
    return max(
        [path_risk, change_risk, complexity_risk],
        key=lambda risk: RISK_PRIORITY.get(risk, 0),
    )


def calculate_risk(changed_lines: dict) -> str:
    final_risk = "LOW"

    for file_path, data in changed_lines.items():
        if not file_path.endswith(".py"):
            continue

        repo_root = os.getcwd()
        full_path = os.path.join(repo_root, file_path)

        if not os.path.exists(full_path):
            continue

        path_risk = get_path_risk(file_path)
        change_risk = get_change_risk(len(data.get("lines", [])))
        complexity_risk = get_complexity_risk(file_path)

        file_risk = combine_risk(path_risk, change_risk, complexity_risk)
        final_risk = max(final_risk, file_risk, key=lambda r: RISK_PRIORITY[r])

    return final_risk

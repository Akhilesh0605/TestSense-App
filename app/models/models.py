from typing import Dict


class DiffCoverageResult:
    def __init__(self, total_changed: int, total_covered: int, coverage: float, files: Dict):
        self.total_changed = total_changed
        self.total_covered = total_covered
        self.coverage = coverage
        self.files = files

    def to_dict(self):
        return {
            "total_changed": self.total_changed,
            "total_covered": self.total_covered,
            "coverage": self.coverage,
            "files": self.files,
        }


class DecisionResult:
    def __init__(self, decision: str, reason: str, coverage: float, risk="UNKNOWN", confidence="LOW"):
        self.decision = decision
        self.reason = reason
        self.coverage = coverage
        self.risk = risk
        self.confidence = confidence

    def to_dict(self):
        return {
            "decision": self.decision,
            "reason": self.reason,
            "coverage": self.coverage,
            "risk": self.risk,
            "confidence": self.confidence,
        }

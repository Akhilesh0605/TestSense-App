from app.models.models import DecisionResult


def make_decision(coverage: float, risk: str, confidence: str) -> DecisionResult:
    threshold = 60

    # Safety rule
    if confidence != "HIGH":
        return DecisionResult(
            decision="WARN",
            reason="Low confidence - cannot safely block",
            coverage=coverage,
            risk=risk,
            confidence=confidence
        )

    # High risk blocking
    if risk in ["HIGH", "CRITICAL"] and coverage < threshold:
        return DecisionResult(
            decision="BLOCK",
            reason="High risk change with low coverage",
            coverage=coverage,
            risk=risk,
            confidence=confidence
        )

    # Medium / low cases
    if coverage < threshold:
        return DecisionResult(
            decision="WARN",
            reason="Coverage below threshold",
            coverage=coverage,
            risk=risk,
            confidence=confidence
        )

    return DecisionResult(
        decision="ALLOW",
        reason="Sufficient coverage",
        coverage=coverage,
        risk=risk,
        confidence=confidence
    )


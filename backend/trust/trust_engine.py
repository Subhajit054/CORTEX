import os
from dotenv import load_dotenv
from backend.schemas import VerificationResult, TrustReport

load_dotenv()


class TrustEngine:
    """Computes evidence-based Trust Scores and enforces acceptance thresholds."""

    def __init__(self, threshold: float | None = None):
        self.threshold = threshold if threshold is not None else float(os.getenv("TRUST_THRESHOLD", "0.80"))

    def evaluate(self, verification: VerificationResult) -> TrustReport:
        # Weighted Trust Formula: AST (30%) + Unit Tests (50%) + Constraints (20%)
        raw_score = (
            (0.30 * verification.ast_score)
            + (0.50 * verification.test_pass_rate)
            + (0.20 * verification.constraint_score)
        )
        trust_score = round(raw_score, 4)

        # Hard safety gate: critical syntax or security failures CANNOT be bypassed
        if not verification.ast_passed:
            return TrustReport(
                trust_score=0.0,
                threshold=self.threshold,
                accepted=False,
                reason=f"BLOCKED: Syntax error detected — {verification.syntax_error}",
                verification=verification,
            )

        if verification.security_issues:
            return TrustReport(
                trust_score=min(trust_score, 0.25),
                threshold=self.threshold,
                accepted=False,
                reason=f"BLOCKED: Security violation — {', '.join(verification.security_issues)}",
                verification=verification,
            )

        if trust_score < self.threshold:
            return TrustReport(
                trust_score=trust_score,
                threshold=self.threshold,
                accepted=False,
                reason=f"BELOW THRESHOLD: Trust {trust_score:.2f} < {self.threshold:.2f} "
                       f"(Tests: {verification.tests_passed}/{verification.tests_total})",
                verification=verification,
            )

        return TrustReport(
            trust_score=trust_score,
            threshold=self.threshold,
            accepted=True,
            reason=f"VERIFIED: Trust {trust_score:.2f} >= {self.threshold:.2f} "
                   f"(Tests: {verification.tests_passed}/{verification.tests_total})",
            verification=verification,
        )
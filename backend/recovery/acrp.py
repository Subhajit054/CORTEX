import os
from typing import Tuple, List, Optional
from dotenv import load_dotenv
from backend.adapters.model_adapter import ModelAdapter
from backend.memory.cognitive_memory import CognitiveMemoryEngine
from backend.trust.verification_engine import VerificationEngine
from backend.trust.trust_engine import TrustEngine
from backend.intelligence.reasoning_engine import ReasoningEngine
from backend.schemas import TrustReport, IntentGoal

load_dotenv()


class AdaptiveCognitiveRecoveryProtocol:
    """ACRP: Stage-level fault isolation, Failure Memory lookup, and bounded repair."""

    def __init__(
        self,
        model: ModelAdapter,
        memory: CognitiveMemoryEngine,
        verifier: VerificationEngine,
        trust_engine: TrustEngine,
    ):
        self.model = model
        self.memory = memory
        self.verifier = verifier
        self.trust_engine = trust_engine
        self.max_retries = int(os.getenv("MAX_ACRP_RETRIES", "3"))

    def recover_code_node(
        self,
        node_name: str,
        objective: str,
        broken_code: str,
        tests_code: str,
        initial_report: TrustReport,
        expected_function_name: Optional[str] = None,
        constraints: Optional[List[str]] = None,
    ) -> Tuple[str, TrustReport, int, List[str]]:
        current_code = broken_code
        current_report = initial_report
        notes: List[str] = []

        for attempt in range(1, self.max_retries + 1):
            error_summary = self._build_error_summary(current_report)
            past_fixes = self.memory.search_failure_memory(error_summary)
            memory_hint = ""
            if past_fixes:
                hints = [f"- Past Error: {f['error_signature']} | Fix: {f['fix_strategy']}" for f in past_fixes]
                memory_hint = "\nLessons from Failure Memory:\n" + "\n".join(hints)
                notes.append(f"Attempt {attempt}: Consulted Failure Memory ({len(past_fixes)} match found).")

            repair_prompt = f"""
You are the Cortex ACRP Repair Engine. Fix ONLY the errors in the Python code below.
Objective: {objective}
Required function name: {expected_function_name or 'Keep existing'}
Constraints: {constraints or []}

--- BROKEN CODE ---
{current_code}

--- FAILURE EVIDENCE ---
{error_summary}
{memory_hint}

Return ONLY the corrected Python code inside a ```python block.
"""
            repaired_raw = self.model.generate(
                prompt=repair_prompt,
                system_role="You are a surgical Python repair engine.",
                temperature=0.1,
            )
            current_code = ModelAdapter.extract_python_code(repaired_raw)

            verification = self.verifier.verify(
                code=current_code,
                tests_code=tests_code,
                expected_function_name=expected_function_name,
                constraints=constraints,
            )
            current_report = self.trust_engine.evaluate(verification)
            notes.append(f"Attempt {attempt}: Re-verified -> Trust Score = {current_report.trust_score:.2f} ({current_report.reason})")

            if current_report.accepted:
                self.memory.save_failure_lesson(
                    error_signature=error_summary,
                    fix_strategy=f"Repaired {node_name} on attempt {attempt}: resolved {initial_report.reason}",
                    node_name=node_name,
                )
                notes.append(f"ACRP Success on attempt {attempt}. Lesson stored in Failure Memory.")
                return current_code, current_report, attempt, notes

        notes.append(f"ACRP reached max bound ({self.max_retries} attempts). Escalating for human review.")
        return current_code, current_report, self.max_retries, notes

    def recover_general_node(
        self,
        node_name: str,
        intent: IntentGoal,
        flawed_answer: str,
        initial_report: TrustReport,
        reasoner: ReasoningEngine,
    ) -> Tuple[str, TrustReport, int, List[str]]:
        current_answer = flawed_answer
        current_report = initial_report
        notes: List[str] = []

        for attempt in range(1, self.max_retries + 1):
            error_summary = self._build_error_summary(current_report)
            past_fixes = self.memory.search_failure_memory(error_summary)
            if past_fixes:
                notes.append(f"Attempt {attempt}: Consulted Failure Memory ({len(past_fixes)} match found).")

            repair_prompt = f"""
You are the Cortex ACRP Reasoning Repair Engine.
Rewrite and repair the flawed response below so it removes all hallucinated/corrupted content and meets every requirement accurately.

Objective: {intent.objective}
Requirements: {intent.requirements}
Constraints: {intent.constraints}

--- FLAWED RESPONSE ---
{current_answer}

--- VERIFICATION FAILURE EVIDENCE ---
{error_summary}

Provide a clean, accurate, well-structured corrected response.
"""
            current_answer = self.model.generate(
                prompt=repair_prompt,
                system_role="You are a precise reasoning repair agent.",
                temperature=0.2,
            )

            critique = reasoner.audit_general_answer(intent, current_answer)
            verification = self.verifier.verify_general(
                answer=current_answer,
                requirements=intent.requirements,
                constraints=intent.constraints,
                critique_json=critique,
            )
            current_report = self.trust_engine.evaluate(verification)
            notes.append(f"Attempt {attempt}: Re-verified -> Trust Score = {current_report.trust_score:.2f} ({current_report.reason})")

            if current_report.accepted:
                self.memory.save_failure_lesson(
                    error_signature=error_summary,
                    fix_strategy=f"Repaired reasoning in {node_name} on attempt {attempt}",
                    node_name=node_name,
                )
                notes.append(f"ACRP Success on attempt {attempt}. Lesson stored in Failure Memory.")
                return current_answer, current_report, attempt, notes

        notes.append(f"ACRP reached max bound ({self.max_retries} attempts). Escalating for human review.")
        return current_answer, current_report, self.max_retries, notes

    @staticmethod
    def _build_error_summary(report: TrustReport) -> str:
        v = report.verification
        parts = [f"Trust Failure Reason: {report.reason}"]
        if v.syntax_error:
            parts.append(f"Syntax Error: {v.syntax_error}")
        if v.security_issues:
            parts.append(f"Security/Policy Issues: {', '.join(v.security_issues)}")
        if v.missing_constraints:
            parts.append(f"Missing Constraints: {', '.join(v.missing_constraints)}")
        if v.test_output:
            parts.append(f"Verification Evidence:\n{v.test_output}")
        return "\n".join(parts)
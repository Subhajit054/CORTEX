from typing import List
from backend.adapters.model_adapter import ModelAdapter
from backend.schemas import IntentGoal


class ReasoningEngine:
    """Executes specialized reasoning for both Code Engineering and General Knowledge tasks."""

    def __init__(self, model: ModelAdapter):
        self.model = model

    def generate_spec(self, intent: IntentGoal, context_rules: List[str]) -> str:
        prompt = f"""
Create a brief execution plan for this request (max 5 short bullets):
Task Type: {intent.task_type}
Objective: {intent.objective}
Requirements: {intent.requirements}
Constraints: {intent.constraints}
Domain Context: {context_rules}

IMPORTANT: Keep it concise. Do NOT invent extra parameters or over-engineer trivial tasks.
"""
        return self.model.generate(prompt, system_role="You are the Cortex Lead Architect.", temperature=0.2)

    def generate_code(
        self, intent: IntentGoal, spec: str, semantic_rules: List[str], procedural_hints: List[str]
    ) -> str:
        hints_block = "\n".join(procedural_hints) if procedural_hints else "None"
        prompt = f"""
Write clean, concise Python code for the objective below.
Objective: {intent.objective}
Required Function Name: {intent.expected_function_name or 'Use the name from the spec'}
Specification:
{spec}

Security Rules (STRICT):
{semantic_rules}

Optional Reference Pattern (use ONLY if directly relevant to the objective):
{hints_block}

STYLE RULES:
- Keep code short, clean, and direct.
- Use a single-line docstring (no long multi-line parameter tables).
- Only add input validation if the function takes parameters.
- Return ONLY valid Python code inside a ```python block.
"""
        raw = self.model.generate(
            prompt, system_role="You are a concise, expert Python engineer.", temperature=0.15
        )
        return ModelAdapter.extract_python_code(raw)

    def generate_tests(self, intent: IntentGoal, spec: str, code: str) -> str:
        prompt = f"""
Write a concise pytest test suite for `solution.py` using `from solution import ...`.
Objective: {intent.objective}
Constraints to test: {intent.constraints}

--- CODE ---
{code}

Write 3 to 5 short `def test_...():` functions covering normal and edge cases.
Return ONLY valid Python pytest code inside a ```python block.
"""
        raw = self.model.generate(
            prompt, system_role="You are a QA Test Engineer.", temperature=0.1
        )
        return ModelAdapter.extract_python_code(raw)

    def generate_general_answer(self, intent: IntentGoal, spec: str, context_rules: List[str]) -> str:
        prompt = f"""
Provide a clear, concise, well-structured answer to the user's request.
Objective: {intent.objective}
Execution Plan:
{spec}

Requirements: {intent.requirements}
Constraints: {intent.constraints}
Retrieved Domain Context: {context_rules}
"""
        return self.model.generate(
            prompt, system_role="You are the Cortex Senior Reasoning Engine.", temperature=0.3
        )

    def audit_general_answer(self, intent: IntentGoal, answer: str) -> dict:
        prompt = f"""
Critically audit the following response against the objective and constraints.
Objective: {intent.objective}
Requirements: {intent.requirements}
Constraints: {intent.constraints}

--- RESPONSE TO AUDIT ---
{answer}

Return strictly valid JSON:
{{
  "checks_passed": 0 to 3,
  "checks_total": 3,
  "missing_points": ["list any factual errors, contradictions, or missing requirements, or empty list [] if none"],
  "audit_summary": "1-2 sentence verification summary"
}}
"""
        return self.model.generate_json(
            prompt, system_role="You are an independent Verification Auditor. Output strictly valid JSON."
        )

    def generate_explanation(self, intent: IntentGoal, code: str, trust_score: float) -> str:
        prompt = f"""
Briefly explain how this verified Python solution works in 3 short bullet points.
Objective: {intent.objective}
Verified Trust Score: {trust_score:.2f}

Code:
{code}
"""
        return self.model.generate(prompt, system_role="You are a concise technical writer.", temperature=0.2)
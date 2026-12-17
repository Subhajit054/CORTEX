from backend.adapters.model_adapter import ModelAdapter
from backend.schemas import IntentGoal


class IntentEngine:
    """Classifies any user prompt into a structured execution goal (code or general reasoning)."""

    def __init__(self, model: ModelAdapter):
        self.model = model

    def parse(self, user_prompt: str) -> IntentGoal:
        prompt = f"""
Analyze this user request and return strictly valid JSON:
Request: "{user_prompt}"

Set "task_type" to "code" ONLY if the user explicitly asks to write, implement, fix, or build Python code, a function, or a script.
For all other questions (explanations, analysis, finance, cybersecurity, architecture, math, research, advice), set "task_type" to "general".

Return JSON with exactly these keys:
{{
  "task_type": "code or general",
  "domain": "short domain name like python_engineering, cybersecurity, finance, architecture, general_knowledge",
  "objective": "clear 1-sentence goal",
  "requirements": ["requirement 1", "requirement 2"],
  "constraints": ["accuracy, safety, or edge-case constraint 1", "constraint 2"],
  "expected_function_name": "snake_case_name if task_type is code else null"
}}
"""
        data = self.model.generate_json(
            prompt=prompt,
            system_role="You are the Cortex Intent Engine. Output strictly valid JSON.",
        )

        task_type = str(data.get("task_type", "general")).lower().strip()
        if task_type not in {"code", "general"}:
            task_type = "general"

        return IntentGoal(
            task_type=task_type,
            domain=data.get("domain", "general_reasoning"),
            objective=data.get("objective", user_prompt),
            requirements=data.get("requirements", ["Address the user request thoroughly and accurately."]),
            constraints=data.get("constraints", ["Ensure factual consistency and clear structure."]),
            expected_function_name=data.get("expected_function_name") if task_type == "code" else None,
        )
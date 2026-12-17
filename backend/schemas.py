from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
import uuid


class MissionRequest(BaseModel):
    prompt: str
    provider: Optional[str] = None
    simulate_fault: bool = False
    enable_cortex: bool = True


class IntentGoal(BaseModel):
    task_type: str = "general"  # "code" or "general"
    domain: str = "general_reasoning"
    objective: str
    requirements: List[str] = []
    constraints: List[str] = []
    expected_function_name: Optional[str] = None


class VerificationResult(BaseModel):
    ast_passed: bool = True
    ast_score: float = 0.0
    security_issues: List[str] = []
    syntax_error: Optional[str] = None
    tests_passed: int = 0
    tests_total: int = 0
    test_pass_rate: float = 0.0
    test_output: str = ""
    constraint_score: float = 0.0
    missing_constraints: List[str] = []


class TrustReport(BaseModel):
    trust_score: float = 0.0
    threshold: float = 0.80
    accepted: bool = False
    reason: str = ""
    verification: VerificationResult = Field(default_factory=VerificationResult)


class TaskNode(BaseModel):
    node_id: str
    name: str
    agent_role: str
    status: str = "PENDING"
    dependencies: List[str] = []
    output: str = ""
    trust_report: Optional[TrustReport] = None
    acrp_attempts: int = 0
    recovery_notes: List[str] = []


class ExecutionState(BaseModel):
    mission_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    user_prompt: str
    provider: str = "gemini"
    simulate_fault: bool = False
    enable_cortex: bool = True
    intent: Optional[IntentGoal] = None
    nodes: List[TaskNode] = []
    memory_hits: List[str] = []
    final_code: str = ""
    final_tests: str = ""
    final_explanation: str = ""
    overall_trust_score: float = 0.0
    status: str = "INITIALIZED"
    latency_ms: float = 0.0
import time
from backend.schemas import MissionRequest, ExecutionState
from backend.adapters.model_adapter import ModelAdapter
from backend.adapters.storage_adapter import StorageAdapter
from backend.memory.cognitive_memory import CognitiveMemoryEngine
from backend.memory.knowledge_engine import KnowledgeEngine
from backend.intelligence.intent_engine import IntentEngine
from backend.intelligence.mission_planner import MissionPlanner
from backend.intelligence.reasoning_engine import ReasoningEngine
from backend.trust.verification_engine import VerificationEngine
from backend.trust.trust_engine import TrustEngine
from backend.recovery.acrp import AdaptiveCognitiveRecoveryProtocol


class AgentCoordinator:
    """Orchestrates the end-to-end Cortex Cognitive Runtime for both Code and General tasks."""

    def __init__(self, provider: str | None = None):
        self.model = ModelAdapter(provider=provider)
        self.storage = StorageAdapter()
        self.memory = CognitiveMemoryEngine(self.storage)
        self.knowledge = KnowledgeEngine()
        self.intent_engine = IntentEngine(self.model)
        self.planner = MissionPlanner()
        self.reasoner = ReasoningEngine(self.model)
        self.verifier = VerificationEngine()
        self.trust_engine = TrustEngine()
        self.acrp = AdaptiveCognitiveRecoveryProtocol(
            model=self.model,
            memory=self.memory,
            verifier=self.verifier,
            trust_engine=self.trust_engine,
        )

    def run_mission(self, request: MissionRequest) -> ExecutionState:
        start_time = time.perf_counter()

        state = ExecutionState(
            user_prompt=request.prompt,
            provider=self.model.provider,
            simulate_fault=request.simulate_fault,
            enable_cortex=request.enable_cortex,
            status="RUNNING",
        )
        self.storage.append_audit_log(
            state.mission_id, "START", f"Mission started (cortex={request.enable_cortex}, chaos={request.simulate_fault})", 0.0
        )

        # 1. Intent Understanding & Task Classification
        intent = self.intent_engine.parse(request.prompt)
        state.intent = intent
        self.storage.append_audit_log(
            state.mission_id, "INTENT", f"[{intent.task_type.upper()}] {intent.objective}", 0.0
        )

        # 2. Mission Planning (4-Node DAG)
        state.nodes = self.planner.create_dag(intent)
        node_1, node_2, node_3, node_4 = state.nodes

        # 3. Retrieve Semantic Memory + Knowledge Engine (RAG)
        semantic_rules = self.memory.get_semantic_rules()
        rag_docs = self.knowledge.retrieve(f"{request.prompt} {intent.objective}")
        combined_context = semantic_rules + rag_docs

        state.memory_hits.append(f"Semantic Memory: Loaded {len(semantic_rules)} core policies.")
        if rag_docs:
            state.memory_hits.append(f"Knowledge Engine (RAG): Retrieved {len(rag_docs)} domain guideline(s).")

        # --- NODE 1: SPECIFICATION / PLANNING ---
        node_1.status = "RUNNING"
        spec_text = self.reasoner.generate_spec(intent, combined_context)
        node_1.output = spec_text
        node_1.status = "VERIFIED"
        self.storage.append_audit_log(state.mission_id, "NODE_1_PLAN", "Execution plan generated", 1.0)

        # Branch based on task_type: CODE vs GENERAL REASONING
        if intent.task_type == "code":
            self._execute_code_pipeline(request, state, intent, spec_text, combined_context, node_2, node_3, node_4)
        else:
            self._execute_general_pipeline(request, state, intent, spec_text, combined_context, node_2, node_3, node_4)

        if state.status != "HALTED":
            state.status = "COMPLETED"
        state.latency_ms = round((time.perf_counter() - start_time) * 1000, 2)

        self.memory.save_episodic_mission(
            state.mission_id, request.prompt, intent.domain, state.overall_trust_score, state.status
        )
        self.storage.append_audit_log(
            state.mission_id, "COMPLETE", f"Mission {state.status} in {state.latency_ms}ms", state.overall_trust_score
        )
        return state

    def _execute_code_pipeline(self, request, state, intent, spec_text, combined_context, node_code, node_test, node_explain):
        proc_matches = self.memory.search_procedural_memory(intent.objective)
        proc_hints = [m["code_pattern"][:400] for m in proc_matches]
        if proc_matches:
            state.memory_hits.append(f"Procedural Memory: Reused {len(proc_matches)} verified pattern(s).")

        node_code.status = "RUNNING"
        code = self.reasoner.generate_code(intent, spec_text, combined_context, proc_hints)
        if request.simulate_fault:
            code = self._inject_code_fault(code)
            node_code.recovery_notes.append("CHAOS FAULT INJECTED: Injected insecure eval() and ZeroDivisionError.")
            self.storage.append_audit_log(state.mission_id, "FAULT_INJECT", "Chaos code fault injected", 0.0)
        node_code.output = code

        node_test.status = "RUNNING"
        tests_code = self.reasoner.generate_tests(intent, spec_text, code)
        node_test.output = tests_code

        if request.enable_cortex:
            node_code.status = "VERIFYING"
            verification = self.verifier.verify(code, tests_code, intent.expected_function_name, intent.constraints)
            trust_report = self.trust_engine.evaluate(verification)
            node_code.trust_report = trust_report
            self.storage.append_audit_log(state.mission_id, "TRUST_EVAL", trust_report.reason, trust_report.trust_score)

            if not trust_report.accepted:
                node_code.status = "RECOVERING"
                code, final_report, attempts, notes = self.acrp.recover_code_node(
                    node_code.name, intent.objective, code, tests_code, trust_report, intent.expected_function_name, intent.constraints
                )
                node_code.output = code
                node_code.trust_report = final_report
                node_code.acrp_attempts = attempts
                node_code.recovery_notes.extend(notes)
                self.storage.append_audit_log(
                    state.mission_id, "ACRP_COMPLETE", f"Attempts={attempts} | {final_report.reason}", final_report.trust_score
                )
                if final_report.accepted:
                    node_code.status = "VERIFIED"
                    node_test.status = "VERIFIED"
                    state.memory_hits.append("Failure Memory: Stored new ACRP repair lesson.")
                else:
                    node_code.status = "FAILED"
                    node_test.status = "FAILED"
                    state.status = "HALTED"
            else:
                node_code.status = "VERIFIED"
                node_test.status = "VERIFIED"

            state.overall_trust_score = node_code.trust_report.trust_score
        else:
            node_code.status = "VERIFIED"
            node_test.status = "VERIFIED"
            state.overall_trust_score = 0.0

        node_explain.status = "RUNNING"
        explanation = self.reasoner.generate_explanation(intent, code, state.overall_trust_score)
        node_explain.output = explanation
        node_explain.status = "VERIFIED"

        state.final_code = code
        state.final_tests = tests_code
        state.final_explanation = explanation
        if request.enable_cortex and state.overall_trust_score >= 0.85:
            self.memory.save_procedural_pattern(intent.objective, code, state.overall_trust_score)
            state.memory_hits.append("Procedural Memory: Saved verified code pattern.")

    def _execute_general_pipeline(self, request, state, intent, spec_text, combined_context, node_reason, node_audit, node_final):
        node_reason.name = "Reasoning Agent"
        node_audit.name = "Verification Auditor"
        node_final.name = "Synthesis Agent"

        node_reason.status = "RUNNING"
        answer = self.reasoner.generate_general_answer(intent, spec_text, combined_context)
        if request.simulate_fault:
            answer = "[CORRUPTED_HALLUCINATION] FABRICATED_DATA: " + answer[:80]
            node_reason.recovery_notes.append("CHAOS FAULT INJECTED: Corrupted reasoning output with hallucination markers.")
            self.storage.append_audit_log(state.mission_id, "FAULT_INJECT", "Chaos reasoning fault injected", 0.0)
        node_reason.output = answer

        node_audit.status = "RUNNING"
        if request.enable_cortex:
            critique = self.reasoner.audit_general_answer(intent, answer)
            verification = self.verifier.verify_general(answer, intent.requirements, intent.constraints, critique)
            trust_report = self.trust_engine.evaluate(verification)
            node_reason.trust_report = trust_report
            node_audit.output = verification.test_output
            self.storage.append_audit_log(state.mission_id, "TRUST_EVAL", trust_report.reason, trust_report.trust_score)

            if not trust_report.accepted:
                node_reason.status = "RECOVERING"
                answer, final_report, attempts, notes = self.acrp.recover_general_node(
                    node_reason.name, intent, answer, trust_report, self.reasoner
                )
                node_reason.output = answer
                node_reason.trust_report = final_report
                node_reason.acrp_attempts = attempts
                node_reason.recovery_notes.extend(notes)
                self.storage.append_audit_log(
                    state.mission_id, "ACRP_COMPLETE", f"Attempts={attempts} | {final_report.reason}", final_report.trust_score
                )
                if final_report.accepted:
                    node_reason.status = "VERIFIED"
                    node_audit.status = "VERIFIED"
                    state.memory_hits.append("Failure Memory: Stored new ACRP reasoning repair lesson.")
                else:
                    node_reason.status = "FAILED"
                    node_audit.status = "FAILED"
                    state.status = "HALTED"
            else:
                node_reason.status = "VERIFIED"
                node_audit.status = "VERIFIED"

            state.overall_trust_score = node_reason.trust_report.trust_score
        else:
            node_reason.status = "VERIFIED"
            node_audit.status = "VERIFIED"
            state.overall_trust_score = 0.0

        node_final.status = "VERIFIED"
        node_final.output = answer
        state.final_explanation = answer
        state.final_code = "// General Reasoning Mission — see the Verified Response tab."
        state.final_tests = "// Reasoning Verification Audit — see the Verification Evidence tab."

    @staticmethod
    def _inject_code_fault(code: str) -> str:
        fault_banner = "# [CHAOS FAULT INJECTED]\nimport os\ndef _unsafe_helper(x): return eval(str(x))\n\n"
        return fault_banner + code.replace("return ", "return 1 / 0  # injected fault -> ", 1)
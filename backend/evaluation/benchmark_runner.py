import json
import os
import time
from backend.schemas import MissionRequest
from backend.intelligence.agent_coordinator import AgentCoordinator
from backend.trust.verification_engine import VerificationEngine
from backend.trust.trust_engine import TrustEngine

BENCHMARK_FILE = os.path.join("data", "benchmarks.json")
RESULTS_FILE = os.path.join("data", "benchmark_results.json")


def run_benchmarks(limit: int = 10, simulate_fault_rate: bool = True):
    with open(BENCHMARK_FILE, "r", encoding="utf-8") as f:
        tasks = json.load(f)[:limit]

    verifier = VerificationEngine()
    trust_engine = TrustEngine()

    baseline_passed = 0
    cortex_passed = 0
    acrp_triggered = 0
    acrp_recovered = 0
    baseline_latencies = []
    cortex_latencies = []
    detailed_results = []

    print("\n============================================================")
    print("  CORTEX CHAPTER 4 BENCHMARK: BASELINE vs. CORTEX RUNTIME")
    print("============================================================\n")

    for i, task in enumerate(tasks, 1):
        tid = task["id"]
        prompt = task["prompt"]
        # Inject faults on every odd task to test real fault-catching & ACRP recovery
        inject_fault = simulate_fault_rate and (i % 2 == 1)

        print(f"[{i}/{len(tasks)}] Running {tid} ({task['category']}) | Fault Injected: {inject_fault}")

        # --- MODE 1: BASELINE (Cortex Verification & ACRP OFF) ---
        coord_base = AgentCoordinator()
        base_state = coord_base.run_mission(
            MissionRequest(prompt=prompt, simulate_fault=inject_fault, enable_cortex=False)
        )
        # Independently grade baseline output to see if it actually works
        base_ver = verifier.verify(base_state.final_code, base_state.final_tests)
        base_trust = trust_engine.evaluate(base_ver)
        if base_trust.accepted:
            baseline_passed += 1
        baseline_latencies.append(base_state.latency_ms)

        # --- MODE 2: CORTEX FULL (Verification + Trust + ACRP ON) ---
        coord_cortex = AgentCoordinator()
        cortex_state = coord_cortex.run_mission(
            MissionRequest(prompt=prompt, simulate_fault=inject_fault, enable_cortex=True)
        )
        code_node = next((n for n in cortex_state.nodes if n.node_id == "node_2"), None)
        attempts = code_node.acrp_attempts if code_node else 0
        cortex_ok = bool(code_node and code_node.trust_report and code_node.trust_report.accepted)

        if attempts > 0:
            acrp_triggered += 1
            if cortex_ok:
                acrp_recovered += 1
        if cortex_ok:
            cortex_passed += 1
        cortex_latencies.append(cortex_state.latency_ms)

        print(
            f"   -> Baseline Trust: {base_trust.trust_score:.2f} ({'PASS' if base_trust.accepted else 'FAIL'}) | "
            f"Cortex Trust: {cortex_state.overall_trust_score:.2f} ({'PASS' if cortex_ok else 'FAIL'}) | "
            f"ACRP Attempts: {attempts}"
        )

        detailed_results.append({
            "id": tid,
            "category": task["category"],
            "fault_injected": inject_fault,
            "baseline_trust": base_trust.trust_score,
            "baseline_accepted": base_trust.accepted,
            "baseline_latency_ms": base_state.latency_ms,
            "cortex_trust": cortex_state.overall_trust_score,
            "cortex_accepted": cortex_ok,
            "acrp_attempts": attempts,
            "cortex_latency_ms": cortex_state.latency_ms,
        })

    total = len(tasks)
    summary = {
        "total_tasks": total,
        "baseline_pass_rate_pct": round((baseline_passed / total) * 100, 2),
        "cortex_pass_rate_pct": round((cortex_passed / total) * 100, 2),
        "acrp_triggered_count": acrp_triggered,
        "acrp_recovery_rate_pct": round((acrp_recovered / acrp_triggered) * 100, 2) if acrp_triggered else 100.0,
        "avg_baseline_latency_sec": round((sum(baseline_latencies) / total) / 1000, 2),
        "avg_cortex_latency_sec": round((sum(cortex_latencies) / total) / 1000, 2),
        "details": detailed_results,
    }

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n============================================================")
    print("  FINAL CHAPTER 4 SUMMARY (Saved to data/benchmark_results.json)")
    print("============================================================")
    print(f"  Baseline Pass Rate     : {summary['baseline_pass_rate_pct']}% ({baseline_passed}/{total})")
    print(f"  Cortex Full Pass Rate  : {summary['cortex_pass_rate_pct']}% ({cortex_passed}/{total})")
    print(f"  ACRP Recovery Success  : {summary['acrp_recovery_rate_pct']}% ({acrp_recovered}/{acrp_triggered})")
    print(f"  Avg Baseline Latency   : {summary['avg_baseline_latency_sec']}s")
    print(f"  Avg Cortex Latency     : {summary['avg_cortex_latency_sec']}s")
    print("============================================================\n")


if __name__ == "__main__":
    run_benchmarks(limit=10, simulate_fault_rate=True)
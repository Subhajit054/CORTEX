import hashlib
from typing import Dict, Any
from backend.adapters.storage_adapter import StorageAdapter


class ObservabilityTracer:
    """Provides system-wide metrics and SHA-256 audit chain integrity verification."""

    def __init__(self, storage: StorageAdapter):
        self.storage = storage

    def verify_audit_chain(self) -> Dict[str, Any]:
        """Recomputes every SHA-256 hash in the audit log to verify zero tampering."""
        rows = self.storage.execute_query("SELECT * FROM audit_logs ORDER BY id ASC")
        if not rows:
            return {"valid": True, "total_records": 0, "message": "Audit chain is empty."}

        expected_prev = "GENESIS_CORTEX_0000"
        for row in rows:
            if row["prev_hash"] != expected_prev:
                return {
                    "valid": False,
                    "total_records": len(rows),
                    "broken_at_id": row["id"],
                    "message": f"Chain broken at record ID {row['id']} (prev_hash mismatch).",
                }

            payload = (
                f"{row['prev_hash']}|{row['mission_id']}|{row['stage']}|"
                f"{row['event_summary']}|{row['trust_score']:.4f}|{row['created_at']}"
            )
            recomputed = hashlib.sha256(payload.encode("utf-8")).hexdigest()
            if recomputed != row["record_hash"]:
                return {
                    "valid": False,
                    "total_records": len(rows),
                    "broken_at_id": row["id"],
                    "message": f"Tampering detected at record ID {row['id']} (hash mismatch).",
                }
            expected_prev = row["record_hash"]

        return {
            "valid": True,
            "total_records": len(rows),
            "latest_hash": expected_prev,
            "message": f"All {len(rows)} audit records verified intact (SHA-256 chain valid).",
        }

    def get_system_metrics(self) -> Dict[str, Any]:
        missions = self.storage.execute_query("SELECT trust_score, status FROM episodic_memory")
        failures = self.storage.execute_query("SELECT COUNT(*) as cnt FROM failure_memory")
        procedures = self.storage.execute_query("SELECT COUNT(*) as cnt FROM procedural_memory")

        total = len(missions)
        avg_trust = round(sum(m["trust_score"] for m in missions) / total, 3) if total else 0.0
        completed = sum(1 for m in missions if m["status"] == "COMPLETED")

        return {
            "total_missions": total,
            "completed_missions": completed,
            "average_trust_score": avg_trust,
            "failure_lessons_learned": failures[0]["cnt"] if failures else 0,
            "procedural_patterns_saved": procedures[0]["cnt"] if procedures else 0,
        }
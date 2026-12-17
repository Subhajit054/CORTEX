from datetime import datetime
from typing import List, Dict, Any
from backend.adapters.storage_adapter import StorageAdapter

STOP_WORDS = {
    "write", "create", "make", "build", "python", "function", "code", "script",
    "program", "with", "that", "from", "into", "this", "using", "handle", "safely"
}


class CognitiveMemoryEngine:
    """Manages Episodic, Semantic, Procedural, and Failure Memory."""

    def __init__(self, storage: StorageAdapter):
        self.storage = storage

    # --- 1. SEMANTIC MEMORY (Rules & Constraints) ---
    def get_semantic_rules(self) -> List[str]:
        rows = self.storage.execute_query("SELECT rule_text FROM semantic_memory")
        return [r["rule_text"] for r in rows]

    # --- 2. PROCEDURAL MEMORY (Verified Reusable Patterns) ---
    def save_procedural_pattern(self, objective: str, code_pattern: str, trust_score: float):
        if trust_score < 0.85:
            return
        self.storage.execute_query(
            """
            INSERT INTO procedural_memory (objective, code_pattern, trust_score, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (objective, code_pattern, trust_score, datetime.utcnow().isoformat()),
        )

    def search_procedural_memory(self, query: str, limit: int = 1) -> List[Dict[str, Any]]:
        keywords = {
            w.lower().strip("(),.?") for w in query.split()
            if len(w) > 3 and w.lower().strip("(),.?") not in STOP_WORDS
        }
        if not keywords:
            return []

        rows = self.storage.execute_query(
            "SELECT objective, code_pattern, trust_score FROM procedural_memory ORDER BY id DESC LIMIT 20"
        )
        matches = []
        for r in rows:
            obj_words = {
                w.lower().strip("(),.?") for w in r["objective"].split()
                if len(w) > 3 and w.lower().strip("(),.?") not in STOP_WORDS
            }
            # Only match if at least 2 real domain keywords overlap (or exact single-topic match)
            overlap = len(keywords.intersection(obj_words))
            if overlap >= min(2, len(keywords)):
                matches.append(r)
            if len(matches) >= limit:
                break
        return matches

    # --- 3. FAILURE MEMORY (Past Errors & ACRP Fixes) ---
    def save_failure_lesson(self, error_signature: str, fix_strategy: str, node_name: str):
        self.storage.execute_query(
            """
            INSERT INTO failure_memory (error_signature, fix_strategy, node_name, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (error_signature[:300], fix_strategy[:500], node_name, datetime.utcnow().isoformat()),
        )

    def search_failure_memory(self, error_text: str, limit: int = 2) -> List[Dict[str, Any]]:
        keywords = {
            w.lower().strip("(),.?") for w in error_text.split()
            if len(w) > 3 and w.lower().strip("(),.?") not in STOP_WORDS
        }
        rows = self.storage.execute_query(
            "SELECT error_signature, fix_strategy, node_name FROM failure_memory ORDER BY id DESC LIMIT 25"
        )
        matches = []
        for r in rows:
            sig = r["error_signature"].lower()
            if any(k in sig for k in keywords):
                matches.append(r)
            if len(matches) >= limit:
                break
        return matches

    # --- 4. EPISODIC MEMORY (Mission History) ---
    def save_episodic_mission(self, mission_id: str, prompt: str, domain: str, trust_score: float, status: str):
        self.storage.execute_query(
            """
            INSERT INTO episodic_memory (mission_id, prompt, domain, trust_score, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (mission_id, prompt, domain, trust_score, status, datetime.utcnow().isoformat()),
        )

    def get_memory_summary(self) -> Dict[str, Any]:
        return {
            "episodic": self.storage.execute_query("SELECT * FROM episodic_memory ORDER BY id DESC LIMIT 10"),
            "semantic": self.storage.execute_query("SELECT * FROM semantic_memory ORDER BY id DESC LIMIT 10"),
            "procedural": self.storage.execute_query("SELECT id, objective, trust_score, created_at FROM procedural_memory ORDER BY id DESC LIMIT 10"),
            "failure": self.storage.execute_query("SELECT * FROM failure_memory ORDER BY id DESC LIMIT 10"),
        }
import os
import sqlite3
import hashlib
from datetime import datetime
from typing import List, Dict, Any

DB_PATH = os.path.join("data", "cortex.db")


class StorageAdapter:
    """Abstracts SQLite persistence and SHA-256 tamper-proof audit logging."""

    def __init__(self, db_path: str = DB_PATH):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._connect() as conn:
            cur = conn.cursor()

            # 1. Episodic Memory: Past missions and outcomes
            cur.execute("""
                CREATE TABLE IF NOT EXISTS episodic_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    mission_id TEXT,
                    prompt TEXT,
                    domain TEXT,
                    trust_score REAL,
                    status TEXT,
                    created_at TEXT
                )
            """)

            # 2. Semantic Memory: Security rules & domain knowledge
            cur.execute("""
                CREATE TABLE IF NOT EXISTS semantic_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT UNIQUE,
                    rule_text TEXT,
                    created_at TEXT
                )
            """)

            # 3. Procedural Memory: Verified reusable code patterns
            cur.execute("""
                CREATE TABLE IF NOT EXISTS procedural_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    objective TEXT,
                    code_pattern TEXT,
                    trust_score REAL,
                    created_at TEXT
                )
            """)

            # 4. Failure Memory: Past errors & ACRP fixes
            cur.execute("""
                CREATE TABLE IF NOT EXISTS failure_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    error_signature TEXT,
                    fix_strategy TEXT,
                    node_name TEXT,
                    created_at TEXT
                )
            """)

            # 5. Tamper-Proof SHA-256 Audit Chain
            cur.execute("""
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    mission_id TEXT,
                    stage TEXT,
                    event_summary TEXT,
                    trust_score REAL,
                    prev_hash TEXT,
                    record_hash TEXT,
                    created_at TEXT
                )
            """)

            # Seed default security rules into Semantic Memory
            default_rules = [
                ("no_eval_exec", "Never use eval(), exec(), or os.system() in generated Python code."),
                ("input_validation", "Always validate None, empty, zero, and negative edge cases."),
                ("type_safety", "Use clear Python type hints and docstrings for all functions."),
            ]
            now = datetime.utcnow().isoformat()
            for topic, rule in default_rules:
                cur.execute(
                    "INSERT OR IGNORE INTO semantic_memory (topic, rule_text, created_at) VALUES (?, ?, ?)",
                    (topic, rule, now),
                )
            conn.commit()

    def append_audit_log(self, mission_id: str, stage: str, event_summary: str, trust_score: float = 0.0) -> str:
        """Appends a cryptographically chained audit record (SHA-256)."""
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT record_hash FROM audit_logs ORDER BY id DESC LIMIT 1")
            row = cur.fetchone()
            prev_hash = row["record_hash"] if row else "GENESIS_CORTEX_0000"

            payload = f"{prev_hash}|{mission_id}|{stage}|{event_summary}|{trust_score:.4f}|{now}"
            record_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

            cur.execute(
                """
                INSERT INTO audit_logs (mission_id, stage, event_summary, trust_score, prev_hash, record_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (mission_id, stage, event_summary, trust_score, prev_hash, record_hash, now),
            )
            conn.commit()
            return record_hash

    def get_audit_logs(self, mission_id: str | None = None, limit: int = 30) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            if mission_id:
                cur.execute(
                    "SELECT * FROM audit_logs WHERE mission_id = ? ORDER BY id DESC LIMIT ?",
                    (mission_id, limit),
                )
            else:
                cur.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(r) for r in cur.fetchall()]

    def execute_query(self, query: str, params: tuple = ()) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(query, params)
            conn.commit()
            return [dict(r) for r in cur.fetchall()] if cur.description else []
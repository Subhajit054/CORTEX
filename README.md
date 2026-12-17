# CORTEX: Trust-Centric Cognitive Runtime Architecture for Agentic AI Systems

Cortex is a modular, vendor-agnostic cognitive middleware runtime that sits between user applications and AI models (LLMs/SLMs). Instead of trusting raw model outputs, Cortex enforces deterministic verification, evidence-based trust scoring, stage-level self-healing via the **Adaptive Cognitive Recovery Protocol (ACRP)**, 4-part persistent cognitive memory, and a SHA-256 tamper-proof audit chain.

## Technology Stack (5-Layer Architecture)
| Layer | Technologies | Modules |
| :--- | :--- | :--- |
| **1. Cognitive Intelligence** | Python 3.11+, FastAPI, Pydantic | `intent_engine.py`, `mission_planner.py`, `agent_coordinator.py`, `reasoning_engine.py` |
| **2. Cognitive Trust** | Python `ast`, `pytest` Subprocess Sandbox | `verification_engine.py`, `trust_engine.py` |
| **3. Adaptive Recovery** | Bounded Stage-Level Repair Loop | `acrp.py` |
| **4. Cognitive Memory & RAG** | SQLite (4-Store Schema) + Local Knowledge Base | `cognitive_memory.py`, `knowledge_engine.py` |
| **5. Infrastructure & Observability** | Gemini API, Ollama, SHA-256 Hash Chain, Docker | `model_adapter.py`, `storage_adapter.py`, `tracer.py`, `Dockerfile` |

## Quick Start
```bash
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
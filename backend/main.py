import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from backend.schemas import MissionRequest
from backend.intelligence.agent_coordinator import AgentCoordinator
from backend.adapters.storage_adapter import StorageAdapter
from backend.memory.cognitive_memory import CognitiveMemoryEngine
from backend.observability.tracer import ObservabilityTracer

app = FastAPI(
    title="Cortex Cognitive Runtime API",
    description="Trust-Centric Cognitive Runtime Architecture with ACRP",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

storage = StorageAdapter()
memory_engine = CognitiveMemoryEngine(storage)
tracer = ObservabilityTracer(storage)


@app.get("/api/health")
def health_check():
    return {"status": "online", "runtime": "Cortex v1.0"}


@app.post("/api/run")
def run_mission(request: MissionRequest):
    try:
        coordinator = AgentCoordinator(provider=request.provider)
        state = coordinator.run_mission(request)
        return state.model_dump()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/memory")
def get_memory():
    return memory_engine.get_memory_summary()


@app.get("/api/audit")
def get_audit_logs(mission_id: str | None = None, limit: int = 30):
    return {"logs": storage.get_audit_logs(mission_id=mission_id, limit=limit)}


@app.get("/api/audit/verify")
def verify_audit_chain():
    return tracer.verify_audit_chain()


@app.get("/api/metrics")
def get_system_metrics():
    return tracer.get_system_metrics()


# Serve Frontend Dashboard
frontend_dir = os.path.join(os.getcwd(), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

    @app.get("/")
    def serve_dashboard():
        return FileResponse(os.path.join(frontend_dir, "index.html"))
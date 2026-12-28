"""FastAPI cloud agent service."""
from datetime import datetime
from functools import partial
from typing import Dict, List, Optional

from fastapi import FastAPI, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from cloud.rag_agent import ReActAgent

app = FastAPI(title="AgentPV Cloud Agent", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize agent from environment variables.
agent = ReActAgent(use_local_llm=True)


class AlertSchema(BaseModel):
    """Matches the edge alert interface contract"""
    timestamp: str
    system_id: str
    system_type: str  # "PV" or "BESS"
    fault_class: str
    severity: str  # "monitor", "warning", "critical"
    confidence: float
    sensor_snapshot: Dict
    event_id: Optional[str] = None
    sensor_units: Dict = Field(default_factory=dict)
    feature_order: List[str] = Field(default_factory=list)
    window_size: Optional[int] = None
    sensor_window: List[Dict] = Field(default_factory=list)
    model_backend: Optional[str] = None


async def _build_recommendation(
    alert: AlertSchema,
    llm_timeout: Optional[float] = None,
) -> Dict:
    """Process an alert through the blocking agent in a worker thread."""
    alert_dict = alert.model_dump()
    recommendation = await run_in_threadpool(
        partial(agent.process_alert, alert_dict, llm_timeout_override=llm_timeout)
    )

    recommendation["processed_at"] = datetime.now().isoformat()
    recommendation["alert_summary"] = {
        "system_id": alert.system_id,
        "fault_class": alert.fault_class,
        "severity": alert.severity,
    }
    return recommendation


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "agent",
        "llm_available": agent.use_local_llm,
        "llm_status": agent.llm_status,
    }

@app.post("/recommend")
async def get_recommendation(
    alert: AlertSchema,
    llm_timeout: Optional[float] = Query(
        default=None,
        ge=1.0,
        le=20.0,
        description="Optional per-request LLM timeout for demo mode.",
    ),
):
    """Process alert and return recommendation"""
    return await _build_recommendation(alert, llm_timeout=llm_timeout)


@app.post("/batch_recommend")
async def batch_recommendation(alerts: List[AlertSchema]):
    """Process multiple alerts"""
    results = []
    for alert in alerts:
        result = await _build_recommendation(alert)
        results.append(result)
    
    return {"processed": len(results), "recommendations": results}

@app.get("/tools/knowledge/{query}")
async def search_knowledge(query: str, top_k: int = 3):
    """Direct knowledge base search (for dashboard)"""
    from cloud.tools import get_tools
    tools = get_tools()
    results = tools.retrieve_knowledge(query, top_k)
    return {"query": query, "results": results}

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8002)

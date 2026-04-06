from fastapi import FastAPI
from pydantic import BaseModel

from app.config import settings
from services.auth import groww_oauth_manager
from services.mcp_runtime import groww_mcp_client
from services.workflow import MonitorController, run_productivity_demo


app = FastAPI(title="Multi-Agent Trading System API")
monitor_controller = MonitorController()


@app.on_event("startup")
async def startup_event() -> None:
    if settings.auto_start_monitor:
        await monitor_controller.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    await groww_mcp_client.close()


class ManualTokenRequest(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int | None = None


class DemoWorkflowRequest(BaseModel):
    request: str


@app.get("/")
async def root():
    return {
        "project": "Multi-Agent Workflow API",
        "demo_use_case": "trading operations",
        "problem_statement": (
            "Build a multi-agent AI system that helps users manage tasks, schedules, "
            "and information by interacting with multiple tools and data sources."
        ),
        "core_requirements": {
            "primary_agent_with_sub_agents": True,
            "structured_database_storage": True,
            "multiple_mcp_tool_integrations": True,
            "multi_step_workflows": True,
            "api_based_deployment": True,
        },
        "primary_agent": "Workflow_Coordinator",
        "sub_agents": ["Market_Scout", "Risk_Manager", "Alert_Notifier"],
        "available_mcp_integrations": {
            "broker_data": bool(settings.groww_mcp_url),
            "tasks": bool(settings.tasks_mcp_url),
            "calendar": bool(settings.calendar_mcp_url),
            "notes": bool(settings.notes_mcp_url),
        },
        "key_endpoints": [
            "/health",
            "/api/hackathon/summary",
            "/api/auth/status",
            "/api/auth/login",
            "/api/auth/token",
            "/api/demo/personal-ops",
            "/api/monitor/run-once",
        ],
    }


@app.get("/health")
async def healthcheck():
    return {
        "status": "ok",
        "monitor_running": monitor_controller.running,
        "monitor_interval_seconds": settings.monitor_interval_seconds,
        "auto_start_monitor": settings.auto_start_monitor,
        "groww_mcp_url": settings.groww_mcp_url,
        "groww_oauth_status": groww_oauth_manager.status(),
        "tasks_mcp_enabled": bool(settings.tasks_mcp_url),
        "calendar_mcp_enabled": bool(settings.calendar_mcp_url),
        "notes_mcp_enabled": bool(settings.notes_mcp_url),
        "notification_channels": {
            "gmail_enabled": bool(settings.google_tool_client_id and settings.google_tool_client_secret),
            "alert_notification_email": settings.alert_notification_email,
        },
    }


@app.get("/api/hackathon/summary")
async def hackathon_summary():
    return {
        "problem_statement": (
            "Build a multi-agent AI system that helps users manage tasks, schedules, "
            "and information by interacting with multiple tools and data sources."
        ),
        "goal": "Demonstrate coordination between agents, tools, and data to complete real-world workflows.",
        "submission_mapping": {
            "primary_agent": "Workflow_Coordinator",
            "sub_agents": ["Market_Scout", "Risk_Manager", "Alert_Notifier"],
            "database_collections": [
                "PostMortemInsights",
                "TradeSuggestions",
                "WorkflowRuns",
                "FeatureSnapshots",
            ],
            "mcp_integrations": [
                "Groww MCP",
                "Tasks MCP (optional)",
                "Calendar MCP (optional)",
                "Notes MCP (optional)",
            ],
            "workflow_steps": [
                "Coordinator sets workflow intent",
                "Collector gathers tool evidence",
                "Scout analyzes structured evidence",
                "Risk manager validates the recommendation",
                "Notifier dispatches the final alert",
                "Audit data is persisted for later retrieval",
            ],
            "deployment": "FastAPI",
        },
        "demo_scenario": (
            "The current implementation demonstrates the pattern using trading operations, "
            "while the same architecture can orchestrate task, schedule, and note workflows."
        ),
    }


@app.get("/api/auth/status")
async def auth_status():
    return {
        "groww_oauth_status": groww_oauth_manager.status(),
    }


@app.post("/api/auth/login")
async def auth_login():
    return {
        "groww_oauth_status": groww_oauth_manager.login(),
    }


@app.post("/api/auth/token")
async def auth_token(request: ManualTokenRequest):
    return {
        "groww_oauth_status": groww_oauth_manager.set_token(
            access_token=request.access_token,
            token_type=request.token_type,
            expires_in=request.expires_in,
        ),
    }


@app.post("/api/demo/personal-ops")
async def demo_personal_ops(request: DemoWorkflowRequest):
    return await run_productivity_demo(request.request)


@app.post("/api/monitor/start")
async def start_monitoring_loop():
    started = await monitor_controller.start()
    return {
        "status": "started" if started else "already_running",
        "monitor_interval_seconds": settings.monitor_interval_seconds,
    }


@app.post("/api/monitor/stop")
async def stop_monitoring_loop():
    stopped = await monitor_controller.stop()
    return {"status": "stopped" if stopped else "not_running"}


@app.post("/api/monitor/run-once")
async def trigger_single_monitor_cycle():
    return await monitor_controller.run_single_cycle()


@app.post("/api/post-mortem")
async def trigger_post_mortem():
    return {"status": "Post-mortem analysis initiated."}

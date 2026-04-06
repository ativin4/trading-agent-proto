from google.adk.agents import LlmAgent

from agents.prompts import (
    COORDINATOR_SYSTEM_PROMPT,
    KNOWLEDGE_RECORDER_PROMPT,
    NOTIFIER_SYSTEM_PROMPT,
    PRODUCTIVITY_COORDINATOR_PROMPT,
    RISK_SYSTEM_PROMPT,
    SCOUT_SYSTEM_PROMPT,
    TASK_SCHEDULER_PROMPT,
)
from app.config import settings
from db.schema import RiskDecision, ScoutObservation, WorkflowIntent
from integrations.mcp_clients import get_coordinator_mcp_toolsets, get_gmail_notification_toolsets

coordinator_mcp_toolsets = get_coordinator_mcp_toolsets()
gmail_notification_toolsets = get_gmail_notification_toolsets()

scout_agent = LlmAgent(
    name="Market_Scout",
    model="gemini-2.5-flash-lite",
    instruction=SCOUT_SYSTEM_PROMPT.format(
        injected_lessons_learned="Runtime lessons will be supplied in the user message for each cycle."
    ),
    tools=[],
    output_schema=ScoutObservation,
)

risk_manager_agent = LlmAgent(
    name="Risk_Manager",
    model="gemini-2.5-flash-lite",
    instruction=RISK_SYSTEM_PROMPT,
    output_schema=RiskDecision,
)

notifier_agent = LlmAgent(
    name="Alert_Notifier",
    model="gemini-2.5-flash-lite",
    instruction=NOTIFIER_SYSTEM_PROMPT.format(
        alert_notification_email=settings.alert_notification_email or "the configured alert recipient"
    ),
    tools=gmail_notification_toolsets,
)

task_scheduler_agent = LlmAgent(
    name="Task_Scheduler",
    model="gemini-2.5-flash-lite",
    instruction=TASK_SCHEDULER_PROMPT,
    tools=coordinator_mcp_toolsets,
)

knowledge_recorder_agent = LlmAgent(
    name="Knowledge_Recorder",
    model="gemini-2.5-flash-lite",
    instruction=KNOWLEDGE_RECORDER_PROMPT,
    tools=coordinator_mcp_toolsets,
)

coordinator_agent = LlmAgent(
    name="Workflow_Coordinator",
    model="gemini-2.5-flash-lite",
    instruction=COORDINATOR_SYSTEM_PROMPT,
    tools=coordinator_mcp_toolsets,
    sub_agents=[scout_agent, risk_manager_agent, notifier_agent],
    output_schema=WorkflowIntent,
)

productivity_coordinator_agent = LlmAgent(
    name="PersonalOps_Coordinator",
    model="gemini-2.5-flash-lite",
    instruction=PRODUCTIVITY_COORDINATOR_PROMPT,
    tools=coordinator_mcp_toolsets,
    sub_agents=[task_scheduler_agent, knowledge_recorder_agent],
)

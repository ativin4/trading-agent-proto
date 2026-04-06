# Multi-Agent Workflow API

This project is a hackathon-ready, API-based multi-agent system that demonstrates how a primary agent can coordinate specialist sub-agents, MCP tools, and structured storage to complete a real workflow.

The current demo scenario is trading operations, but the architecture is intentionally broader: the coordinator can combine market data, tasks, calendar context, and notes to decide what should happen next and persist the full workflow for audit and reuse.

## Problem Statement

Build a multi-agent AI system that helps users manage tasks, schedules, and information by interacting with multiple tools and data sources.

## Goal

Demonstrate coordination between agents, tools, and data to complete real-world workflows.

## Hackathon Fit

This repo satisfies the stated requirements directly:

1. Implement a primary agent coordinating one or more sub-agents.
   The `Workflow_Coordinator` is the top-level agent and delegates to `Market_Scout`, `Risk_Manager`, and `Alert_Notifier`.

2. Store and retrieve structured data from a database.
   Firestore is used to read lessons learned and persist workflow runs, suggestions, and normalized feature snapshots.

3. Integrate multiple tools via MCP.
   The system supports Groww MCP plus optional Tasks, Calendar, and Notes MCP integrations.

4. Handle multi-step workflows and task execution.
   Each run moves through coordination, tool collection, specialist analysis, risk validation, notification, and persistence.

5. Deploy as an API-based system.
   FastAPI exposes health, auth, hackathon summary, and monitoring endpoints.

## Architecture

Primary agent:
- `Workflow_Coordinator`

Sub-agents:
- `Market_Scout`
- `Risk_Manager`
- `Alert_Notifier`

Structured storage:
- `PostMortemInsights`
- `TradeSuggestions`
- `WorkflowRuns`
- `FeatureSnapshots`

MCP integrations:
- Groww MCP
- Tasks MCP
- Calendar MCP
- Notes MCP

## Demo Workflow

1. The coordinator decides whether a workflow cycle should run.
2. The collector gathers evidence from MCP tools.
3. The scout reviews the structured evidence packet.
4. Deterministic features are computed from the scout output.
5. The risk manager validates whether action is justified.
6. The notifier sends the user-facing alert when thresholds are met.
7. The entire run is stored for future retrieval and analysis.

## Why This Is A Strong Demo

- It shows real coordination between a primary agent and multiple specialists.
- It uses MCP tools as live system dependencies rather than mock function calls.
- It persists structured outputs so the workflow is auditable and reusable.
- It exposes an API judges can test immediately.
- It already includes optional hooks for task, schedule, and note integrations beyond the trading demo.

## API Endpoints

- `GET /`
- `GET /health`
- `GET /api/hackathon/summary`
- `GET /api/auth/status`
- `POST /api/auth/login`
- `POST /api/auth/token`
- `POST /api/demo/personal-ops`
- `POST /api/monitor/start`
- `POST /api/monitor/stop`
- `POST /api/monitor/run-once`
- `POST /api/post-mortem`

## File Structure

```text
app/
  __init__.py
  config.py
  main.py
  run_once.py
agents/
  __init__.py
  prompts.py
  trading.py
core/
  __init__.py
  tools.py
db/
  memory.py
  schema.py
integrations/
  __init__.py
  mcp_clients.py
services/
  __init__.py
  auth.py
  groww_collector.py
  mcp_runtime.py
  quant_engine.py
  risk_engine.py
  workflow.py
main.py
requirements.txt
Dockerfile
```

## Environment

Core runtime:
- `GEMINI_API_KEY` or `GOOGLE_API_KEY`
- `TRADING_APP_NAME`
- `TRADING_APP_USER_ID`
- `MONITOR_INTERVAL_SECONDS`
- `AUTO_START_MONITOR`
- `CONFIDENCE_THRESHOLD`
- `MAX_SYMBOLS_PER_CYCLE`
- `MAX_DEEP_ANALYSIS_SYMBOLS`

Groww MCP:
- `GROWW_MCP_URL`
- `GROWW_MCP_TRANSPORT`
- `GROWW_MCP_TIMEOUT_SECONDS`
- `GROWW_MCP_SSE_URL`
- `GROWW_MCP_STDIO_COMMAND`
- `GROWW_MCP_STDIO_ARGS`

Optional MCP integrations:
- `TASKS_MCP_URL`
- `CALENDAR_MCP_URL`
- `NOTES_MCP_URL`
- `AUX_MCP_TIMEOUT_SECONDS`

Optional Groww OAuth:
- `GROWW_OAUTH_LOGIN_URL`
- `GROWW_OAUTH_GRANT_TYPE`
- `GROWW_OAUTH_CLIENT_ID`
- `GROWW_OAUTH_CLIENT_SECRET`
- `GROWW_OAUTH_USERNAME`
- `GROWW_OAUTH_PASSWORD`
- `GROWW_OAUTH_REFRESH_TOKEN`
- `GROWW_OAUTH_SCOPE`
- `GROWW_OAUTH_AUDIENCE`
- `GROWW_OAUTH_EXTRA_JSON`

Notifications:
- `GOOGLE_TOOL_CLIENT_ID`
- `GOOGLE_TOOL_CLIENT_SECRET`
- `ALERT_NOTIFICATION_EMAIL`

## Local Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Example `.env`:

```env
GEMINI_API_KEY=your-gemini-key
GOOGLE_TOOL_CLIENT_ID=your-google-oauth-client-id
GOOGLE_TOOL_CLIENT_SECRET=your-google-oauth-client-secret
ALERT_NOTIFICATION_EMAIL=your@gmail.com
MONITOR_INTERVAL_SECONDS=300
AUTO_START_MONITOR=true
```

Run one workflow cycle:

```bash
python -m app.run_once
```

To run the monitor automatically every 5 minutes when the API starts:

```bash
export MONITOR_INTERVAL_SECONDS=300
export AUTO_START_MONITOR=true
python main.py
```

To send alerts through Google's built-in Gmail toolset so they show up in the Gmail app on your phone:

```bash
export GOOGLE_TOOL_CLIENT_ID="your-google-oauth-client-id"
export GOOGLE_TOOL_CLIENT_SECRET="your-google-oauth-client-secret"
export ALERT_NOTIFICATION_EMAIL="your@gmail.com"
export MONITOR_INTERVAL_SECONDS=300
export AUTO_START_MONITOR=true
python main.py
```

The notifier agent will use ADK's built-in Gmail toolset to send the alert email. If Gmail notifications are enabled on your phone, the alert appears as a phone notification.

Demo the calendar, task, and notes workflow:

```bash
curl -X POST http://127.0.0.1:8080/api/demo/personal-ops \
  -H "Content-Type: application/json" \
  -d '{"request":"Review my calendar, identify the next important meeting, create follow-up tasks, and summarize the plan in notes."}'
```

## Submission Narrative

If you need a one-line hackathon pitch:

"An API-based multi-agent orchestration system where a coordinator agent delegates specialist reasoning, uses MCP integrations for live context, stores structured workflow state in Firestore, and completes real multi-step workflows end to end."

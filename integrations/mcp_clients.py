from google.adk.tools import MCPToolset
from google.adk.tools.google_api_tool import GmailToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams

from app.config import settings
from services.auth import groww_oauth_manager


def _build_mcp_toolset(url: str, timeout: int, *, use_groww_auth: bool = False) -> MCPToolset:
    return MCPToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=url,
            timeout=timeout,
        ),
        header_provider=(
            (lambda _readonly_context: groww_oauth_manager.get_auth_headers())
            if use_groww_auth
            else None
        ),
    )


def get_groww_mcp_toolset() -> MCPToolset:
    """
    Connects to the configured Groww MCP server.
    This server can wrap a Groww Python SDK deployment that manages
    expiring daily credentials and any static-IP broker requirements.
    """
    return _build_mcp_toolset(
        settings.groww_mcp_url,
        settings.groww_mcp_timeout_seconds,
        use_groww_auth=True,
    )


def get_coordinator_mcp_toolsets() -> list[MCPToolset]:
    """
    Returns the optional non-broker MCP toolsets exposed to the coordinator.
    Groww access is handled by the direct collector path instead.
    """
    toolsets: list[MCPToolset] = []
    if settings.tasks_mcp_url:
        toolsets.append(_build_mcp_toolset(settings.tasks_mcp_url, settings.aux_mcp_timeout_seconds))
    if settings.calendar_mcp_url:
        toolsets.append(_build_mcp_toolset(settings.calendar_mcp_url, settings.aux_mcp_timeout_seconds))
    if settings.notes_mcp_url:
        toolsets.append(_build_mcp_toolset(settings.notes_mcp_url, settings.aux_mcp_timeout_seconds))
    return toolsets


def get_gmail_notification_toolsets() -> list[GmailToolset]:
    if not settings.google_tool_client_id or not settings.google_tool_client_secret:
        return []
    return [
        GmailToolset(
            client_id=settings.google_tool_client_id,
            client_secret=settings.google_tool_client_secret,
        )
    ]

import os
from dataclasses import dataclass
from pathlib import Path
import shlex


def _load_local_env() -> None:
    env_path = Path(".env")
    if not env_path.exists():
        return
    for raw_line in env_path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        os.environ.setdefault(key, value)


_load_local_env()

if not os.getenv("GOOGLE_API_KEY") and os.getenv("GEMINI_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("TRADING_APP_NAME", "trading_system")
    default_user_id: str = os.getenv("TRADING_APP_USER_ID", "system")
    monitor_interval_seconds: int = int(os.getenv("MONITOR_INTERVAL_SECONDS", "300"))
    auto_start_monitor: bool = os.getenv("AUTO_START_MONITOR", "false").lower() in {"1", "true", "yes", "on"}
    confidence_threshold: int = int(os.getenv("CONFIDENCE_THRESHOLD", "75"))
    max_symbols_per_cycle: int = int(os.getenv("MAX_SYMBOLS_PER_CYCLE", "5"))
    max_deep_analysis_symbols: int = int(os.getenv("MAX_DEEP_ANALYSIS_SYMBOLS", "2"))
    groww_mcp_url: str = os.getenv("GROWW_MCP_URL", "https://mcp.groww.in/mcp")
    groww_mcp_timeout_seconds: int = int(os.getenv("GROWW_MCP_TIMEOUT_SECONDS", "120"))
    groww_mcp_transport: str = os.getenv("GROWW_MCP_TRANSPORT", "sse")
    groww_mcp_stdio_command: str = os.getenv("GROWW_MCP_STDIO_COMMAND", "npx")
    groww_mcp_stdio_args_raw: str = os.getenv("GROWW_MCP_STDIO_ARGS", "")
    groww_mcp_sse_url: str | None = os.getenv("GROWW_MCP_SSE_URL", "https://mcp.groww.in/sse")
    groww_oauth_login_url: str | None = os.getenv("GROWW_OAUTH_LOGIN_URL")
    groww_oauth_grant_type: str = os.getenv("GROWW_OAUTH_GRANT_TYPE", "client_credentials")
    groww_oauth_client_id: str | None = os.getenv("GROWW_OAUTH_CLIENT_ID")
    groww_oauth_client_secret: str | None = os.getenv("GROWW_OAUTH_CLIENT_SECRET")
    groww_oauth_username: str | None = os.getenv("GROWW_OAUTH_USERNAME")
    groww_oauth_password: str | None = os.getenv("GROWW_OAUTH_PASSWORD")
    groww_oauth_refresh_token: str | None = os.getenv("GROWW_OAUTH_REFRESH_TOKEN")
    groww_oauth_scope: str | None = os.getenv("GROWW_OAUTH_SCOPE")
    groww_oauth_audience: str | None = os.getenv("GROWW_OAUTH_AUDIENCE")
    groww_oauth_extra_json: str | None = os.getenv("GROWW_OAUTH_EXTRA_JSON")
    tasks_mcp_url: str | None = os.getenv("TASKS_MCP_URL")
    calendar_mcp_url: str | None = os.getenv("CALENDAR_MCP_URL")
    notes_mcp_url: str | None = os.getenv("NOTES_MCP_URL")
    aux_mcp_timeout_seconds: int = int(os.getenv("AUX_MCP_TIMEOUT_SECONDS", "60"))
    google_tool_client_id: str | None = os.getenv("GOOGLE_TOOL_CLIENT_ID")
    google_tool_client_secret: str | None = os.getenv("GOOGLE_TOOL_CLIENT_SECRET")
    alert_notification_email: str | None = os.getenv("ALERT_NOTIFICATION_EMAIL")


settings = Settings()
groww_mcp_stdio_args = shlex.split(settings.groww_mcp_stdio_args_raw) if settings.groww_mcp_stdio_args_raw else []

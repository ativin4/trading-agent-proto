from google.adk.tools import FunctionTool
from typing import Dict, Any
import json
import urllib.error
import urllib.request

from app.config import settings


def calculate_spread_percentage(current_price: float, stop_loss: float) -> Dict[str, Any]:
    """
    Calculates the exact percentage difference between the current price and the active stop loss.
    Use this tool for all financial spread calculations to avoid mathematical hallucinations.
    """
    try:
        spread = ((current_price - stop_loss) / current_price) * 100
        return {
            "status": "success",
            "spread_percentage": round(spread, 4),
            "operation": f"(({current_price} - {stop_loss}) / {current_price}) * 100",
        }
    except ZeroDivisionError:
        return {"status": "error", "error_message": "Current price cannot be zero."}
    except Exception as exc:
        return {"status": "error", "error_message": str(exc)}


def dispatch_urgent_alert(message: str, ticker: str) -> Dict[str, str]:
    """
    Dispatches a high-priority trading alert to the user.
    This does not place or modify any broker orders.
    """
    rendered_message = f"URGENT ALERT [{ticker}]: {message}"
    delivery_results: list[str] = []

    if settings.ntfy_topic:
        ntfy_url = f"{settings.ntfy_server_url.rstrip('/')}/{settings.ntfy_topic}"
        request = urllib.request.Request(
            ntfy_url,
            data=rendered_message.encode("utf-8"),
            headers={
                "Title": f"Trading Alert: {ticker}",
                "Priority": "urgent",
                "Tags": "warning,chart_with_downwards_trend",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15):
                delivery_results.append("ntfy")
        except urllib.error.URLError as exc:
            delivery_results.append(f"ntfy_error:{exc}")

    if settings.notify_webhook_url:
        payload = {"ticker": ticker, "message": message, "rendered_message": rendered_message}
        headers = {"Content-Type": "application/json"}
        if settings.notify_webhook_bearer_token:
            headers["Authorization"] = f"Bearer {settings.notify_webhook_bearer_token}"
        request = urllib.request.Request(
            settings.notify_webhook_url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15):
                delivery_results.append("webhook")
        except urllib.error.URLError as exc:
            delivery_results.append(f"webhook_error:{exc}")

    print(rendered_message)
    if not delivery_results:
        return {
            "status": "Alert printed locally. No remote notification channel configured.",
        }
    return {
        "status": "Alert dispatch attempted.",
        "channels": ", ".join(delivery_results),
    }


calculator_tool = FunctionTool(func=calculate_spread_percentage)
notify_tool = FunctionTool(func=dispatch_urgent_alert)

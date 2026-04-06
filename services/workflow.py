import asyncio
import json
import logging
import uuid
from dataclasses import asdict, is_dataclass
from typing import Any

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part
from pydantic import BaseModel

from agents import coordinator_agent, notifier_agent, productivity_coordinator_agent, risk_manager_agent, scout_agent
from app.config import settings
from db.memory import fetch_lessons_learned, log_feature_snapshot, log_suggestion, log_workflow_run
from db.schema import FeatureSnapshot, WorkflowAuditRecord
from services.groww_collector import GrowwMCPCollector
from services.quant_engine import analyse_symbol_packets
from services.risk_engine import compute_deterministic_features


logger = logging.getLogger(__name__)
groww_collector = GrowwMCPCollector()


def build_scout_message(scout_packet: dict[str, Any]) -> str:
    lessons = fetch_lessons_learned()
    lessons_text = "\n".join(f"- {lesson}" for lesson in lessons) if lessons else "- No historical lessons available yet."
    return (
        "Review this compressed evidence packet and return the single most urgent position requiring review.\n"
        "Historical lessons learned:\n"
        f"{lessons_text}\n\n"
        "Compressed scout packet:\n"
        f"{json.dumps(scout_packet)}"
    )


def build_scout_packet(collector_evidence: dict[str, Any], quant_summary: dict[str, Any]) -> dict[str, Any]:
    quant_by_symbol = {
        str(item.get("symbol", "")).upper(): item
        for item in quant_summary.get("ranked_symbols", [])
    }
    candidates = []
    for packet in collector_evidence.get("symbol_packets", [])[: settings.max_symbols_per_cycle]:
        symbol = str(packet.get("symbol", "")).upper()
        quant = quant_by_symbol.get(symbol, {})
        position = _extract_position_snapshot(packet.get("specific_position"))
        quote = _extract_quote_snapshot(packet.get("quote_depth"))
        indicators = _extract_indicator_snapshot(packet.get("historical_indicators"))
        patterns = _extract_pattern_snapshot(packet.get("candle_patterns"))
        oi = _extract_open_interest_snapshot(packet.get("open_interest"))

        candidate = {
            "ticker": packet.get("symbol"),
            "segment": packet.get("segment"),
            "exchange": packet.get("exchange"),
            "position": position,
            "quote_depth": quote,
            "technicals": indicators,
            "patterns": patterns,
            "open_interest": oi,
            "intraday_quant": {
                "setup_type": quant.get("intraday_setup_type"),
                "setup_score": quant.get("intraday_setup_score"),
                "order_flow_bias": quant.get("order_flow_bias"),
                "depth_imbalance": quant.get("depth_imbalance"),
                "liquidity_score": quant.get("liquidity_score"),
                "divergence_warning": quant.get("divergence_warning"),
                "atr": quant.get("atr"),
                "pivot": quant.get("pivot"),
                "support1": quant.get("support1"),
                "resistance1": quant.get("resistance1"),
                "above_pivot": quant.get("above_pivot"),
            },
            "supporting_tools_used": packet.get("tools_used", []),
        }
        candidates.append(candidate)

    return {
        "candidates": candidates,
        "selection_rule": (
            "Recommend a position update only when downside protection, profit protection, or structural breakdown evidence is strong. "
            "Prefer hold when signals conflict."
        ),
    }


def _extract_market_time_snapshot(payload: Any) -> dict[str, Any]:
    result = payload.get("result") if isinstance(payload, dict) else {}
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except Exception:
            result = {}
    if isinstance(result, dict) and "result" in result:
        result = result["result"]
    return result if isinstance(result, dict) else {}


def _extract_market_regime_snapshot(payload: Any) -> dict[str, Any]:
    result = payload.get("result") if isinstance(payload, dict) else {}
    records = _flatten_records(result)
    tags: dict[str, int] = {}
    for record in records:
        for key in ("bucket_type", "bucket", "filter_type", "discovery_filter_type"):
            value = record.get(key)
            if isinstance(value, str):
                tags[value] = tags.get(value, 0) + 1
    top_tags = sorted(tags.items(), key=lambda item: item[1], reverse=True)[:8]
    return {"top_tags": top_tags}


def _extract_position_snapshot(payload: Any) -> dict[str, Any]:
    record = _pick_relevant_record(payload)
    return {
        "quantity": _pick_numeric(record, "quantity", "net_quantity", "qty"),
        "average_price": _pick_numeric(record, "average_price", "avg_price", "net_price"),
        "current_price": _pick_numeric(record, "ltp", "current_price", "last_price"),
        "unrealized_pnl": _pick_numeric(record, "pnl", "unrealized_pnl", "profit_and_loss"),
        "invested_value": _pick_numeric(record, "invested_value"),
        "current_value": _pick_numeric(record, "current_value"),
        "active_stop_loss": _pick_numeric(record, "stop_loss", "active_stop_loss", "sl_price"),
    }


def _extract_quote_snapshot(payload: Any) -> dict[str, Any]:
    record = _pick_relevant_record(payload)
    bids = record.get("bids") or record.get("buy") or []
    asks = record.get("asks") or record.get("sell") or []
    best_bid = _pick_numeric(bids[0], "price", "p", "rate") if isinstance(bids, list) and bids else None
    best_ask = _pick_numeric(asks[0], "price", "p", "rate") if isinstance(asks, list) and asks else None
    total_bid_qty = _sum_levels(bids)
    total_ask_qty = _sum_levels(asks)
    total = total_bid_qty + total_ask_qty
    depth_imbalance = ((total_bid_qty - total_ask_qty) / total) if total else 0.0
    return {
        "ltp": _pick_numeric(record, "ltp", "last_price", "price", "ltpValue"),
        "intraday_price_change_pct": _pick_numeric(record, "change_pct", "percent_change", "day_change_pct"),
        "best_bid": best_bid,
        "best_ask": best_ask,
        "spread": (best_ask - best_bid) if best_bid is not None and best_ask is not None else None,
        "total_bid_qty": total_bid_qty,
        "total_ask_qty": total_ask_qty,
        "depth_imbalance": round(depth_imbalance, 4),
    }


def _extract_indicator_snapshot(payload: Any) -> dict[str, Any]:
    record = _pick_last_record(payload)
    return {
        "rsi": _pick_numeric(record, "rsi", "rsi_14"),
        "adx": _pick_numeric(record, "adx", "adx_14"),
        "atr": _pick_numeric(record, "atr", "atr_14"),
        "macd_histogram": _pick_numeric(record, "macd_histogram", "macd_hist", "macd_12_26_9_histogram"),
        "vwap": _pick_numeric(record, "vwap"),
        "supertrend": _pick_numeric(record, "supertrend"),
    }


def _extract_pattern_snapshot(payload: Any) -> list[str]:
    records = _flatten_records(payload.get("result") if isinstance(payload, dict) else payload)
    patterns = []
    for record in records[:8]:
        for key in ("pattern", "pattern_name", "name", "signal"):
            value = record.get(key)
            if isinstance(value, str) and value not in patterns:
                patterns.append(value)
                break
    return patterns[:5]


def _extract_open_interest_snapshot(payload: Any) -> dict[str, Any] | None:
    if not payload:
        return None
    record = _pick_relevant_record(payload)
    return {
        "pcr": _pick_numeric(record, "pcr", "put_call_ratio"),
        "atm_strike": _pick_numeric(record, "atm_strike", "atmStrike"),
        "max_pain": _pick_numeric(record, "max_pain", "maxPain"),
        "oi_bias": record.get("bias") or record.get("sentiment"),
    }


def _flatten_records(payload: Any) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    stack = [payload]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            records.append(current)
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)
    return records


def _pick_relevant_record(payload: Any) -> dict[str, Any]:
    result = payload.get("result") if isinstance(payload, dict) else payload
    records = _flatten_records(result)
    return max(records, key=lambda record: len(record.keys()), default={})


def _pick_last_record(payload: Any) -> dict[str, Any]:
    result = payload.get("result") if isinstance(payload, dict) else payload
    if isinstance(result, dict):
        for value in result.values():
            if isinstance(value, list) and value and isinstance(value[-1], dict):
                return value[-1]
    if isinstance(result, list) and result and isinstance(result[-1], dict):
        return result[-1]
    return _pick_relevant_record(payload)


def _pick_numeric(record: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        value = record.get(key)
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def _sum_levels(levels: Any) -> float:
    if not isinstance(levels, list):
        return 0.0
    total = 0.0
    for level in levels[:5]:
        if not isinstance(level, dict):
            continue
        qty = _pick_numeric(level, "quantity", "qty", "q")
        if qty is not None:
            total += qty
    return total


def build_audit_record(
    *,
    workflow_status: str,
    workflow_intent: dict,
    collector_evidence: dict | None,
    scout_observation: dict | None,
    deterministic_features: dict | None,
    risk_decision: dict | None,
    notification_sent: bool,
) -> WorkflowAuditRecord:
    return WorkflowAuditRecord(
        workflow_status=workflow_status,
        workflow_intent=workflow_intent,
        collector_evidence=collector_evidence,
        scout_observation=scout_observation,
        deterministic_features=deterministic_features,
        risk_decision=risk_decision,
        notification_sent=notification_sent,
    )


def persist_feature_snapshot(
    *,
    workflow_status: str,
    collector_evidence: dict,
    scout_observation: dict,
    deterministic_features: dict,
) -> None:
    matching_evidence = _extract_symbol_evidence(
        collector_evidence=collector_evidence,
        symbol=str(scout_observation.get("ticker", "")),
    )
    feature_snapshot = FeatureSnapshot(
        ticker=str(scout_observation.get("ticker", "")),
        segment=str(scout_observation.get("segment", "")),
        exchange=str(scout_observation.get("exchange", "")),
        collector_evidence=matching_evidence,
        scout_observation=scout_observation,
        deterministic_features=deterministic_features,
        workflow_status=workflow_status,
    )
    log_feature_snapshot(feature_snapshot.model_dump())


def _extract_symbol_evidence(collector_evidence: dict[str, Any], symbol: str) -> dict[str, Any]:
    for packet in collector_evidence.get("symbol_packets", []):
        if str(packet.get("symbol", "")).upper() == symbol.upper():
            return packet
    return {}


def normalize_agent_output(payload: Any) -> dict[str, Any]:
    """Convert ADK event payloads into a plain dict."""
    if payload is None:
        return {}
    if isinstance(payload, dict):
        return payload
    if is_dataclass(payload):
        return asdict(payload)
    if hasattr(payload, "text") and payload.text:
        payload = payload.text
    if hasattr(payload, "parts") and payload.parts:
        part_text = "".join(getattr(part, "text", "") for part in payload.parts if getattr(part, "text", None))
        if part_text:
            payload = part_text
        else:
            function_calls = [
                part.function_call.model_dump()
                for part in payload.parts
                if getattr(part, "function_call", None) is not None
            ]
            function_responses = [
                part.function_response.model_dump()
                for part in payload.parts
                if getattr(part, "function_response", None) is not None
            ]
            return {
                "parts": payload.model_dump() if hasattr(payload, "model_dump") else str(payload),
                "function_calls": function_calls,
                "function_responses": function_responses,
            }
    if isinstance(payload, BaseModel):
        return payload.model_dump()
    if hasattr(payload, "model_dump"):
        return payload.model_dump()
    if isinstance(payload, str):
        clean_output = payload.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return json.loads(clean_output)
    raise TypeError(f"Unsupported agent output type: {type(payload)!r}")


async def run_agent_once(
    *,
    agent,
    session_service: InMemorySessionService,
    message_text: str,
    user_id: str,
    parse_json: bool = True,
) -> dict[str, Any] | str:
    session_id = str(uuid.uuid4())
    await session_service.create_session(
        app_name=settings.app_name,
        user_id=user_id,
        session_id=session_id,
    )
    runner = Runner(
        agent=agent,
        app_name=settings.app_name,
        session_service=session_service,
    )
    message = Content(role="user", parts=[Part(text=message_text)])
    final_output = None
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=message,
    ):
        if getattr(event, "partial", False):
            continue
        if hasattr(event, "is_final_response") and event.is_final_response() and getattr(event, "content", None):
            final_output = event.content
        elif hasattr(event, "content") and event.content:
            final_output = event.content

    if parse_json:
        return normalize_agent_output(final_output)
    if hasattr(final_output, "text") and final_output.text:
        return final_output.text
    if hasattr(final_output, "parts") and final_output.parts:
        return "".join(getattr(part, "text", "") for part in final_output.parts if getattr(part, "text", None))
    return str(final_output) if final_output is not None else ""


async def execute_monitoring_cycle(session_service: InMemorySessionService) -> dict[str, Any]:
    user_id = settings.default_user_id
    workflow_intent = await run_agent_once(
        agent=coordinator_agent,
        session_service=session_service,
        message_text=(
            "Coordinate a live monitoring workflow. Use available MCP tools when helpful. "
            "Return whether to run scout, risk review, and notification for this cycle."
        ),
        user_id=user_id,
    )

    if not workflow_intent:
        logger.warning("Coordinator agent returned no workflow intent.")
        return {"status": "no_intent"}

    if not workflow_intent.get("run_scout", True):
        result = build_audit_record(
            workflow_status="skipped",
            workflow_intent=workflow_intent,
            collector_evidence=None,
            scout_observation=None,
            deterministic_features=None,
            risk_decision=None,
            notification_sent=False,
        )
        log_workflow_run(result.model_dump())
        return result.model_dump()

    collector_evidence = await groww_collector.collect_portfolio_evidence(
        session_service=session_service,
        user_id=user_id,
    )
    if collector_evidence.get("termination_reason") == "no_live_positions":
        result = build_audit_record(
            workflow_status="no_live_positions",
            workflow_intent=workflow_intent,
            collector_evidence=collector_evidence,
            scout_observation=None,
            deterministic_features=None,
            risk_decision=None,
            notification_sent=False,
        )
        log_workflow_run(result.model_dump())
        return result.model_dump()

    quant_summary = analyse_symbol_packets(collector_evidence)
    scout_packet = build_scout_packet(collector_evidence, quant_summary)

    scout_data = await run_agent_once(
        agent=scout_agent,
        session_service=session_service,
        message_text=build_scout_message(scout_packet),
        user_id=user_id,
    )

    if not scout_data:
        logger.warning("Scout agent returned no actionable payload.")
        result = build_audit_record(
            workflow_status="no_output",
            workflow_intent=workflow_intent,
            collector_evidence=collector_evidence,
            scout_observation=None,
            deterministic_features=None,
            risk_decision=None,
            notification_sent=False,
        )
        log_workflow_run(result.model_dump())
        return result.model_dump()

    deterministic_features = compute_deterministic_features(
        scout_data=scout_data,
        confidence_threshold=settings.confidence_threshold,
    ).model_dump()

    risk_data: dict[str, Any] = {}
    if workflow_intent.get("run_risk_review", True):
        risk_data = await run_agent_once(
            agent=risk_manager_agent,
            session_service=session_service,
            message_text=(
                "Validate this scout payload and deterministic risk features, then produce a final manual-action risk decision:\n"
                f"{json.dumps({'scout_observation': scout_data, 'deterministic_features': deterministic_features})}"
            ),
            user_id=user_id,
        )

    if not risk_data:
        logger.warning("Risk manager returned no actionable payload.")
        persist_feature_snapshot(
            workflow_status="no_risk_output",
            collector_evidence=collector_evidence,
            scout_observation=scout_data,
            deterministic_features=deterministic_features,
        )
        result = build_audit_record(
            workflow_status="no_risk_output",
            workflow_intent=workflow_intent,
            collector_evidence=collector_evidence,
            scout_observation=scout_data,
            deterministic_features=deterministic_features,
            risk_decision=None,
            notification_sent=False,
        )
        log_workflow_run(result.model_dump())
        return result.model_dump()

    confidence = risk_data.get("confidence_score", 0)
    action_required = risk_data.get("action_required", False)

    if (
        workflow_intent.get("notify_user", True)
        and action_required
        and confidence >= settings.confidence_threshold
    ):
        persist_feature_snapshot(
            workflow_status="alert_sent",
            collector_evidence=collector_evidence,
            scout_observation=scout_data,
            deterministic_features=deterministic_features,
        )
        log_suggestion(risk_data)
        await run_agent_once(
            agent=notifier_agent,
            session_service=session_service,
            message_text=(
                "Translate this validated risk payload into an urgent user alert for manual broker action:\n"
                f"{json.dumps(risk_data)}"
            ),
            user_id=user_id,
            parse_json=False,
        )
        result = build_audit_record(
            workflow_status="alert_sent",
            workflow_intent=workflow_intent,
            collector_evidence=collector_evidence,
            scout_observation=scout_data,
            deterministic_features=deterministic_features,
            risk_decision=risk_data,
            notification_sent=True,
        )
        log_workflow_run(result.model_dump())
        return result.model_dump()

    logger.info(
        "Conditions not met for alerting. action_required=%s confidence=%s threshold=%s",
        action_required,
        confidence,
        settings.confidence_threshold,
    )
    persist_feature_snapshot(
        workflow_status="no_alert",
        collector_evidence=collector_evidence,
        scout_observation=scout_data,
        deterministic_features=deterministic_features,
    )
    result = build_audit_record(
        workflow_status="no_alert",
        workflow_intent=workflow_intent,
        collector_evidence=collector_evidence,
        scout_observation=scout_data,
        deterministic_features=deterministic_features,
        risk_decision=risk_data,
        notification_sent=False,
    )
    log_workflow_run(result.model_dump())
    return result.model_dump()


async def run_productivity_demo(request_text: str) -> dict[str, Any]:
    session_service = InMemorySessionService()
    response_text = await run_agent_once(
        agent=productivity_coordinator_agent,
        session_service=session_service,
        message_text=(
            "Use the available task, calendar, and notes tools to help with this request when possible. "
            "If any integration is unavailable, say that explicitly.\n\n"
            f"User request: {request_text}"
        ),
        user_id=settings.default_user_id,
        parse_json=False,
    )
    return {
        "request": request_text,
        "response": response_text,
        "integrations": {
            "tasks_enabled": bool(settings.tasks_mcp_url),
            "calendar_enabled": bool(settings.calendar_mcp_url),
            "notes_enabled": bool(settings.notes_mcp_url),
        },
    }


class MonitorController:
    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._session_service = InMemorySessionService()

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> bool:
        if self.running:
            return False
        self._task = asyncio.create_task(self._monitor_loop())
        return True

    async def stop(self) -> bool:
        if not self.running or self._task is None:
            return False
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            logger.info("Monitoring loop cancelled.")
        self._task = None
        return True

    async def run_single_cycle(self) -> dict[str, Any]:
        return await execute_monitoring_cycle(self._session_service)

    async def _monitor_loop(self) -> None:
        logger.info("Monitoring loop started with interval=%s seconds", settings.monitor_interval_seconds)
        while True:
            try:
                await execute_monitoring_cycle(self._session_service)
            except Exception:
                logger.exception("Monitoring cycle failed")
            await asyncio.sleep(settings.monitor_interval_seconds)

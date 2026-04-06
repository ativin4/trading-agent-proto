from typing import Any

from app.config import settings
from services.mcp_runtime import groww_mcp_client


class GrowwMCPCollector:
    def __init__(self) -> None:
        self._client = groww_mcp_client

    async def collect_portfolio_evidence(
        self,
        *,
        session_service=None,
        user_id: str | None = None,
    ) -> dict[str, Any]:
        market_time = await self._maybe_call_tool(
            tool_name="resolve_market_time_and_calendar",
            args={},
        )
        positions_today = await self._maybe_call_tool(
            tool_name="get_my_trading_positions_today",
            args={"retrun_cols": ["net_price"]},
        )
        positions = self._extract_positions(positions_today)

        if not positions:
            return {
                "market_time_context": market_time,
                "positions_today": positions_today,
                "candidate_symbols": [],
                "screened_packets": [],
                "symbol_packets": [],
                "cycle_terminated_early": True,
                "termination_reason": "no_live_positions",
            }

        candidates = self._extract_candidate_symbols(positions)
        screened_packets = []
        for candidate in candidates[: settings.max_symbols_per_cycle]:
            screened_packets.append(
                await self._collect_screening_packet(candidate=candidate)
            )

        ranked_packets = sorted(
            screened_packets,
            key=self._screening_priority,
            reverse=True,
        )

        symbol_packets = []
        for packet in ranked_packets[: settings.max_deep_analysis_symbols]:
            symbol_packets.append(await self._collect_deep_packet(packet))

        return {
            "market_time_context": market_time,
            "positions_today": positions_today,
            "candidate_symbols": candidates[: settings.max_symbols_per_cycle],
            "screened_packets": ranked_packets,
            "symbol_packets": symbol_packets,
            "cycle_terminated_early": False,
        }

    async def _collect_screening_packet(
        self,
        *,
        candidate: dict[str, str],
    ) -> dict[str, Any]:
        symbol = candidate["symbol"]
        segment = candidate["segment"]
        exchange = candidate["exchange"]
        entity_type = "fno" if segment == "FNO" else "stocks"

        specific_position = await self._maybe_call_tool(
            tool_name="get_specific_stock_position",
            args={"trading_symbol": symbol, "segment": segment},
        )
        quote_depth = await self._maybe_call_tool(
            tool_name="get_quotes_and_depth",
            args={"search_query": symbol, "segment": segment, "entity_type": entity_type},
        )
        return {
            "symbol": symbol,
            "segment": segment,
            "exchange": exchange,
            "tools_used": [
                "get_specific_stock_position",
                "get_quotes_and_depth",
            ],
            "specific_position": specific_position,
            "quote_depth": quote_depth,
        }

    async def _collect_deep_packet(self, packet: dict[str, Any]) -> dict[str, Any]:
        symbol = packet["symbol"]
        segment = packet["segment"]
        exchange = packet["exchange"]

        historical_indicators = await self._maybe_call_tool(
            tool_name="get_historical_technical_indicators",
            args={
                "trading_symbol": symbol,
                "start_time": "2026-03-01 09:15:00",
                "end_time": "2026-04-01 15:30:00",
                "exchange": exchange,
                "segment": segment,
                "interval_in_minutes": "5",
                "indicators": ["rsi", "macd", "atr", "adx", "vwap", "supertrend"],
            },
        )
        candles = await self._maybe_call_tool(
            tool_name="fetch_historical_candle_data",
            args={
                "trading_symbol": symbol,
                "start_date": "2026-04-01",
                "end_date": "2026-04-01",
                "exchange": exchange,
                "segment": segment,
                "interval_in_minutes": "5",
                "time_frame": "current_day",
            },
        )
        candle_patterns = await self._maybe_call_tool(
            tool_name="get_historical_candlestick_patterns",
            args={
                "trading_symbol": symbol,
                "start_time": "2026-03-25 09:15:00",
                "end_time": "2026-04-01 15:30:00",
                "exchange": exchange,
                "segment": segment,
                "interval_in_minutes": "5",
            },
        )

        open_interest = None
        if segment == "FNO":
            open_interest = await self._maybe_call_tool(
                tool_name="get_open_interest_analysis",
                args={"symbol": symbol, "view": "metrics_only"},
            )

        return {
            **packet,
            "tools_used": packet.get("tools_used", [])
            + [
                "get_historical_technical_indicators",
                "fetch_historical_candle_data",
                "get_historical_candlestick_patterns",
            ]
            + (["get_open_interest_analysis"] if open_interest is not None else []),
            "historical_indicators": historical_indicators,
            "candles": candles,
            "candle_patterns": candle_patterns,
            "open_interest": open_interest,
        }

    async def _maybe_call_tool(
        self,
        *,
        tool_name: str,
        args: dict[str, Any],
    ) -> dict[str, Any] | None:
        try:
            result = await self._client.call_tool(tool_name, args)
            return {"tool_name": tool_name, "args": args, "result": result}
        except Exception as exc:
            return {"tool_name": tool_name, "args": args, "error": str(exc)}

    def _extract_candidate_symbols(self, positions: Any) -> list[dict[str, str]]:
        candidates: list[dict[str, str]] = []
        seen: set[tuple[str, str, str]] = set()

        for item in positions:
            symbol = self._pick_first(item, ["trading_symbol", "symbol", "ticker", "stock_symbol", "scrip"])
            if not symbol:
                continue
            segment = str(item.get("segment") or item.get("product_segment") or "CASH")
            exchange = str(item.get("exchange") or "NSE")
            key = (symbol, segment, exchange)
            if key in seen:
                continue
            seen.add(key)
            candidates.append({"symbol": symbol, "segment": segment, "exchange": exchange})
        return candidates

    def _extract_positions(self, payload: Any) -> list[dict[str, Any]]:
        result = payload.get("result") if isinstance(payload, dict) else payload
        if isinstance(result, dict):
            nested = result.get("result")
            if isinstance(nested, dict):
                positions = nested.get("positions")
                if isinstance(positions, list):
                    return [item for item in positions if isinstance(item, dict)]
            positions = result.get("positions")
            if isinstance(positions, list):
                return [item for item in positions if isinstance(item, dict)]
        return []

    def _screening_priority(self, packet: dict[str, Any]) -> float:
        position = self._pick_relevant_record(packet.get("specific_position"))
        quote = self._pick_relevant_record(packet.get("quote_depth"))

        current_price = self._pick_numeric(position, "ltp", "current_price", "last_price") or self._pick_numeric(
            quote, "ltp", "last_price", "price", "ltpValue"
        ) or 0.0
        average_price = self._pick_numeric(position, "average_price", "avg_price", "net_price") or 0.0
        pnl = self._pick_numeric(position, "pnl", "unrealized_pnl", "profit_and_loss") or 0.0
        stop_loss = self._pick_numeric(position, "stop_loss", "active_stop_loss", "sl_price") or 0.0

        bids = quote.get("bids") or quote.get("buy") or []
        asks = quote.get("asks") or quote.get("sell") or []
        total_bid_qty = self._sum_levels(bids)
        total_ask_qty = self._sum_levels(asks)
        total = total_bid_qty + total_ask_qty
        depth_imbalance = abs((total_bid_qty - total_ask_qty) / total) if total else 0.0

        loss_proximity = 0.0
        if current_price > 0 and stop_loss > 0:
            loss_proximity = max(0.0, 1 - abs(current_price - stop_loss) / current_price)

        pnl_pressure = abs(pnl) / max(abs(average_price), 1.0) if average_price else abs(pnl)
        return round(loss_proximity * 5 + depth_imbalance * 3 + pnl_pressure, 4)

    def _pick_relevant_record(self, payload: Any) -> dict[str, Any]:
        result = payload.get("result") if isinstance(payload, dict) else payload
        records = self._walk_records(result)
        return max(records, key=lambda record: len(record.keys()), default={})

    def _pick_numeric(self, record: dict[str, Any], *keys: str) -> float | None:
        for key in keys:
            value = record.get(key)
            if value is None:
                continue
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
        return None

    def _sum_levels(self, levels: Any) -> float:
        if not isinstance(levels, list):
            return 0.0
        total = 0.0
        for level in levels[:5]:
            if not isinstance(level, dict):
                continue
            qty = self._pick_numeric(level, "quantity", "qty", "q")
            if qty is not None:
                total += qty
        return total

    def _walk_records(self, value: Any) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        stack = [value]
        while stack:
            current = stack.pop()
            if isinstance(current, dict):
                records.append(current)
                stack.extend(current.values())
            elif isinstance(current, list):
                stack.extend(current)
        return records

    def _pick_first(self, record: dict[str, Any], keys: list[str]) -> str | None:
        for key in keys:
            value = record.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return None

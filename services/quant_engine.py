import json
from typing import Any


VOLATILITY_BUCKETS = {
    "TOP_GAINERS",
    "TOP_GAINERS_LARGE",
    "TOP_GAINERS_MID",
    "TOP_GAINERS_SMALL",
    "TOP_LOSERS",
    "TOP_LOSERS_LARGE",
    "TOP_LOSERS_MID",
    "TOP_LOSERS_SMALL",
    "YEARLY_HIGH",
    "YEARLY_LOW",
    "VOLUME_SHOCKERS",
    "HIGH_MOMENTUM",
}

LIQUIDITY_BUCKETS = {
    "POPULAR_STOCKS_INTRADAY_MIS",
    "POPULAR_STOCKS_MOST_BOUGHT_INTRADAY",
    "POPULAR_STOCKS_INTRADAY_VOLUME",
    "TRADED_BY_VOLUME",
    "POPULAR_STOCKS_MOST_TURNOVER",
}


def _json_load_if_needed(raw: Any) -> Any:
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except Exception:
            return raw
    return raw


def _parse_candles(raw: Any) -> list[dict[str, float]]:
    raw = _json_load_if_needed(raw)
    if isinstance(raw, dict):
        raw = raw.get("result", raw)
        if isinstance(raw, dict):
            for value in raw.values():
                if isinstance(value, list):
                    raw = value
                    break
    if not isinstance(raw, list):
        return []

    candles: list[dict[str, float]] = []
    for bar in raw:
        if not isinstance(bar, dict):
            continue
        open_price = _pick_float(bar, "open", "o", "Open")
        high = _pick_float(bar, "high", "h", "High")
        low = _pick_float(bar, "low", "l", "Low")
        close = _pick_float(bar, "close", "c", "Close")
        volume = _pick_float(bar, "volume", "v", "Volume", "vol") or 0.0
        if None in (open_price, high, low, close):
            continue
        candles.append(
            {
                "open": open_price,
                "high": high,
                "low": low,
                "close": close,
                "volume": volume,
            }
        )
    return candles


def _parse_depth(raw: Any) -> dict[str, Any]:
    raw = _json_load_if_needed(raw)
    if isinstance(raw, dict):
        raw = raw.get("result", raw)
        if isinstance(raw, dict) and "depth" in raw and isinstance(raw["depth"], dict):
            raw = raw["depth"]
    if not isinstance(raw, dict):
        return {"bids": [], "asks": [], "total_bid_qty": 0.0, "total_ask_qty": 0.0}

    bids = _parse_depth_levels(raw.get("bids") or raw.get("buy") or [])
    asks = _parse_depth_levels(raw.get("asks") or raw.get("sell") or [])
    return {
        "bids": bids,
        "asks": asks,
        "total_bid_qty": sum(level["quantity"] for level in bids),
        "total_ask_qty": sum(level["quantity"] for level in asks),
    }


def _parse_depth_levels(levels: Any) -> list[dict[str, float]]:
    if not isinstance(levels, list):
        return []
    parsed = []
    for item in levels:
        if not isinstance(item, dict):
            continue
        price = _pick_float(item, "price", "Price", "p", "rate")
        quantity = _pick_float(item, "quantity", "Quantity", "qty", "q")
        if price is None or quantity is None:
            continue
        parsed.append({"price": price, "quantity": quantity})
    return parsed


def _pick_float(record: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        value = record.get(key)
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def _extract_symbol_tags(movers_raw: Any) -> dict[str, set[str]]:
    parsed = _json_load_if_needed(movers_raw)
    symbol_tags: dict[str, set[str]] = {}
    stack = [parsed]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            symbol = None
            for key in ("trading_symbol", "symbol", "ticker"):
                if isinstance(current.get(key), str):
                    symbol = current[key].strip().upper()
                    break
            tag = None
            for key in ("bucket_type", "bucket", "filter_type", "discovery_filter_type"):
                if isinstance(current.get(key), str):
                    tag = current[key].strip().upper()
                    break
            if symbol and tag:
                symbol_tags.setdefault(symbol, set()).add(tag)
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)
    return symbol_tags


def analyse_symbol_packets(evidence_packet: dict[str, Any]) -> dict[str, Any]:
    movers_tags = _extract_symbol_tags(
        (evidence_packet.get("market_movers") or {}).get("result")
        if isinstance(evidence_packet.get("market_movers"), dict)
        else evidence_packet.get("market_movers")
    )
    analyses = []
    for packet in evidence_packet.get("symbol_packets", []):
        analyses.append(_analyse_single_symbol(packet, movers_tags.get(packet.get("symbol", "").upper(), set())))

    analyses.sort(key=lambda item: item.get("intraday_setup_score", 0), reverse=True)
    return {
        "ranked_symbols": analyses,
        "top_candidate": analyses[0] if analyses else None,
        "meta": {
            "symbols_analysed": len(analyses),
            "has_candidate": bool(analyses),
        },
    }


def _analyse_single_symbol(packet: dict[str, Any], bucket_tags: set[str]) -> dict[str, Any]:
    candles = _parse_candles(((packet.get("candles") or {}).get("result") if isinstance(packet.get("candles"), dict) else packet.get("candles")))
    depth = _parse_depth(((packet.get("quote_depth") or {}).get("result") if isinstance(packet.get("quote_depth"), dict) else packet.get("quote_depth")))
    quote_data = _pick_first_record((packet.get("quote_depth") or {}).get("result"))
    current_price = _pick_float(quote_data or {}, "ltp", "last_price", "price", "ltpValue") or 0.0

    if candles:
        high = max(bar["high"] for bar in candles)
        low = min(bar["low"] for bar in candles)
        close = candles[-1]["close"]
        open_price = candles[0]["open"]
        total_volume = sum(bar["volume"] for bar in candles)
    else:
        high = low = close = open_price = current_price
        total_volume = 0.0

    price_range = max(high - low, 0.001)
    wick_lower = max((current_price - low) / price_range, 0.0) if current_price else 0.0
    wick_upper = max((high - current_price) / price_range, 0.0) if current_price else 0.0
    day_change_pct = ((close - open_price) / open_price * 100) if open_price else 0.0

    total_bid_qty = float(depth.get("total_bid_qty", 0.0))
    total_ask_qty = float(depth.get("total_ask_qty", 0.0))
    total_book = total_bid_qty + total_ask_qty
    imbalance_ratio = (total_bid_qty / total_book) if total_book else 0.5
    depth_imbalance = round((imbalance_ratio - 0.5) * 2, 4)

    avwap = _compute_avwap(candles) if candles else current_price
    poc = _compute_poc(candles) if candles else current_price
    order_flow_bias = _compute_order_flow_bias(depth_imbalance, candles)
    intraday_setup_type = _infer_setup_type(wick_lower, wick_upper, current_price, avwap, poc, order_flow_bias)
    divergence_warning = _compute_volume_price_divergence(candles)
    spread_width = _compute_spread_width(depth, current_price)
    atr = _compute_atr(candles)
    pivot_metrics = _compute_pivot_metrics(candles, current_price)
    liquidity_score = "poor" if spread_width > (current_price * 0.001 if current_price else 0) else "good"

    score = 0.0
    score += min(max(wick_lower, wick_upper), 1.0) * 3.0
    score += 2.0 if order_flow_bias in {"strong_buy", "strong_sell"} else 1.0 if order_flow_bias in {"buy", "sell"} else 0.0
    score += 1.5 if abs(current_price - avwap) / max(current_price, 1) < 0.005 else 0.0
    score += 1.0 if abs(current_price - poc) / max(current_price, 1) < 0.01 else 0.0
    score += 1.0 if bucket_tags & VOLATILITY_BUCKETS else 0.0
    score += 0.5 if bucket_tags & LIQUIDITY_BUCKETS else 0.0
    score += 0.5 if divergence_warning else 0.0
    score = round(min(score, 10.0), 4)

    return {
        "symbol": packet.get("symbol"),
        "segment": packet.get("segment"),
        "exchange": packet.get("exchange"),
        "bucket_tags": sorted(bucket_tags),
        "intraday_setup_type": intraday_setup_type,
        "intraday_setup_score": score,
        "order_flow_bias": order_flow_bias,
        "depth_imbalance": depth_imbalance,
        "imbalance_ratio": round(imbalance_ratio, 4),
        "divergence_warning": divergence_warning,
        "spread_width": round(spread_width, 4),
        "atr": round(atr, 4),
        "liquidity_score": liquidity_score,
        "pivot": pivot_metrics["pivot"],
        "resistance1": pivot_metrics["resistance1"],
        "support1": pivot_metrics["support1"],
        "above_pivot": pivot_metrics["above_pivot"],
        "avwap": round(avwap, 4) if avwap else 0.0,
        "poc": round(poc, 4) if poc else 0.0,
        "day_change_pct": round(day_change_pct, 4),
        "wick_lower": round(wick_lower, 4),
        "wick_upper": round(wick_upper, 4),
        "total_volume": round(total_volume, 4),
        "tools_used": packet.get("tools_used", []),
    }


def _pick_first_record(result: Any) -> dict[str, Any] | None:
    if isinstance(result, list) and result and isinstance(result[0], dict):
        return result[0]
    if isinstance(result, dict):
        for value in result.values():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                return value[0]
    return None


def _compute_avwap(candles: list[dict[str, float]]) -> float:
    weighted_price = 0.0
    total_volume = 0.0
    for bar in candles:
        volume = bar["volume"]
        if volume <= 0:
            continue
        hlc3 = (bar["high"] + bar["low"] + bar["close"]) / 3
        weighted_price += hlc3 * volume
        total_volume += volume
    if total_volume <= 0:
        last = candles[-1]
        return (last["high"] + last["low"] + last["close"]) / 3
    return weighted_price / total_volume


def _compute_poc(candles: list[dict[str, float]]) -> float:
    if not candles:
        return 0.0
    return max(
        candles,
        key=lambda bar: bar["volume"],
    )["close"]


def _compute_volume_price_divergence(candles: list[dict[str, float]]) -> bool:
    if len(candles) < 3:
        return False
    price_trend_up = candles[-1]["close"] > candles[-3]["close"]
    volume_trend_down = candles[-1]["volume"] < candles[-3]["volume"]
    return price_trend_up and volume_trend_down


def _compute_spread_width(depth: dict[str, Any], fallback_price: float) -> float:
    bids = depth.get("bids", [])
    asks = depth.get("asks", [])
    best_bid = bids[0]["price"] if bids else fallback_price
    best_ask = asks[0]["price"] if asks else fallback_price
    return max(best_ask - best_bid, 0.0)


def _compute_atr(candles: list[dict[str, float]], period: int = 14) -> float:
    if len(candles) < 2:
        return 0.0
    true_ranges: list[float] = []
    previous_close = candles[0]["close"]
    for bar in candles[1:]:
        high = bar["high"]
        low = bar["low"]
        close = bar["close"]
        true_range = max(high - low, abs(high - previous_close), abs(low - previous_close))
        true_ranges.append(true_range)
        previous_close = close
    if not true_ranges:
        return 0.0
    window = true_ranges[-period:]
    return sum(window) / len(window)


def _compute_pivot_metrics(candles: list[dict[str, float]], current_price: float) -> dict[str, Any]:
    if not candles:
        return {
            "pivot": 0.0,
            "resistance1": 0.0,
            "support1": 0.0,
            "above_pivot": False,
        }
    reference_slice = candles[: min(10, len(candles))]
    prev_high = max(bar["high"] for bar in reference_slice)
    prev_low = min(bar["low"] for bar in reference_slice)
    prev_close = reference_slice[0]["close"]
    pivot = (prev_high + prev_low + prev_close) / 3
    resistance1 = 2 * pivot - prev_low
    support1 = 2 * pivot - prev_high
    return {
        "pivot": round(pivot, 4),
        "resistance1": round(resistance1, 4),
        "support1": round(support1, 4),
        "above_pivot": current_price > pivot,
    }


def _compute_order_flow_bias(depth_imbalance: float, candles: list[dict[str, float]]) -> str:
    bullish_bars = sum(1 for bar in candles if bar["close"] > bar["open"])
    bearish_bars = sum(1 for bar in candles if bar["close"] < bar["open"])
    if depth_imbalance >= 0.25 and bullish_bars >= bearish_bars:
        return "strong_buy"
    if depth_imbalance >= 0.1:
        return "buy"
    if depth_imbalance <= -0.25 and bearish_bars >= bullish_bars:
        return "strong_sell"
    if depth_imbalance <= -0.1:
        return "sell"
    return "neutral"


def _infer_setup_type(
    wick_lower: float,
    wick_upper: float,
    current_price: float,
    avwap: float,
    poc: float,
    order_flow_bias: str,
) -> str:
    near_avwap = abs(current_price - avwap) / max(current_price, 1) < 0.005 if current_price else False
    near_poc = abs(current_price - poc) / max(current_price, 1) < 0.01 if current_price else False
    if wick_lower >= 0.6 and order_flow_bias in {"buy", "strong_buy"}:
        return "sweep_reversal_long"
    if wick_upper >= 0.6 and order_flow_bias in {"sell", "strong_sell"}:
        return "sweep_reversal_short"
    if near_avwap and order_flow_bias in {"buy", "strong_buy", "sell", "strong_sell"}:
        return "avwap_retest"
    if near_poc:
        return "value_area_reversion"
    return "low_conviction"

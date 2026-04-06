from db.schema import DeterministicRiskFeatures


def compute_deterministic_features(
    scout_data: dict,
    confidence_threshold: int,
) -> DeterministicRiskFeatures:
    current_price = float(scout_data.get("current_price", 0))
    active_stop_loss = float(scout_data.get("active_stop_loss", 0))
    average_price = float(scout_data.get("average_price", 0))
    position_quantity = int(scout_data.get("position_quantity", 0))
    spread_percentage = float(scout_data.get("spread_percentage", 0))
    confidence_score = int(scout_data.get("confidence_score", 0))
    action_required = bool(scout_data.get("action_required", False))
    unrealized_pnl = float(scout_data.get("unrealized_pnl", 0))
    atr_value = float(scout_data.get("atr_value", 0))
    rsi_value = float(scout_data.get("rsi_value", 50))
    macd_histogram = float(scout_data.get("macd_histogram", 0))
    depth_imbalance = float(scout_data.get("depth_imbalance", 0))
    intraday_setup_score = float(scout_data.get("intraday_setup_score", 0))

    stop_loss_gap = max(current_price - active_stop_loss, 0.0)
    estimated_loss_if_stop_hits_pct = spread_percentage if current_price > 0 else 0.0
    position_notional_estimate = max(current_price * position_quantity, 0.0)
    pnl_pct_vs_cost = 0.0
    if average_price > 0 and position_quantity > 0:
        cost_basis = average_price * position_quantity
        pnl_pct_vs_cost = (unrealized_pnl / cost_basis) * 100 if cost_basis else 0.0
    volatility_ratio = stop_loss_gap / atr_value if atr_value > 0 else 0.0

    if spread_percentage <= 1.0:
        spread_band = "tight"
    elif spread_percentage <= 3.0:
        spread_band = "moderate"
    else:
        spread_band = "wide"

    if action_required and spread_percentage <= 1.0:
        risk_bias = "exit_bias"
    elif action_required and spread_percentage <= 3.0:
        risk_bias = "protect_bias"
    else:
        risk_bias = "hold_bias"

    if rsi_value >= 60 and macd_histogram > 0:
        momentum_bias = "bullish"
    elif rsi_value <= 40 and macd_histogram < 0:
        momentum_bias = "bearish"
    else:
        momentum_bias = "neutral"

    if intraday_setup_score >= 7:
        intraday_confidence_bias = "strong"
    elif intraday_setup_score >= 4:
        intraday_confidence_bias = "moderate"
    else:
        intraday_confidence_bias = "weak"

    if depth_imbalance <= -0.2:
        liquidity_bias = "sell_pressure"
    elif depth_imbalance >= 0.2:
        liquidity_bias = "buy_support"
    else:
        liquidity_bias = "balanced"

    rule_summary = (
        f"spread_band={spread_band}; risk_bias={risk_bias}; "
        f"momentum_bias={momentum_bias}; liquidity_bias={liquidity_bias}; "
        f"confidence_score={confidence_score}; action_required={action_required}"
    )

    return DeterministicRiskFeatures(
        ticker=str(scout_data.get("ticker", "")),
        spread_percentage=round(spread_percentage, 4),
        stop_loss_gap=round(stop_loss_gap, 4),
        estimated_loss_if_stop_hits_pct=round(estimated_loss_if_stop_hits_pct, 4),
        position_notional_estimate=round(position_notional_estimate, 4),
        pnl_pct_vs_cost=round(pnl_pct_vs_cost, 4),
        volatility_ratio=round(volatility_ratio, 4),
        intraday_setup_score=round(intraday_setup_score, 4),
        intraday_confidence_bias=intraday_confidence_bias,
        momentum_bias=momentum_bias,
        liquidity_bias=liquidity_bias,
        confidence_gate_passed=confidence_score >= confidence_threshold,
        action_gate_passed=action_required,
        spread_band=spread_band,
        risk_bias=risk_bias,
        rule_summary=rule_summary,
    )

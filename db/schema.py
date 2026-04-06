# File: trading_agent/schema.py
from pydantic import BaseModel, Field


class ScoutObservation(BaseModel):
    ticker: str = Field(description="The precise trading symbol of the asset being analyzed.")
    segment: str = Field(description="Market segment such as CASH or FNO.")
    exchange: str = Field(description="Exchange associated with the instrument, such as NSE or BSE.")
    action_required: bool = Field(
        description="Boolean True if the scout detects a condition that requires risk review."
    )
    suggested_action: str = Field(
        description="The scout's preliminary modification directive, e.g., 'tighten_stop_loss', 'partial_exit', 'exit_position', 'hold'."
    )
    confidence_score: int = Field(description="An integer representing probability confidence between 0 and 100.")
    current_price: float = Field(description="The latest observed market price for the position.")
    active_stop_loss: float = Field(description="The active stop loss currently protecting the position.")
    average_price: float = Field(description="Average entry price for the current position.")
    position_quantity: int = Field(description="Current live quantity for the position.")
    spread_percentage: float = Field(
        description="Percentage distance between current price and the active stop loss, sourced from the calculator tool."
    )
    unrealized_pnl: float = Field(description="Current unrealized profit or loss for the position.")
    intraday_price_change_pct: float = Field(description="Observed intraday percentage move for the instrument.")
    volume_ratio: float = Field(
        description="Volume or activity ratio relative to normal behavior, if available from tool analysis."
    )
    depth_imbalance: float = Field(
        description="Normalized order-book imbalance where negative values indicate sell pressure."
    )
    atr_value: float = Field(description="Average True Range or equivalent volatility proxy from technical data.")
    rsi_value: float = Field(description="RSI value from historical technical indicators.")
    adx_value: float = Field(description="ADX value from historical technical indicators.")
    macd_histogram: float = Field(description="MACD histogram value from technical indicators.")
    above_vwap: bool = Field(description="True when the current price is above VWAP, if available.")
    pattern_summary: list[str] = Field(
        description="Candlestick patterns or price-action signals identified from historical pattern analysis."
    )
    supporting_tools_used: list[str] = Field(
        description="List of Groww MCP tools actually used to construct the observation."
    )
    market_context: dict = Field(
        description="Structured summary of market time, regime, movers, and related external context."
    )
    portfolio_context: dict = Field(
        description="Structured summary of holding-level or position-level portfolio data used in the decision."
    )
    technical_context: dict = Field(
        description="Structured summary of historical candles, indicators, and other technical evidence."
    )
    quant_context: dict = Field(
        description="Structured intraday quant analysis derived from raw movers, candles, and depth evidence."
    )
    intraday_setup_type: str = Field(
        description="Quant-derived intraday setup label such as sweep_reversal, avwap_retest, ib_breakout, or low_conviction."
    )
    intraday_setup_score: float = Field(
        description="Quant-derived intraday confluence score, normalized to a 0-10 scale."
    )
    scout_reasoning: str = Field(
        description="Detailed explanation of the market conditions, depth analysis, and mathematical justification."
    )


class RiskDecision(BaseModel):
    ticker: str = Field(description="The precise trading symbol of the asset being analyzed.")
    action_required: bool = Field(
        description="Boolean True if the position requires immediate user action."
    )
    suggested_action: str = Field(
        description="The final recommendation for manual action, e.g., 'tighten_stop_loss', 'partial_exit', 'exit_position', 'hold'."
    )
    confidence_score: int = Field(description="An integer representing probability confidence between 0 and 100.")
    risk_level: str = Field(description="One of: low, medium, high, critical.")
    max_loss_scenario: str = Field(
        description="Short description of the downside risk if the position is left unchanged."
    )
    profit_protection_plan: str = Field(
        description="Short description of how the user should protect gains or reduce drawdown manually."
    )
    manual_steps: list[str] = Field(
        description="Ordered instructions the user can apply in the broker UI to update stop loss or reduce exposure."
    )
    scout_reasoning: str = Field(
        description="The original scout reasoning passed through for notification context."
    )
    risk_reasoning: str = Field(
        description="The risk manager's final reasoning after validating the scout's recommendation."
    )


class WorkflowIntent(BaseModel):
    run_scout: bool = Field(description="True when the coordinator wants the scout analysis to run.")
    run_risk_review: bool = Field(description="True when the coordinator wants risk validation to run.")
    notify_user: bool = Field(description="True when the coordinator wants the notifier to dispatch a user alert.")
    workflow_summary: str = Field(
        description="High-level summary of what the coordinator is trying to achieve in this workflow."
    )


class DeterministicRiskFeatures(BaseModel):
    ticker: str = Field(description="Ticker associated with the computed feature set.")
    spread_percentage: float = Field(description="Distance from current price to active stop loss.")
    stop_loss_gap: float = Field(description="Absolute price difference between current price and stop loss.")
    estimated_loss_if_stop_hits_pct: float = Field(
        description="Estimated percentage decline remaining until stop loss is hit."
    )
    position_notional_estimate: float = Field(description="Approximate gross exposure based on quantity and current price.")
    pnl_pct_vs_cost: float = Field(description="Approximate unrealized PnL as a percentage of average cost basis.")
    volatility_ratio: float = Field(
        description="Ratio of stop-loss gap to ATR-like volatility to measure how exposed the position is."
    )
    intraday_setup_score: float = Field(description="Quant-derived intraday setup score carried into the hard-signal layer.")
    intraday_confidence_bias: str = Field(description="One of: weak, moderate, strong.")
    momentum_bias: str = Field(description="One of: bullish, neutral, bearish.")
    liquidity_bias: str = Field(description="One of: buy_support, balanced, sell_pressure.")
    confidence_gate_passed: bool = Field(
        description="True when the scout confidence clears the configured decision threshold."
    )
    action_gate_passed: bool = Field(
        description="True when the scout explicitly marked the position as action-required."
    )
    spread_band: str = Field(description="One of: tight, moderate, wide.")
    risk_bias: str = Field(description="One of: hold_bias, protect_bias, exit_bias.")
    rule_summary: str = Field(
        description="Short explanation of the deterministic rule outcome."
    )


class WorkflowAuditRecord(BaseModel):
    workflow_status: str = Field(description="High-level workflow result such as alert_sent, no_alert, skipped.")
    workflow_intent: dict = Field(description="Coordinator output for the cycle.")
    collector_evidence: dict | None = Field(
        description="Evidence packet gathered by direct MCP tool calls before scout reasoning."
    )
    scout_observation: dict | None = Field(description="Scout output for the cycle, when available.")
    deterministic_features: dict | None = Field(
        description="Engineered deterministic risk features derived from the scout output."
    )
    risk_decision: dict | None = Field(description="Risk manager output for the cycle, when available.")
    notification_sent: bool = Field(description="True when a notification was dispatched.")


class FeatureSnapshot(BaseModel):
    ticker: str = Field(description="Ticker associated with this feature snapshot.")
    segment: str = Field(description="Market segment such as CASH or FNO.")
    exchange: str = Field(description="Exchange associated with the instrument.")
    collector_evidence: dict = Field(description="Directly collected MCP evidence relevant to this ticker.")
    scout_observation: dict = Field(description="Structured scout output for the ticker.")
    deterministic_features: dict = Field(description="Deterministic features engineered from the scout output.")
    workflow_status: str = Field(description="Outcome of the workflow that produced the snapshot.")

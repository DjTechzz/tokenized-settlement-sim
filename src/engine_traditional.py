"""
Engine A: traditional settlement.

A central counterparty nets the whole day's trades multilaterally, collects margin on
the resulting open positions, and settles them two days later (T+2).
"""

from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from src import config
from src.settlement import in_market_hours, net_positions, prefunding_need


def run(trades: pd.DataFrame, rng: np.random.Generator = None) -> dict:
    """
    Run the traditional settlement engine.

    `rng` picks which delivery obligations fail. All yen "obligation" and "exposure"
    figures are single-sided: the value that changes hands, counted once.
    """
    if rng is None:
        rng = np.random.default_rng(config.RANDOM_SEED)

    results = {}

    # Step 1: only trades inside TSE sessions can exist in this model.
    market_trades = trades[in_market_hours(trades["timestamp"])].sort_values("timestamp")
    results["total_trades"] = len(market_trades)
    results["trades_rejected_off_hours"] = len(trades) - len(market_trades)

    gross_value = float(market_trades["trade_value_yen"].sum())
    results["gross_trade_value_yen"] = gross_value

    # Step 2: multilateral netting across the whole day.
    positions = net_positions(market_trades)

    # Every yen a net buyer owes is a yen a net seller is owed, so summing absolute
    # positions counts each obligation twice. Halve it for the value to be settled.
    open_positions = float(positions["abs_net_value"].sum())
    net_obligations = open_positions / 2.0

    results["open_positions_yen"] = open_positions
    results["net_obligations_yen"] = net_obligations
    results["netting_ratio"] = 1.0 - net_obligations / gross_value if gross_value > 0 else 0.0
    results["netting_reduction_yen"] = gross_value - net_obligations

    by_participant = (
        positions.groupby("participant_id")
        .agg(open_position=("abs_net_value", "sum"), n_stocks=("stock_code", "nunique"))
        .reset_index()
    )

    # Step 3: margin. Each participant posts margin on its own open position, so this
    # uses the two-sided total.
    by_participant["margin_required"] = by_participant["open_position"] * config.MARGIN_RATE_EQUITIES
    total_margin = float(by_participant["margin_required"].sum())
    by_participant["clearing_fund_contribution"] = (
        config.CLEARING_FUND_TOTAL_YEN * by_participant["margin_required"] / total_margin
        if total_margin > 0 else 0.0
    )
    results["participant_obligations"] = by_participant
    results["total_margin_locked_yen"] = total_margin
    results["clearing_fund_yen"] = config.CLEARING_FUND_TOTAL_YEN
    results["total_capital_locked_yen"] = total_margin + config.CLEARING_FUND_TOTAL_YEN

    # Step 4: what must be on hand on settlement day. One batch: everything nets first.
    funding = prefunding_need(market_trades, np.zeros(len(market_trades), dtype=np.int64))
    results["prefunding_cash_yen"] = funding["cash_yen"]
    results["prefunding_securities_yen"] = funding["securities_yen"]

    # Step 5: counterparty exposure until settlement.
    results["settlement_delay_hours"] = config.TRADITIONAL_SETTLEMENT_DELAY_HOURS
    results["peak_counterparty_exposure_yen"] = net_obligations
    results["counterparty_exposure_yen_hours"] = (
        net_obligations * config.TRADITIONAL_SETTLEMENT_DELAY_HOURS
    )

    # Step 6: settlement fails. A fail is a net delivery of stock that does not arrive,
    # so the candidates are net sellers. Which ones fail is random.
    deliveries = positions[positions["net_shares"] < 0]
    n_failures = int(len(deliveries) * config.TRADITIONAL_FAILURE_RATE)
    failed = deliveries.iloc[rng.choice(len(deliveries), size=n_failures, replace=False)]
    failed_value = float(failed["abs_net_value"].sum())

    results["settlement_failures_count"] = n_failures
    results["settlement_failures_value_yen"] = failed_value
    results["failure_penalty_yen"] = failed_value * config.FAILURE_PENALTY_RATE_PER_DAY
    results["failure_delay_penalty_yen"] = failed_value * config.FAILURE_DELAY_PENALTY_RATE
    results["failure_resolution_hours"] = n_failures * config.FAILURE_RESOLUTION_COST_HOURS

    # Step 7: operations.
    results["trading_hours_used"] = config.TSE_OPEN_HOURS
    results["trading_hours_pct"] = config.TSE_OPEN_HOURS / config.TOTAL_HOURS_PER_DAY
    results["reconciliation_steps"] = config.DAILY_RECONCILIATION_STEPS
    flagged = int(results["total_trades"] * config.MANUAL_COMPLIANCE_FLAG_RATE)
    results["compliance_flagged_trades"] = flagged
    results["compliance_check_hours"] = flagged * config.MANUAL_COMPLIANCE_CHECK_MINUTES / 60.0
    results["reporting_lag_hours"] = config.TRADITIONAL_REPORTING_LAG_HOURS

    # Step 8: exposure and margin through time.
    results["exposure_timeseries"] = _build_exposure_timeseries(
        market_trades, open_positions, config.TRADITIONAL_SETTLEMENT_DELAY_HOURS
    )

    return results


def timeline_for(trade_date) -> pd.DatetimeIndex:
    """Five-minute grid from 08:00 on the trade date to past T+2. Shared by both engines."""
    start = datetime.combine(trade_date, datetime.min.time().replace(hour=8))
    return pd.date_range(start, start + timedelta(hours=58), freq="5min")


def _build_exposure_timeseries(
    trades: pd.DataFrame, open_positions: float, settlement_delay_hours: float
) -> pd.DataFrame:
    """
    Exposure and margin on a five-minute grid.

    Approximation: open positions are assumed to build in proportion to the number of
    trades done so far, reaching the end-of-day figure at the close, and to drop to
    zero at settlement.
    """
    columns = ["timestamp", "cumulative_gross", "net_exposure", "margin_locked"]
    if trades.empty:
        return pd.DataFrame(columns=columns)

    trade_date = trades["timestamp"].dt.date.iloc[0]
    timeline = timeline_for(trade_date)
    settlement_time = (
        datetime.combine(trade_date, datetime.min.time().replace(hour=9))
        + timedelta(hours=settlement_delay_hours)
    )

    done = np.searchsorted(trades["timestamp"].values, timeline.values, side="right")
    cumulative_gross = np.concatenate([[0.0], np.cumsum(trades["trade_value_yen"].values)])[done]

    open_now = open_positions * done / len(trades)
    open_now[timeline >= settlement_time] = 0.0

    return pd.DataFrame({
        "timestamp": timeline,
        "cumulative_gross": cumulative_gross,
        "net_exposure": open_now / 2.0,
        "margin_locked": open_now * config.MARGIN_RATE_EQUITIES,
    })

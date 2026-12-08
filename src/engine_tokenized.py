"""
Engine B: tokenized settlement.

Two variants, both run on every call:

  atomic  Each trade settles on its own a few seconds after execution. No netting, no
          guarantee period, so no margin — but every trade must be fully funded.
  hybrid  Trades are netted multilaterally inside short windows (15 and 60 minutes)
          and each window settles when it closes.

All yen "obligation" and "exposure" figures are single-sided: the value that changes
hands, counted once.
"""

import numpy as np
import pandas as pd

from src import config
from src.engine_traditional import timeline_for
from src.settlement import net_positions, prefunding_need


def run(trades: pd.DataFrame) -> dict:
    """Run the atomic and hybrid variants on the same trades. Accepts trades at any hour."""
    trades = trades.sort_values("timestamp")
    n_trades = len(trades)
    gross_value = float(trades["trade_value_yen"].sum())

    # Reference point for scaling the default fund: the same trades netted once over
    # the whole day, as the traditional engine would.
    full_day_open_positions = float(net_positions(trades)["abs_net_value"].sum())

    results = {
        "total_trades": n_trades,
        "trades_rejected_off_hours": 0,
        "gross_trade_value_yen": gross_value,
        "atomic": _run_atomic(trades),
        "hybrid": _run_hybrid(
            trades, config.HYBRID_NETTING_WINDOW_MINUTES, full_day_open_positions
        ),
        "hybrid_1h": _run_hybrid(trades, 60, full_day_open_positions),
    }

    # Compliance: every trade checked in code at execution.
    results["compliance_checks_count"] = n_trades
    results["compliance_check_total_hours"] = (
        n_trades * config.AUTOMATED_COMPLIANCE_CHECK_MS / 1000 / 3600
    )

    # Delivery-versus-payment in one step cannot half-complete, so there are no fails
    # in the traditional sense. A trade that is not funded simply does not execute;
    # that cost shows up as the pre-funding requirement instead.
    results["settlement_failures_count"] = 0
    results["settlement_failures_value_yen"] = 0.0
    results["failure_penalty_yen"] = 0.0
    results["failure_delay_penalty_yen"] = 0.0
    results["failure_resolution_hours"] = 0.0

    results["trading_hours_used"] = 24.0
    results["trading_hours_pct"] = 1.0
    results["reconciliation_steps"] = 0
    results["reporting_lag_hours"] = 0

    return results


def _run_atomic(trades: pd.DataFrame) -> dict:
    """Each trade settles alone, TOKENIZED_SETTLEMENT_DELAY_SECONDS after execution."""
    gross_value = float(trades["trade_value_yen"].sum())
    delay_s = config.TOKENIZED_SETTLEMENT_DELAY_SECONDS

    # One batch per trade, in time order.
    funding = prefunding_need(trades, np.arange(len(trades)))

    return {
        "net_obligations_yen": gross_value,   # nothing is netted away
        "netting_ratio": 0.0,
        "netting_reduction_yen": 0.0,
        "total_margin_locked_yen": 0.0,
        "clearing_fund_yen": 0.0,
        "total_capital_locked_yen": 0.0,
        "prefunding_cash_yen": funding["cash_yen"],
        "prefunding_securities_yen": funding["securities_yen"],
        "prefunding_cash_no_reuse_yen": gross_value,
        "settlement_delay_seconds": delay_s,
        "peak_counterparty_exposure_yen": _peak_value_in_flight(trades, delay_s),
        "counterparty_exposure_yen_hours": gross_value * delay_s / 3600,
        "exposure_timeseries": _build_atomic_timeseries(trades),
    }


def _peak_value_in_flight(trades: pd.DataFrame, delay_s: int) -> float:
    """Largest value executed but not yet settled: the busiest `delay_s` seconds of the day."""
    if trades.empty:
        return 0.0
    second = (trades["timestamp"] - trades["timestamp"].iloc[0]).dt.total_seconds().astype(np.int64)
    per_second = np.bincount(second.to_numpy(), weights=trades["trade_value_yen"].to_numpy(dtype=float))
    running = np.concatenate([[0.0], np.cumsum(per_second)])
    window = min(delay_s, len(per_second))
    return float((running[window:] - running[:-window]).max())


def _run_hybrid(
    trades: pd.DataFrame, netting_window_minutes: int, full_day_open_positions: float
) -> dict:
    """Net multilaterally inside each window, settle when the window closes."""
    window_start = trades["timestamp"].dt.floor(f"{netting_window_minutes}min")
    batch, window_starts = pd.factorize(window_start, sort=True)

    positions = net_positions(trades, batch=batch)
    per_window = positions.groupby("batch")["abs_net_value"].sum()   # two-sided
    gross_per_window = trades.groupby(batch)["trade_value_yen"].sum()
    trades_per_window = trades.groupby(batch).size()

    gross_value = float(trades["trade_value_yen"].sum())
    net_obligations = float(per_window.sum()) / 2.0
    peak_open_positions = float(per_window.max()) if len(per_window) else 0.0

    # Margin covers whatever is open right now, and each window is closed out before
    # the next builds up, so the requirement is the largest single window.
    peak_margin = peak_open_positions * config.MARGIN_RATE_EQUITIES
    fund_scale = (
        min(peak_open_positions / full_day_open_positions, 1.0)
        if full_day_open_positions > 0 else 0.0
    )
    clearing_fund = config.CLEARING_FUND_TOTAL_YEN * fund_scale

    funding = prefunding_need(trades, batch)

    window_data = pd.DataFrame({
        "window_start": window_starts,
        "window_end": window_starts + pd.Timedelta(minutes=netting_window_minutes),
        "n_trades": trades_per_window.reindex(range(len(window_starts)), fill_value=0).values,
        "gross_value": gross_per_window.reindex(range(len(window_starts)), fill_value=0.0).values,
        "open_positions": per_window.reindex(range(len(window_starts)), fill_value=0.0).values,
    })
    window_data["net_value"] = window_data["open_positions"] / 2.0
    window_data["margin"] = window_data["open_positions"] * config.MARGIN_RATE_EQUITIES

    return {
        "netting_window_minutes": netting_window_minutes,
        "n_netting_windows": len(window_data),
        "net_obligations_yen": net_obligations,
        "netting_ratio": 1.0 - net_obligations / gross_value if gross_value > 0 else 0.0,
        "netting_reduction_yen": gross_value - net_obligations,
        "total_margin_locked_yen": peak_margin,
        "clearing_fund_yen": clearing_fund,
        "total_capital_locked_yen": peak_margin + clearing_fund,
        "prefunding_cash_yen": funding["cash_yen"],
        "prefunding_securities_yen": funding["securities_yen"],
        "settlement_delay_minutes": netting_window_minutes,
        "peak_counterparty_exposure_yen": peak_open_positions / 2.0,
        # Each window's net obligation is outstanding for at most one window length.
        "counterparty_exposure_yen_hours": net_obligations * netting_window_minutes / 60.0,
        "window_data": window_data,
        "exposure_timeseries": _build_hybrid_timeseries(window_data, netting_window_minutes),
    }


def _build_atomic_timeseries(trades: pd.DataFrame) -> pd.DataFrame:
    """On a five-minute grid, value in flight for a few seconds rounds to zero."""
    columns = ["timestamp", "cumulative_gross", "net_exposure", "margin_locked"]
    if trades.empty:
        return pd.DataFrame(columns=columns)

    timeline = timeline_for(trades["timestamp"].dt.date.iloc[0])
    done = np.searchsorted(trades["timestamp"].values, timeline.values, side="right")
    cumulative_gross = np.concatenate([[0.0], np.cumsum(trades["trade_value_yen"].values)])[done]

    return pd.DataFrame({
        "timestamp": timeline,
        "cumulative_gross": cumulative_gross,
        "net_exposure": np.zeros(len(timeline)),
        "margin_locked": np.zeros(len(timeline)),
    })


def _build_hybrid_timeseries(window_data: pd.DataFrame, netting_window_minutes: int) -> pd.DataFrame:
    """Exposure ramps up linearly inside each window and resets when it settles."""
    columns = ["timestamp", "cumulative_gross", "net_exposure", "margin_locked"]
    if window_data.empty:
        return pd.DataFrame(columns=columns)

    timeline = timeline_for(window_data["window_start"].dt.date.iloc[0])
    open_now = np.zeros(len(timeline))
    window_seconds = netting_window_minutes * 60

    for w in window_data.itertuples():
        mask = (timeline >= w.window_start) & (timeline < w.window_end)
        if mask.any():
            # Sample at the end of each five-minute step so a window shorter than a
            # few steps still shows its build-up.
            elapsed = (timeline[mask] - w.window_start).total_seconds() + 300
            open_now[mask] = w.open_positions * np.minimum(elapsed / window_seconds, 1.0)

    return pd.DataFrame({
        "timestamp": timeline,
        "cumulative_gross": np.zeros(len(timeline)),
        "net_exposure": open_now / 2.0,
        "margin_locked": open_now * config.MARGIN_RATE_EQUITIES,
    })

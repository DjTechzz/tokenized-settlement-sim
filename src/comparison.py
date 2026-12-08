"""
Side-by-side comparison of the settlement models.

Builds display tables (values pre-formatted as strings) and a `summary` dict of raw
numbers for anything that wants to compute with them.
"""

import pandas as pd

from src import config

TRADITIONAL = "Traditional (T+2)"


def yen(v) -> str:
    """Compact yen figure: ¥1.23T, ¥45.6B, ¥7.8M."""
    if isinstance(v, str):
        return v
    sign = "-" if v < 0 else ""
    av = abs(v)
    if av >= 1e12:
        return f"{sign}¥{av/1e12:.2f}T"
    if av >= 1e9:
        return f"{sign}¥{av/1e9:.1f}B"
    if av >= 1e6:
        return f"{sign}¥{av/1e6:.1f}M"
    return f"{sign}¥{av:,.0f}"


def _signed_yen(v) -> str:
    return ("+" if v > 0 else "") + yen(v)


def models(traditional: dict, tokenized: dict) -> list:
    """(key, label, results) for each model, slowest settlement first."""
    hybrid, hybrid_1h = tokenized["hybrid"], tokenized["hybrid_1h"]
    return [
        ("traditional", TRADITIONAL, traditional),
        ("hybrid_1h", f"Hybrid {hybrid_1h['netting_window_minutes']} min", hybrid_1h),
        ("hybrid", f"Hybrid {hybrid['netting_window_minutes']} min", hybrid),
        ("atomic", "Atomic", tokenized["atomic"]),
    ]


def _table(rows: list, labels: list) -> pd.DataFrame:
    """rows: [(metric, [value per model])] -> DataFrame with a column per model."""
    return pd.DataFrame([{"Metric": metric, **dict(zip(labels, values))} for metric, values in rows])


def generate_comparison(traditional: dict, tokenized: dict, off_hours: pd.DataFrame) -> dict:
    """Compare the traditional engine's results with the three tokenized variants."""
    all_models = models(traditional, tokenized)
    labels = [label for _, label, _ in all_models]
    res = [r for _, _, r in all_models]
    tokenized_models = all_models[1:]

    gross = [traditional["gross_trade_value_yen"]] + [tokenized["gross_trade_value_yen"]] * 3
    delay = [
        f"{traditional['settlement_delay_hours']} hours",
        f"{tokenized['hybrid_1h']['settlement_delay_minutes']} minutes",
        f"{tokenized['hybrid']['settlement_delay_minutes']} minutes",
        f"{tokenized['atomic']['settlement_delay_seconds']} seconds",
    ]

    def prefunding(r):
        return r["prefunding_cash_yen"] + r["prefunding_securities_yen"]

    # What each tokenized variant changes relative to the traditional engine.
    changes = {}
    for key, label, r in tokenized_models:
        changes[key] = {
            "label": label,
            "collateral_freed_yen": traditional["total_capital_locked_yen"] - r["total_capital_locked_yen"],
            "collateral_freed_pct": 1.0 - r["total_capital_locked_yen"] / traditional["total_capital_locked_yen"],
            "extra_cash_yen": r["prefunding_cash_yen"] - traditional["prefunding_cash_yen"],
            "extra_securities_yen": r["prefunding_securities_yen"] - traditional["prefunding_securities_yen"],
            "extra_prefunding_yen": prefunding(r) - prefunding(traditional),
            "netting_lost_pts": (traditional["netting_ratio"] - r["netting_ratio"]) * 100,
            "exposure_reduction_pct": 1.0 - r["counterparty_exposure_yen_hours"]
            / max(traditional["counterparty_exposure_yen_hours"], 1.0),
        }

    results = {"changes": changes}

    results["table0_summary"] = pd.DataFrame([
        {
            "Compared with T+2": c["label"],
            "Collateral freed": f"{yen(c['collateral_freed_yen'])} ({c['collateral_freed_pct']:.0%})",
            "Extra cash to hold": _signed_yen(c["extra_cash_yen"]),
            "Extra stock to hold": _signed_yen(c["extra_securities_yen"]),
            "Netting given up": f"{c['netting_lost_pts']:.1f} pts",
            "Exposure (yen-hours)": f"-{c['exposure_reduction_pct']:.2%}",
        }
        for c in changes.values()
    ])

    results["table1_capital"] = _table([
        ("Gross trade value", [yen(g) for g in gross]),
        ("Value settled after netting", [yen(r["net_obligations_yen"]) for r in res]),
        ("Netting efficiency", [f"{r['netting_ratio']:.1%}" for r in res]),
        ("Peak margin locked", [yen(r["total_margin_locked_yen"]) for r in res]),
        ("Default fund", [yen(r["clearing_fund_yen"]) for r in res]),
        ("Collateral locked (margin + fund)", [yen(r["total_capital_locked_yen"]) for r in res]),
        ("Cash needed on hand to settle", [yen(r["prefunding_cash_yen"]) for r in res]),
        ("Stock needed on hand to settle", [yen(r["prefunding_securities_yen"]) for r in res]),
    ], labels)

    results["table2_risk"] = _table([
        ("Time from trade to settlement", delay),
        ("Peak unsettled value", [yen(r["peak_counterparty_exposure_yen"]) for r in res]),
        ("Exposure (yen-hours)", [f"{r['counterparty_exposure_yen_hours']:.2e}" for r in res]),
        ("Settlement fails", [f"{traditional['settlement_failures_count']:,}", "0", "0", "0"]),
        ("Fail penalties", [
            yen(traditional["failure_penalty_yen"] + traditional["failure_delay_penalty_yen"]),
            "¥0", "¥0", "¥0",
        ]),
    ], labels)

    results["table3_scenarios"] = pd.DataFrame({
        "Scenario": off_hours["scenario"],
        "Tokyo time": off_hours["jst_time"],
        "Assumed events / year": off_hours["events_per_year"],
        "Assumed next-open gap": off_hours["assumed_gap_pct"].map(lambda x: f"±{x:.1f}%"),
        "Assumed volume multiplier": off_hours["assumed_volume_multiplier"].map(lambda x: f"{x:.2f}×"),
        "Volume per event": off_hours["per_event_volume_yen"].map(yen),
        "Volume per year": off_hours["annual_volume_yen"].map(yen),
    })
    annual_off_hours = float(off_hours["annual_volume_yen"].sum())

    results["table4_operations"] = pd.DataFrame([
        {
            "Metric": "Reconciliation steps per day",
            TRADITIONAL: str(traditional["reconciliation_steps"]),
            "Tokenized": "0 (one shared ledger)",
        },
        {
            "Metric": "Compliance review",
            TRADITIONAL: f"{traditional['compliance_flagged_trades']:,} trades flagged for manual review "
                         f"({traditional['compliance_check_hours']:,.0f} staff-hours)",
            "Tokenized": f"All {tokenized['compliance_checks_count']:,} trades checked in code "
                         f"({tokenized['compliance_check_total_hours']:.1f} compute-hours)",
        },
        {
            "Metric": "Resolving settlement fails",
            TRADITIONAL: f"{traditional['settlement_failures_count']:,} fails, "
                         f"{traditional['failure_resolution_hours']:,.0f} staff-hours",
            "Tokenized": "None (an unfunded trade does not execute)",
        },
        {
            "Metric": "Trade reporting lag",
            TRADITIONAL: f"{traditional['reporting_lag_hours']} hours (end-of-day batch)",
            "Tokenized": "None (visible on the ledger)",
        },
        {
            "Metric": "Hours open per day",
            TRADITIONAL: f"{traditional['trading_hours_used']:g} of {config.TOTAL_HOURS_PER_DAY}",
            "Tokenized": f"{tokenized['trading_hours_used']:g} of {config.TOTAL_HOURS_PER_DAY}",
        },
    ])

    results["summary"] = {
        "changes": changes,
        "atomic_cash_no_reuse_yen": tokenized["atomic"]["prefunding_cash_no_reuse_yen"],
        "failures_avoided": traditional["settlement_failures_count"],
        "annual_off_hours_volume_yen": annual_off_hours,
    }
    return results

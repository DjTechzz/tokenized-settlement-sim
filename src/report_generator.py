"""
Charts and the HTML report.

Colour identifies the settlement model and is the same in every chart. The four hues
are a colour-blind-safe set; axis labels name each bar so colour is never the only cue.
"""

import os
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

from src import config
from src.comparison import models, yen

INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
NEUTRAL = "#8c8c8c"

MODEL_COLORS = {
    "traditional": "#257de0",
    "hybrid_1h": "#f47230",
    "hybrid": "#00b894",
    "atomic": "#f2a600",
}

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 11,
    "text.color": INK,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 12,
    "axes.labelsize": 10.5,
    "axes.labelcolor": INK_SECONDARY,
    "axes.edgecolor": AXIS,
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.facecolor": "white",
    "figure.facecolor": "white",
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "grid.linestyle": "-",
    "xtick.color": INK_SECONDARY,
    "ytick.color": INK_SECONDARY,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.frameon": False,
    "legend.fontsize": 10,
    "figure.dpi": 150,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.25,
})



def _yen_tick(x, pos=None) -> str:
    """Axis tick: ¥2T, ¥1.5T, ¥300B — no trailing zeros."""
    if x == 0:
        return "0"
    for unit, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(x) >= unit:
            return f"¥{x/unit:g}{suffix}"
    return f"¥{x:,.0f}"


_yen_axis = mticker.FuncFormatter(_yen_tick)


def generate_all_charts(
    traditional: dict,
    tokenized: dict,
    off_hours: pd.DataFrame,
    output_dir: str,
) -> dict:
    """Write every chart to `output_dir` and return {name: path}."""
    os.makedirs(output_dir, exist_ok=True)
    all_models = models(traditional, tokenized)
    return {
        "trading_hours": _chart_trading_hours(output_dir),
        "unsettled_value": _chart_unsettled_value(all_models, output_dir),
        "collateral_and_prefunding": _chart_collateral_and_prefunding(all_models, output_dir),
        "netting": _chart_netting(all_models, output_dir),
        "off_hours_scenarios": _chart_off_hours_scenarios(off_hours, output_dir),
    }


def _save(fig, output_dir: str, name: str) -> str:
    path = os.path.join(output_dir, name)
    fig.savefig(path)
    plt.close(fig)
    return path


def _model_bars(ax, all_models, values, fmt, title: str):
    """One thin bar per settlement model, value on the cap."""
    x = np.arange(len(values))
    ax.bar(x, values, width=0.4, color=[MODEL_COLORS[key] for key, _, _ in all_models], zorder=2)

    top = max(max(values), 1e-9)
    for xi, v in zip(x, values):
        ax.text(xi, v + top * 0.02, fmt(v), ha="center", va="bottom", fontsize=10, color=INK)

    ax.set_xticks(x, [label.replace(" ", "\n", 1) for _, label, _ in all_models])
    ax.set_ylim(0, top * 1.14)
    ax.set_title(title, fontsize=11.5)
    ax.yaxis.grid(True)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(length=0)


def _chart_trading_hours(output_dir: str) -> str:
    """When trading is possible on the Tokyo clock."""
    fig, ax = plt.subplots(figsize=(11, 3.0))

    # Scheduled US releases land at these Tokyo times (they move an hour with US DST).
    for start, end, label in [(3.0, 4.0, "FOMC decision"), (21.5, 22.5, "US CPI / jobs data")]:
        ax.axvspan(start, end, color=GRID, zorder=0)
        ax.text((start + end) / 2, 1.62, label, ha="center", va="bottom",
                fontsize=9.5, color=INK_SECONDARY)

    sessions = [(open_, close - open_) for open_, close in config.TSE_SESSIONS]
    ax.broken_barh(sessions, (0.86, 0.28), facecolors=MODEL_COLORS["traditional"], zorder=2)
    ax.broken_barh([(0, 24)], (-0.14, 0.28), facecolors=NEUTRAL, zorder=2)

    ax.set_yticks([1, 0], [f"TSE sessions ({config.TSE_OPEN_HOURS:g} h)", "Always-open venue (24 h)"])
    ax.set_ylim(-0.6, 1.95)
    ax.set_xlim(0, 24)
    ax.set_xticks(range(0, 25, 3), [f"{h:02d}:00" for h in range(0, 25, 3)])
    ax.set_xlabel("Tokyo time")
    ax.set_title("Hours of the day when trading is possible")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0, labelcolor=INK)

    return _save(fig, output_dir, "chart1_trading_hours.png")


def _chart_unsettled_value(all_models, output_dir: str) -> str:
    """Value traded but not yet settled, from the open to past T+2."""
    fig, ax = plt.subplots(figsize=(11, 5))

    first_open, last_close = config.TSE_SESSIONS[0][0], config.TSE_SESSIONS[-1][1]
    peak = 0.0
    for key, label, r in all_models:
        ts = r["exposure_timeseries"]
        if ts.empty:
            continue
        opening = ts["timestamp"].iloc[0].normalize() + pd.Timedelta(hours=first_open)
        hours = (ts["timestamp"] - opening).dt.total_seconds() / 3600
        ax.plot(hours, ts["net_exposure"], color=MODEL_COLORS[key], linewidth=1.5,
                solid_joinstyle="round", solid_capstyle="round", label=label, zorder=3)
        peak = max(peak, ts["net_exposure"].max())

    for x, label in [
        (last_close - first_open, "Market close"),
        (config.TRADITIONAL_SETTLEMENT_DELAY_HOURS, "T+2 settlement"),
    ]:
        ax.axvline(x, color=AXIS, linewidth=0.8, zorder=1)
        ax.text(x + 0.5, peak * 1.1, label, fontsize=9.5, color=INK_SECONDARY, va="top")

    ax.set_xlim(-1, 56)
    ax.set_ylim(0, peak * 1.12)
    ax.set_xticks(range(0, 57, 8))
    ax.set_xlabel("Hours after the open on trade date")
    ax.yaxis.set_major_formatter(_yen_axis)
    ax.yaxis.grid(True)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_title("Value traded but not yet settled")
    ax.legend(loc="center right")

    return _save(fig, output_dir, "chart2_unsettled_value.png")


def _chart_collateral_and_prefunding(all_models, output_dir: str) -> str:
    """The trade-off: collateral falls as settlement speeds up, pre-funding rises."""
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6))

    panels = [
        ("Collateral locked", "total_capital_locked_yen"),
        ("Cash needed on hand", "prefunding_cash_yen"),
        ("Stock needed on hand", "prefunding_securities_yen"),
    ]
    for ax, (title, field) in zip(axes, panels):
        _model_bars(ax, all_models, [r[field] for _, _, r in all_models], yen, title)
        ax.yaxis.set_major_formatter(_yen_axis)

    fig.suptitle("Collateral and pre-funding by settlement model",
                 x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.text(0.01, 0.905, "Collateral is margin plus default fund. Each panel has its own scale.",
             fontsize=10, color=INK_SECONDARY)
    fig.tight_layout(rect=(0, 0, 1, 0.9))

    return _save(fig, output_dir, "chart3_collateral_and_prefunding.png")


def _chart_netting(all_models, output_dir: str) -> str:
    """How much netting each model keeps, and what is left to settle."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.6))

    _model_bars(ax1, all_models, [r["netting_ratio"] * 100 for _, _, r in all_models],
                lambda v: f"{v:.1f}%", "Share of gross value netted away")
    ax1.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))

    _model_bars(ax2, all_models, [r["net_obligations_yen"] for _, _, r in all_models],
                yen, "Value left to settle")
    ax2.yaxis.set_major_formatter(_yen_axis)

    fig.suptitle("Netting by settlement model", x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))

    return _save(fig, output_dir, "chart4_netting.png")


def _chart_off_hours_scenarios(off_hours: pd.DataFrame, output_dir: str) -> str:
    """Illustrative annual off-hours volume per scenario. One series, so one colour."""
    df = off_hours.sort_values("annual_volume_yen")
    fig, ax = plt.subplots(figsize=(11, 0.6 * len(df) + 1.6))

    ax.barh(df["scenario"], df["annual_volume_yen"], height=0.42,
            color=MODEL_COLORS["traditional"], zorder=2)
    longest = df["annual_volume_yen"].max()
    for y, (volume, per_year) in enumerate(zip(df["annual_volume_yen"], df["events_per_year"])):
        ax.text(volume + longest * 0.012, y, f"{yen(volume)}  ·  {per_year:g} a year",
                va="center", fontsize=10, color=INK)

    ax.set_xlim(0, longest * 1.25)
    ax.xaxis.set_major_formatter(_yen_axis)
    ax.xaxis.grid(True)
    ax.set_axisbelow(True)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(length=0)
    ax.tick_params(axis="y", labelcolor=INK)
    ax.set_xlabel("Assumed volume per year")
    ax.set_title("Illustrative off-hours volume by scenario (assumptions, not measurements)")

    return _save(fig, output_dir, "chart5_off_hours_scenarios.png")


def generate_html_report(
    comparison: dict,
    chart_paths: dict,
    traditional: dict,
    tokenized: dict,
    metadata: dict,
    output_dir: str,
) -> str:
    """Write report.html next to the charts and return its path."""
    summary = comparison["summary"]
    hybrid, atomic = summary["changes"]["hybrid"], summary["changes"]["atomic"]

    def table(name: str) -> str:
        return comparison[name].to_html(index=False, classes="data-table", border=0)

    def chart(name: str, alt: str) -> str:
        return f'<figure><img src="{os.path.basename(chart_paths[name])}" alt="{alt}"></figure>'

    def signed(v: float) -> str:
        return ("+" if v > 0 else "") + yen(v)

    trade_date = metadata.get("trade_date", "")
    if hasattr(trade_date, "strftime"):
        trade_date = trade_date.strftime("%Y-%m-%d")

    real_value = metadata.get("real_total_value_yen")
    real_value_line = (
        f"<li>Real traded value that day: {yen(real_value)} (J-Quants daily bars)</li>" if real_value else ""
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Tokenized vs traditional equity settlement — simulation report</title>
<style>
    body {{
        font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
        max-width: 1080px; margin: 0 auto; padding: 40px 24px;
        background: #f9f9f9; color: {INK}; line-height: 1.5;
    }}
    h1 {{ font-size: 1.7em; margin-bottom: 4px; }}
    h2 {{ font-size: 1.25em; margin-top: 48px; }}
    .meta, figcaption, .note {{ color: {INK_SECONDARY}; font-size: 0.92em; }}
    .summary {{ background: #fff; border: 1px solid {GRID}; border-radius: 8px; padding: 20px 24px; margin: 24px 0; }}
    .summary h2 {{ margin-top: 0; }}
    .data-table {{ width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 0.93em; background: #fff; }}
    .data-table th {{ text-align: left; padding: 9px 12px; border-bottom: 2px solid {AXIS}; font-weight: 600; }}
    .data-table td {{ padding: 8px 12px; border-bottom: 1px solid {GRID}; font-variant-numeric: tabular-nums; }}
    figure {{ margin: 24px 0; }}
    figure img {{ max-width: 100%; background: #fff; border: 1px solid {GRID}; border-radius: 8px; }}
    .caveat {{ background: #fff; border-left: 3px solid {AXIS}; padding: 12px 16px; margin: 16px 0; }}
    footer {{ margin-top: 56px; padding-top: 16px; border-top: 1px solid {GRID}; color: {INK_SECONDARY}; font-size: 0.88em; }}
</style>
</head>
<body>

<h1>Tokenized vs traditional equity settlement</h1>
<p class="meta">Simulated day: {trade_date} &nbsp;·&nbsp; {metadata.get('n_trades', 0):,} trades &nbsp;·&nbsp;
{yen(metadata.get('total_value_yen', 0))} traded &nbsp;·&nbsp; seed {metadata.get('seed', '')} &nbsp;·&nbsp;
generated {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>

<div class="summary">
<h2>What this run shows</h2>
<p>The same {metadata.get('n_trades', 0):,} trades were settled four ways: netted once and settled two
days later (T+2, as on the Tokyo Stock Exchange today), netted in {tokenized['hybrid_1h']['netting_window_minutes']}-minute
and {tokenized['hybrid']['netting_window_minutes']}-minute windows, and settled one by one within seconds (atomic).</p>
<p>Faster settlement swaps one cost for another. Less value sits unsettled, so less collateral is needed
against default. But less is netted away, so more cash and stock must already be in place when each
settlement happens.</p>
{table('table0_summary')}
<p>In this run, {hybrid['label'].lower()} netting freed {yen(hybrid['collateral_freed_yen'])} of collateral
({hybrid['collateral_freed_pct']:.0%}) and changed the cash and stock needed on hand by
{signed(hybrid['extra_cash_yen'])} and {signed(hybrid['extra_securities_yen'])}. Atomic settlement needed no
collateral and changed them by {signed(atomic['extra_cash_yen'])} and {signed(atomic['extra_securities_yen'])},
assuming cash and stock received can be reused at once. With no reuse, buyers would need the full
{yen(summary['atomic_cash_no_reuse_yen'])} in cash.</p>
<p class="note">These are outputs of a simplified model on simulated trades. Read the limitations at the end
before quoting any number.</p>
</div>

<h2>1. Collateral and liquidity</h2>
{table('table1_capital')}
{chart('collateral_and_prefunding', 'Collateral locked, cash needed and stock needed, by settlement model')}
<p class="note">"Needed on hand" is the smallest amount participants must hold in advance so that no settlement
is short, if everyone starts the day with nothing and can reuse whatever they receive. Under T+2 that amount
is due two days after the trade; in the tokenized models it is due at the moment of settlement.</p>

<h2>2. Settlement risk</h2>
{table('table2_risk')}
{chart('unsettled_value', 'Value traded but not yet settled, over time, by settlement model')}

<h2>3. Netting</h2>
<p>End-of-day netting removed {traditional['netting_ratio']:.1%} of gross value in this run.
{tokenized['hybrid_1h']['netting_window_minutes']}-minute windows removed {tokenized['hybrid_1h']['netting_ratio']:.1%},
{tokenized['hybrid']['netting_window_minutes']}-minute windows {tokenized['hybrid']['netting_ratio']:.1%}, and atomic
settlement none. These ratios come out of the simulated trades; they depend heavily on how many trades there
are and how concentrated the participants are.</p>
{chart('netting', 'Netting efficiency and value left to settle, by settlement model')}

<h2>4. Trading outside exchange hours (illustrative)</h2>
<div class="caveat">Everything in this section is an assumption. The scenarios, how often they occur, the size
of the next-open gap and the volume multiplier are not measured from market data, and volume traded off-hours
may simply be volume that would otherwise trade at the next open.</div>
{chart('trading_hours', 'Hours of the day when trading is possible')}
{table('table3_scenarios')}
{chart('off_hours_scenarios', 'Illustrative annual off-hours volume by scenario')}
<p>Sum across scenarios: {yen(summary['annual_off_hours_volume_yen'])} a year.</p>

<h2>5. Operations (illustrative)</h2>
<p class="note">The traditional-side figures here are assumptions set in <code>src/config.py</code>.</p>
{table('table4_operations')}

<h2>Limitations</h2>
<ul>
    <li><strong>The trades are simulated.</strong> Trade sizes, timing and who trades with whom are generated.
        In real-data mode only each stock's daily price range, volume and value are real.</li>
    <li><strong>Margin is a flat {config.MARGIN_RATE_EQUITIES:.0%} of open positions</strong>, not JSCC's
        VaR-based method, so collateral figures do not match published JSCC totals.</li>
    <li><strong>One day in isolation.</strong> Under T+2, two days of positions are open at once.</li>
    <li><strong>Pre-funding is a lower bound.</strong> It assumes instant reuse of incoming cash and stock,
        and that participants hold no inventory at the start of the day.</li>
    <li><strong>The hybrid default fund is scaled</strong> in proportion to peak open positions. That is a
        modelling choice.</li>
    <li><strong>Fail rates, penalties and operations figures are assumptions.</strong></li>
    <li><strong>Costs of a tokenized system are not modelled:</strong> transaction fees, finality and
        operational risk, custody, legal and regulatory change.</li>
</ul>

<h2>Sources</h2>
<ul>
    <li>Trade data: {metadata.get('data_source', 'Synthetic')}</li>
    {real_value_line}
    <li>JSCC margin method for cash products:
        <a href="https://www.jpx.co.jp/jscc/en/cash/cash/margin.html">jpx.co.jp/jscc/en/cash/cash/margin.html</a></li>
    <li>JSCC clearing fund ({yen(config.CLEARING_FUND_TOTAL_YEN)}, 30 Dec 2025):
        <a href="https://www.jpx.co.jp/jscc/en/cash/cash/clearing-fund.html">jpx.co.jp/jscc/en/cash/cash/clearing-fund.html</a></li>
    <li>JSCC netting:
        <a href="https://www.jpx.co.jp/jscc/en/cash/cash/assumption-obligation/netting.html">jpx.co.jp/jscc/en/cash/cash/assumption-obligation/netting.html</a></li>
    <li>TSE trading hours:
        <a href="https://www.jpx.co.jp/english/equities/trading/domestic/01.html">jpx.co.jp/english/equities/trading/domestic/01.html</a></li>
</ul>

<footer>
    <p>An independent project. Not affiliated with or endorsed by Japan Exchange Group, the Tokyo Stock
    Exchange or JSCC. Not investment advice.</p>
</footer>

</body>
</html>"""

    path = os.path.join(output_dir, "report.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path

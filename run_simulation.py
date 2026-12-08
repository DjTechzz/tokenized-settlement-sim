#!/usr/bin/env python3
"""
Tokenized vs traditional equity settlement simulation.

Settles one day of trades four ways — T+2 with end-of-day netting, two short netting
windows, and trade-by-trade atomic settlement — and writes a comparison report.

Usage:
    python run_simulation.py                  # synthetic day, 5M trades (about a minute)
    python run_simulation.py --fast           # synthetic day, 50K trades (seconds)
    python run_simulation.py --real --date 2025-11-14
                                              # real daily prices/volumes from J-Quants;
                                              # needs JQUANTS_API_KEY in the environment

Output:
    output/report.html and output/chart*.png
"""

import argparse
import os
import sys
import time

import numpy as np

from src import config
from src.comparison import generate_comparison, yen
from src.data_generator import generate_trading_day, off_hours_scenarios
from src.engine_tokenized import run as run_tokenized
from src.engine_traditional import run as run_traditional
from src.report_generator import generate_all_charts, generate_html_report


def parse_args():
    parser = argparse.ArgumentParser(
        description="Tokenized vs traditional equity settlement simulation"
    )
    parser.add_argument("--trades", type=int, default=None,
                        help=f"Number of synthetic trades (default: {config.NUM_TRADES_PER_DAY:,})")
    parser.add_argument("--daily-value", type=float, default=None,
                        help=f"Target daily traded value in yen (default: {config.DAILY_TRADING_VALUE_YEN:,.0f})")
    parser.add_argument("--seed", type=int, default=config.RANDOM_SEED,
                        help=f"Random seed (default: {config.RANDOM_SEED})")
    parser.add_argument("--output-dir", type=str, default="output",
                        help="Output directory (default: output)")
    parser.add_argument("--fast", action="store_true",
                        help="Use 50K synthetic trades for a quick look. Netting is much "
                             "weaker with so few trades, so do not read the numbers closely.")
    parser.add_argument("--real", action="store_true",
                        help="Use real daily prices and volumes from the J-Quants API")
    parser.add_argument("--date", type=str, default="2025-11-14",
                        help="Trading date for --real (default: 2025-11-14)")
    parser.add_argument("--multiplier", type=int, default=50,
                        help="Trades per stock in --real mode scale with this (default: 50)")
    return parser.parse_args()


def main():
    args = parse_args()
    project_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(project_dir, args.output_dir)

    print("=" * 70)
    print("  TOKENIZED vs TRADITIONAL EQUITY SETTLEMENT SIMULATION")
    print("=" * 70)
    print()

    # Step 1: trades
    t0 = time.time()
    if args.real:
        # Imported here so synthetic mode does not need requests or pyarrow.
        from src.jquants_fetcher import generate_trades_from_real_data

        print(f"[1/5] Building trades from J-Quants daily data for {args.date}...")
        try:
            data = generate_trades_from_real_data(
                trade_date=args.date,
                trades_per_stock_multiplier=args.multiplier,
                seed=args.seed,
            )
        except RuntimeError as err:   # missing API key
            sys.exit(f"error: {err}")
    else:
        n_trades = args.trades or (50_000 if args.fast else config.NUM_TRADES_PER_DAY)
        print(f"[1/5] Generating {n_trades:,} synthetic trades (seed {args.seed})...")
        data = generate_trading_day(
            n_trades=n_trades,
            daily_value=args.daily_value or config.DAILY_TRADING_VALUE_YEN,
            seed=args.seed,
        )

    trades, metadata = data["trades"], data["metadata"]
    print(f"       Total value: {yen(metadata['total_value_yen'])}")
    print(f"       Trades: {metadata['n_trades']:,}   Stocks: {metadata['n_stocks_traded']:,}   "
          f"Participants: {metadata['n_participants_active']}")
    print(f"       Done in {time.time()-t0:.1f}s")
    print()

    # Step 2: traditional engine
    print("[2/5] Engine A: T+2 with end-of-day netting...")
    t0 = time.time()
    traditional = run_traditional(trades, np.random.default_rng(args.seed))
    print(f"       Netting efficiency: {traditional['netting_ratio']:.1%}")
    print(f"       Collateral locked:  {yen(traditional['total_capital_locked_yen'])}")
    print(f"       Cash / stock needed on hand: {yen(traditional['prefunding_cash_yen'])} / "
          f"{yen(traditional['prefunding_securities_yen'])}")
    print(f"       Settlement fails: {traditional['settlement_failures_count']:,}")
    print(f"       Done in {time.time()-t0:.1f}s")
    print()

    # Step 3: tokenized engine
    print("[3/5] Engine B: netting windows and atomic settlement...")
    t0 = time.time()
    tokenized = run_tokenized(trades)
    for key in ("hybrid_1h", "hybrid"):
        r = tokenized[key]
        print(f"       Hybrid {r['netting_window_minutes']:>2} min — netting {r['netting_ratio']:.1%}, "
              f"collateral {yen(r['total_capital_locked_yen'])}, "
              f"cash / stock {yen(r['prefunding_cash_yen'])} / {yen(r['prefunding_securities_yen'])}")
    r = tokenized["atomic"]
    print(f"       Atomic        — netting 0.0%, collateral {yen(r['total_capital_locked_yen'])}, "
          f"cash / stock {yen(r['prefunding_cash_yen'])} / {yen(r['prefunding_securities_yen'])}")
    print(f"       Done in {time.time()-t0:.1f}s")
    print()

    # Step 4: comparison
    print("[4/5] Comparing...")
    # Base the illustrative off-hours scenarios on the real day's value when we have it.
    off_hours = off_hours_scenarios(
        daily_value_yen=metadata.get("real_total_value_yen", metadata["total_value_yen"])
    )
    comparison = generate_comparison(traditional, tokenized, off_hours)
    print()

    # Step 5: report
    print(f"[5/5] Writing report and charts to {output_dir}/...")
    chart_paths = generate_all_charts(traditional, tokenized, off_hours, output_dir)
    report_path = generate_html_report(
        comparison, chart_paths, traditional, tokenized, metadata, output_dir
    )
    print()

    print("=" * 70)
    print("  COMPARED WITH T+2")
    print("=" * 70)
    for change in comparison["summary"]["changes"].values():
        print(f"  {change['label']:<14} collateral freed {yen(change['collateral_freed_yen']):>8}   "
              f"extra cash {yen(change['extra_cash_yen']):>8}   "
              f"extra stock {yen(change['extra_securities_yen']):>8}   "
              f"exposure -{change['exposure_reduction_pct']:.2%}")
    print()
    print(f"  Report: file://{os.path.abspath(report_path)}")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

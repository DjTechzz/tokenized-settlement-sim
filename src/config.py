"""
Model parameters for the settlement simulation.

Every value is tagged:

  [source]      Published figure. The URL is where it was read; re-check before relying on it.
  [assumption]  A modelling choice with no published source behind it. Change it freely —
                the headline results are sensitive to these.

Nothing here is an official JPX / JSCC number unless tagged [source].
"""

# =============================================================================
# SETTLEMENT TIMING
# =============================================================================

# Japanese cash equities settle on T+2 (two business days after trade date).
# Modelled as a flat 48 hours; weekends and holidays are ignored. [assumption]
TRADITIONAL_SETTLEMENT_DELAY_HOURS = 48

# Atomic settlement delay: one Ethereum slot. Any chain with fast finality would do;
# the results barely change between 1 and 60 seconds. [assumption]
TOKENIZED_SETTLEMENT_DELAY_SECONDS = 12

# Netting window of the default hybrid variant. A 60-minute variant is always run too.
HYBRID_NETTING_WINDOW_MINUTES = 15

# =============================================================================
# MARGIN AND DEFAULT FUND
# =============================================================================

# Margin as a flat share of each participant's open net position. [assumption]
# JSCC's real method is VaR-based (1-day holding period, 250-day reference period,
# 99% confidence) and position-specific; a flat rate is a crude stand-in.
#   https://www.jpx.co.jp/jscc/en/cash/cash/margin.html
# For scale: JSCC reported JPY 77.8bn of required initial margin for cash products
# on 30 Dec 2025 [source, same page]. This model does not reproduce that figure.
MARGIN_RATE_EQUITIES = 0.08

# Required clearing fund for cash products, JPY 28.8bn as of 30 Dec 2025. [source]
#   https://www.jpx.co.jp/jscc/en/cash/cash/clearing-fund.html
# The traditional engine carries it in full. The hybrid engine scales it by the ratio
# of its peak open positions to the full-day open positions [assumption]. Atomic
# settlement has no guarantee period, so it carries none.
CLEARING_FUND_TOTAL_YEN = 28_800_000_000

# =============================================================================
# SETTLEMENT FAILS  (all [assumption] — not checked against JSCC rules or statistics)
# =============================================================================

TRADITIONAL_FAILURE_RATE = 0.015        # share of net delivery obligations that fail
FAILURE_PENALTY_RATE_PER_DAY = 0.0004   # fails charge, per yen of failed value per day
FAILURE_DELAY_PENALTY_RATE = 0.0002     # additional delay charge
FAILURE_RESOLUTION_COST_HOURS = 2       # staff hours to resolve one fail

# =============================================================================
# TSE CASH EQUITY TRADING HOURS  [source]
#   https://www.jpx.co.jp/english/equities/trading/domestic/01.html
# =============================================================================

# (open, close) in hours of the day, JST. Afternoon close moved to 15:30 in Nov 2024.
TSE_SESSIONS = ((9.0, 11.5), (12.5, 15.5))
TSE_OPEN_HOURS = sum(close - open_ for open_, close in TSE_SESSIONS)  # 5.5
TOTAL_HOURS_PER_DAY = 24

# =============================================================================
# SYNTHETIC MARKET  (all [assumption], chosen to be the right order of magnitude)
# =============================================================================

# Daily trading value. JPX publishes actual figures here:
#   https://www.jpx.co.jp/english/markets/statistics-equities/daily/
DAILY_TRADING_VALUE_YEN = 5_500_000_000_000  # JPY 5.5 trillion

NUM_ACTIVE_STOCKS = 200            # synthetic universe, Pareto-weighted by volume
NUM_TRADES_PER_DAY = 5_000_000
NUM_CLEARING_PARTICIPANTS = 121
TOP_10_VOLUME_SHARE = 0.60         # top 10 participants' share of volume
FOREIGN_INVESTOR_TURNOVER_SHARE = 0.60

# =============================================================================
# OFF-HOURS SCENARIOS  [assumption]
# =============================================================================

# Share of a day's value traded in the first 15 minutes after the open. Used as the
# base for the illustrative off-hours volume scenarios in data_generator.py.
FIRST_15MIN_VOLUME_SHARE = 0.09

# =============================================================================
# OPERATIONS  (all [assumption])
# =============================================================================

MANUAL_COMPLIANCE_CHECK_MINUTES = 5   # per flagged trade
MANUAL_COMPLIANCE_FLAG_RATE = 0.02    # share of trades needing manual review
AUTOMATED_COMPLIANCE_CHECK_MS = 50    # per trade
DAILY_RECONCILIATION_STEPS = 150
TRADITIONAL_REPORTING_LAG_HOURS = 6

# =============================================================================
# REPRODUCIBILITY
# =============================================================================

RANDOM_SEED = 42

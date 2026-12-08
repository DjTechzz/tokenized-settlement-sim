"""
Synthetic trade data.

Generates one trading day with a concentrated stock universe, concentrated clearing
participants and a U-shaped intraday volume curve, plus a table of illustrative
off-hours scenarios. Sizes are set in config.py.
"""

from datetime import datetime

import numpy as np
import pandas as pd

from src import config

SESSION_START_HOUR = config.TSE_SESSIONS[0][0]
# Minutes after the first open at which each session starts and ends.
_SESSION_MINUTES = [
    (int(round((open_ - SESSION_START_HOUR) * 60)), int(round((close - SESSION_START_HOUR) * 60)))
    for open_, close in config.TSE_SESSIONS
]
MINUTES_IN_DAY = _SESSION_MINUTES[-1][1]   # 390: 09:00 to 15:30


def generate_stock_universe(rng: np.random.Generator) -> pd.DataFrame:
    """Stock universe with Pareto-distributed volume weights."""
    sectors = [
        "Automotive", "Electronics", "Banking", "Pharma", "Telecom",
        "Trading", "Insurance", "Real Estate", "Materials", "Retail",
    ]
    stocks = []
    for i in range(config.NUM_ACTIVE_STOCKS):
        code = f"{1300 + i * 20}"
        stocks.append({
            "stock_code": code,
            "name": f"Stock_{code}",
            "sector": rng.choice(sectors),
            "price_yen": int(rng.lognormal(mean=7.5, sigma=0.8)),
            "foreign_ownership_pct": rng.uniform(10, 70),
        })
    df = pd.DataFrame(stocks)

    raw_weights = np.sort(rng.pareto(a=1.2, size=len(df)) + 1)[::-1]
    df["volume_weight"] = raw_weights / raw_weights.sum()
    return df


def generate_participants(rng: np.random.Generator) -> pd.DataFrame:
    """Anonymous clearing participants; the top 10 carry TOP_10_VOLUME_SHARE of volume."""
    n = config.NUM_CLEARING_PARTICIPANTS
    df = pd.DataFrame({
        "participant_id": [f"CP_{i:03d}" for i in range(n)],
        "name": [f"Broker_{i:03d}" for i in range(n)],
        "is_foreign": rng.random(n) < config.FOREIGN_INVESTOR_TURNOVER_SHARE,
        "tier": ["major" if i < 10 else ("mid" if i < 30 else "small") for i in range(n)],
    })

    rest = 1.0 - config.TOP_10_VOLUME_SHARE
    weights = np.zeros(n)
    weights[:10] = rng.dirichlet(np.ones(10)) * config.TOP_10_VOLUME_SHARE
    weights[10:30] = rng.dirichlet(np.ones(20)) * rest * 0.625
    weights[30:] = rng.dirichlet(np.ones(n - 30)) * rest * 0.375
    df["volume_weight"] = weights
    return df


def intraday_volume_curve() -> np.ndarray:
    """
    Probability of a trade falling in each minute after the open (length MINUTES_IN_DAY).

    U-shaped within each session: heavy at the open, quiet mid-session, heaviest into
    the close. Zero during the lunch break. The shape is an assumption, not a fit.
    """
    minutes = np.arange(MINUTES_IN_DAY)
    weights = np.zeros(MINUTES_IN_DAY)

    (am_start, am_end), (pm_start, pm_end) = _SESSION_MINUTES
    am = (minutes >= am_start) & (minutes < am_end)
    t = (minutes[am] - am_start) / (am_end - am_start)
    weights[am] = 1.5 * np.exp(-3 * t) + 0.5 + 0.8 * np.exp(-5 * (1 - t))

    pm = (minutes >= pm_start) & (minutes < pm_end)
    t = (minutes[pm] - pm_start) / (pm_end - pm_start)
    weights[pm] = 0.8 * np.exp(-3 * t) + 0.4 + 2.0 * np.exp(-4 * (1 - t))

    return weights / weights.sum()


def sample_trade_times(n_trades: int, trade_date: datetime, rng: np.random.Generator):
    """
    Draw trade times from the intraday curve.

    Returns (timestamps, minutes_after_open), unsorted, one entry per trade. Every
    timestamp falls strictly inside a session.
    """
    minutes = rng.choice(MINUTES_IN_DAY, size=n_trades, p=intraday_volume_curve())
    seconds = rng.integers(0, 60, size=n_trades)
    opening = pd.Timestamp(trade_date).normalize() + pd.Timedelta(hours=SESSION_START_HOUR)
    timestamps = opening + pd.to_timedelta(minutes * 60 + seconds, unit="s")
    return timestamps, minutes


def pick_counterparties(n_trades: int, participants: pd.DataFrame, rng: np.random.Generator):
    """
    Volume-weighted buyer and seller for each trade, never the same participant.

    When a draw pairs a participant with itself, both sides are redrawn. Redrawing only
    the seller would make large participants buy more often than they sell and build a
    systematic one-way position into the data.
    """
    p = participants["volume_weight"].values
    buyers = rng.choice(len(participants), size=n_trades, p=p)
    sellers = rng.choice(len(participants), size=n_trades, p=p)
    same = buyers == sellers
    while same.any():
        buyers[same] = rng.choice(len(participants), size=same.sum(), p=p)
        sellers[same] = rng.choice(len(participants), size=same.sum(), p=p)
        same = buyers == sellers
    ids = participants["participant_id"].values
    return ids[buyers], ids[sellers]


def generate_trading_day(
    trade_date: datetime = None,
    n_trades: int = None,
    daily_value: float = None,
    seed: int = None,
) -> dict:
    """
    Generate one synthetic trading day.

    Returns a dict with `trades`, `stocks`, `participants` and `metadata`.
    """
    if trade_date is None:
        trade_date = datetime(2025, 11, 14)
    if n_trades is None:
        n_trades = config.NUM_TRADES_PER_DAY
    if daily_value is None:
        daily_value = config.DAILY_TRADING_VALUE_YEN
    if seed is None:
        seed = config.RANDOM_SEED

    rng = np.random.default_rng(seed)

    stocks = generate_stock_universe(rng)
    participants = generate_participants(rng)

    timestamps, _ = sample_trade_times(n_trades, trade_date, rng)
    timestamps = timestamps.sort_values()

    stock_idx = rng.choice(len(stocks), size=n_trades, p=stocks["volume_weight"].values)
    buyer_ids, seller_ids = pick_counterparties(n_trades, participants, rng)

    # Lognormal trade sizes, rescaled to hit the target daily value.
    sigma = 1.0
    mu = np.log(daily_value / n_trades) - sigma ** 2 / 2
    trade_values = rng.lognormal(mean=mu, sigma=sigma, size=n_trades)
    trade_values *= daily_value / trade_values.sum()

    # Whole lots of 100 shares, at least one lot.
    stock_prices = stocks["price_yen"].values[stock_idx]
    shares = np.maximum(np.round(trade_values / stock_prices / 100).astype(np.int64), 1) * 100

    trades = pd.DataFrame({
        "trade_id": [f"T_{i:07d}" for i in range(n_trades)],
        "timestamp": timestamps,
        "stock_code": stocks["stock_code"].values[stock_idx],
        "stock_price": stock_prices,
        "shares": shares,
        "trade_value_yen": shares * stock_prices,
        "buyer_id": buyer_ids,
        "seller_id": seller_ids,
    })

    metadata = {
        "trade_date": trade_date,
        "data_source": "Synthetic (see src/data_generator.py)",
        "n_trades": n_trades,
        "total_value_yen": trades["trade_value_yen"].sum(),
        "target_value_yen": daily_value,
        "n_stocks_traded": trades["stock_code"].nunique(),
        "n_participants_active": len(set(trades["buyer_id"]) | set(trades["seller_id"])),
        "seed": seed,
    }

    return {
        "trades": trades,
        "stocks": stocks,
        "participants": participants,
        "metadata": metadata,
    }


# Illustrative off-hours scenarios. Every number below is an assumption.
#
# The times are when these things happen on the Tokyo clock (US releases move by an
# hour with US daylight saving). `events_per_year` is a guess at how many are big
# enough to move Japanese equities. `assumed_gap_pct` and `assumed_volume_multiplier`
# are not measured from market data.
OFF_HOURS_SCENARIOS = [
    {"scenario": "FOMC rate decision", "category": "fed",
     "jst_time": "03:00-04:00", "events_per_year": 8,
     "assumed_gap_pct": 0.6, "assumed_volume_multiplier": 1.65},
    {"scenario": "US CPI surprise", "category": "cpi",
     "jst_time": "21:30-22:30", "events_per_year": 4,
     "assumed_gap_pct": 0.8, "assumed_volume_multiplier": 1.55},
    {"scenario": "US jobs report surprise", "category": "jobs",
     "jst_time": "21:30-22:30", "events_per_year": 4,
     "assumed_gap_pct": 0.65, "assumed_volume_multiplier": 1.5},
    {"scenario": "Overnight or weekend global sell-off", "category": "shock",
     "jst_time": "overnight / weekend", "events_per_year": 3,
     "assumed_gap_pct": 2.25, "assumed_volume_multiplier": 2.4},
    {"scenario": "Policy news outside trading hours", "category": "policy",
     "jst_time": "after 15:30", "events_per_year": 1,
     "assumed_gap_pct": 2.5, "assumed_volume_multiplier": 2.5},
    {"scenario": "Major overseas corporate news", "category": "corporate",
     "jst_time": "05:00-07:00", "events_per_year": 2,
     "assumed_gap_pct": 1.25, "assumed_volume_multiplier": 1.75},
]


def off_hours_scenarios(daily_value_yen: float = None) -> pd.DataFrame:
    """
    Illustrative estimate of trading that might happen if the market were open when
    news breaks outside TSE hours.

    Per event: (value normally traded in the first 15 minutes after the open) x
    (assumed multiplier). This is volume that today waits for the next open; the model
    makes no claim about how much of it would be new rather than merely earlier.
    """
    base_value = daily_value_yen if daily_value_yen else config.DAILY_TRADING_VALUE_YEN
    df = pd.DataFrame(OFF_HOURS_SCENARIOS)
    df["per_event_volume_yen"] = (
        base_value * config.FIRST_15MIN_VOLUME_SHARE * df["assumed_volume_multiplier"]
    )
    df["annual_volume_yen"] = df["per_event_volume_yen"] * df["events_per_year"]
    return df

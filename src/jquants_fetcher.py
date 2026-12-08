"""
Real-data mode: daily prices and volumes from the J-Quants API.

J-Quants publishes daily bars, not individual trades, so the trades are still
simulated. What is real is each stock's open/high/low/close, its volume and its traded
value for the day; the split into trades, their timing and who traded with whom are
generated the same way as in synthetic mode.

You need your own API key in the JQUANTS_API_KEY environment variable. J-Quants data
is licensed for personal use and may not be redistributed, which is why the cache
directory (data/) is git-ignored. See https://jpx-jquants.com/en/help/usage
"""

import os

import numpy as np
import pandas as pd
import requests

from src import config
from src.data_generator import (
    MINUTES_IN_DAY,
    generate_participants,
    pick_counterparties,
    sample_trade_times,
)

API_URL = "https://api.jquants.com/v2"
CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
MAX_TRADES_PER_STOCK = 50_000
LOT_SIZE = 100


def _get_headers() -> dict:
    api_key = os.environ.get("JQUANTS_API_KEY")
    if not api_key:
        raise RuntimeError(
            "JQUANTS_API_KEY is not set. Get a key from the J-Quants dashboard "
            "(https://jpx-jquants.com/) and export it, or run without --real."
        )
    return {"x-api-key": api_key}


def _paginated_get(endpoint: str, params: dict) -> list:
    """Fetch all pages from a J-Quants endpoint."""
    headers = _get_headers()
    params = dict(params)
    data = []
    while True:
        res = requests.get(f"{API_URL}{endpoint}", params=params, headers=headers, timeout=60)
        res.raise_for_status()
        page = res.json()
        data += page.get("data", [])
        if "pagination_key" not in page:
            return data
        params["pagination_key"] = page["pagination_key"]


def _cached(endpoint: str, name: str, date: str) -> pd.DataFrame:
    """Fetch one endpoint for one date, caching the result on disk."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_file = os.path.join(CACHE_DIR, f"{name}_{date}.parquet")
    if os.path.exists(cache_file):
        print(f"       [cache hit] {cache_file}")
        return pd.read_parquet(cache_file)

    print(f"       [API] Fetching {name} for {date}...")
    df = pd.DataFrame(_paginated_get(endpoint, {"date": date}))
    df.to_parquet(cache_file)
    print(f"       [API] {len(df)} rows fetched and cached")
    return df


def fetch_daily_prices(date: str) -> pd.DataFrame:
    """Daily OHLC, volume and traded value for every listed stock on `date`."""
    return _cached("/equities/bars/daily", "prices", date)


def fetch_stock_master(date: str) -> pd.DataFrame:
    """Listed issue master: company names, sectors, market segments."""
    return _cached("/equities/master", "master", date)


def generate_trades_from_real_data(
    trade_date: str,
    trades_per_stock_multiplier: int = 50,
    seed: int = None,
) -> dict:
    """
    Simulate a day of trades that adds up to each stock's real daily volume and value.

    Per stock:
      - the number of trades is proportional to its share of the day's traded value
      - shares per trade are spread around (real volume / number of trades)
      - prices drift from the real open to the real close, inside the real high/low
      - timing follows the same intraday curve as synthetic mode

    Returns the same dict shape as data_generator.generate_trading_day().
    """
    if seed is None:
        seed = config.RANDOM_SEED
    rng = np.random.default_rng(seed)

    prices = fetch_daily_prices(trade_date)
    master = fetch_stock_master(trade_date)

    stocks_df = pd.merge(prices, master, on=["Date", "Code"], how="inner")
    stocks_df = stocks_df[
        (stocks_df["Vo"] > 0) & (stocks_df["Va"] > 0)
        & (stocks_df["AdjVo"] > 0) & (stocks_df["AdjC"] > 0)
    ].copy()

    total_real_value = stocks_df["Va"].sum()
    print(f"       Active stocks with volume: {len(stocks_df)}")
    print(f"       Total real trading value: ¥{total_real_value/1e12:.2f}T")
    print(f"       Total real volume: {stocks_df['Vo'].sum()/1e6:.0f}M shares")

    participants = generate_participants(rng)
    chunks = []

    for stock in stocks_df.itertuples():
        value_share = stock.Va / total_real_value
        n = int(value_share * trades_per_stock_multiplier * 10_000)
        n = min(max(n, 1), MAX_TRADES_PER_STOCK)

        timestamps, minutes = sample_trade_times(n, trade_date, rng)

        # Price for each trade: where the open-to-close drift is at that trade's own
        # time, plus noise, kept inside the day's real range.
        price_range = stock.AdjH - stock.AdjL
        if price_range <= 0:
            price_range = stock.AdjC * 0.005
        drift = stock.AdjO + (stock.AdjC - stock.AdjO) * (minutes / MINUTES_IN_DAY)
        noise = rng.normal(0, price_range * 0.2, size=n)
        trade_prices = np.maximum(np.clip(drift + noise, stock.AdjL, stock.AdjH), 1.0)

        # Share sizes: lognormal around the mean, in whole lots.
        mean_shares = max(stock.AdjVo / n, LOT_SIZE)
        spread = rng.lognormal(0, 0.5, size=n)
        trade_shares = np.maximum(
            np.round(mean_shares * spread / spread.mean() / LOT_SIZE).astype(np.int64), 1
        ) * LOT_SIZE

        buyer_ids, seller_ids = pick_counterparties(n, participants, rng)

        chunks.append(pd.DataFrame({
            "timestamp": timestamps,
            "stock_code": stock.Code,
            "stock_price": trade_prices,
            "shares": trade_shares,
            "trade_value_yen": trade_prices * trade_shares,
            "buyer_id": buyer_ids,
            "seller_id": seller_ids,
        }))

    trades = pd.concat(chunks, ignore_index=True)
    trades = trades.sort_values("timestamp", kind="stable").reset_index(drop=True)
    trades.insert(0, "trade_id", [f"T_{i:07d}" for i in range(len(trades))])

    stocks_out = stocks_df[["Code", "CoNameEn", "S33Nm", "MktNm", "AdjC", "AdjVo", "Va"]].copy()
    stocks_out.columns = [
        "stock_code", "name", "sector", "market", "price_yen", "real_volume", "real_value",
    ]

    metadata = {
        "trade_date": pd.Timestamp(trade_date).to_pydatetime(),
        "data_source": "J-Quants daily OHLC and volume; trades, timing and counterparties simulated",
        "n_trades": len(trades),
        "total_value_yen": trades["trade_value_yen"].sum(),
        "real_total_value_yen": total_real_value,
        "n_stocks_traded": trades["stock_code"].nunique(),
        "n_participants_active": len(set(trades["buyer_id"]) | set(trades["seller_id"])),
        "seed": seed,
        "stocks_with_data": len(stocks_df),
    }

    return {
        "trades": trades,
        "stocks": stocks_out,
        "participants": participants,
        "metadata": metadata,
    }

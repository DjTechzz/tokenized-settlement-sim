"""
Settlement arithmetic shared by both engines.

Two questions are answered here, identically for every settlement model:

1. After netting, what does each participant still owe?      -> net_positions()
2. How much cash and stock must already be on hand so that
   every settlement batch completes?                          -> prefunding_need()

A "batch" is a set of trades that settle together. One batch for the whole day is
end-of-day netting; one batch per time window is the hybrid model; one batch per trade
is atomic settlement.
"""

import numpy as np
import pandas as pd

from src import config


def in_market_hours(timestamps: pd.Series) -> pd.Series:
    """True where a timestamp falls inside a TSE session (close time excluded)."""
    hour = timestamps.dt.hour + timestamps.dt.minute / 60.0 + timestamps.dt.second / 3600.0
    mask = pd.Series(False, index=timestamps.index)
    for open_, close in config.TSE_SESSIONS:
        mask |= (hour >= open_) & (hour < close)
    return mask


def net_positions(trades: pd.DataFrame, batch=None) -> pd.DataFrame:
    """
    Net buys against sells per (participant, stock), or per (participant, batch, stock)
    when `batch` is given.

    `net_value` > 0 means the participant is a net buyer (owes cash, is owed stock).
    """
    cols = ["buyer_id", "seller_id", "stock_code", "shares", "trade_value_yen"]
    df = trades[cols]
    keys = ["stock_code"]
    if batch is not None:
        df = df.assign(batch=np.asarray(batch))
        keys = ["batch", "stock_code"]

    def side(id_col, prefix):
        return (
            df.groupby([id_col] + keys, observed=True)[["shares", "trade_value_yen"]]
            .sum()
            .rename_axis(index={id_col: "participant_id"})
            .rename(columns={"shares": f"{prefix}_shares", "trade_value_yen": f"{prefix}_value"})
        )

    pos = side("buyer_id", "buy").join(side("seller_id", "sell"), how="outer").fillna(0.0)
    pos = pos.reset_index()
    pos["net_shares"] = pos["buy_shares"] - pos["sell_shares"]
    pos["net_value"] = pos["buy_value"] - pos["sell_value"]
    pos["abs_net_value"] = pos["net_value"].abs()
    return pos


def _max_shortfall(account: np.ndarray, batch: np.ndarray, flow: np.ndarray):
    """
    For each account, the deepest its running balance goes below zero, looking only at
    balances at the end of each batch (flows inside a batch net against each other).

    Returns (accounts, shortfall) with shortfall >= 0.
    """
    if len(account) == 0:
        return account, np.zeros(0)

    order = np.lexsort((batch, account))
    a, b, f = account[order], batch[order], flow[order]

    first_row = np.r_[True, a[1:] != a[:-1]]
    starts = np.flatnonzero(first_row)
    rows_per_account = np.diff(np.r_[starts, len(a)])

    cum = np.cumsum(f)
    carried_in = np.r_[0.0, cum[starts[1:] - 1]]
    running = cum - np.repeat(carried_in, rows_per_account)

    batch_end = np.r_[(a[1:] != a[:-1]) | (b[1:] != b[:-1]), True]
    running = np.where(batch_end, running, np.inf)

    lowest = np.minimum.reduceat(running, starts)
    return a[starts], np.maximum(-lowest, 0.0)


def prefunding_need(trades: pd.DataFrame, batch) -> dict:
    """
    Minimum cash and stock that participants must hold in advance so that no settlement
    batch is short, assuming everyone starts the day at zero and anything received in
    one batch can be reused in the next.

    That reuse assumption makes this a lower bound. With no reuse at all the cash need
    is simply the gross value bought.

    `batch` is an integer per trade, increasing in settlement order.

    Returns yen figures: cash_yen, securities_yen (short share positions valued at each
    stock's volume-weighted average price for the day).
    """
    if len(trades) == 0:
        return {"cash_yen": 0.0, "securities_yen": 0.0}

    batch = np.asarray(batch, dtype=np.int64)
    value = trades["trade_value_yen"].to_numpy(dtype=float)
    shares = trades["shares"].to_numpy(dtype=float)

    n = len(trades)
    participant, _ = pd.factorize(np.concatenate([trades["buyer_id"], trades["seller_id"]]))
    buyer, seller = participant[:n], participant[n:]
    stock, stock_names = pd.factorize(trades["stock_code"])
    n_stocks = len(stock_names)

    both_sides_batch = np.concatenate([batch, batch])

    # Cash leg: buyers pay, sellers receive.
    _, cash_short = _max_shortfall(
        np.concatenate([buyer, seller]),
        both_sides_batch,
        np.concatenate([-value, value]),
    )

    # Securities leg: one account per (participant, stock); sellers deliver, buyers receive.
    accounts, share_short = _max_shortfall(
        np.concatenate([buyer, seller]).astype(np.int64) * n_stocks + np.concatenate([stock, stock]),
        both_sides_batch,
        np.concatenate([shares, -shares]),
    )
    vwap = np.bincount(stock, weights=value, minlength=n_stocks) / np.bincount(
        stock, weights=shares, minlength=n_stocks
    )

    return {
        "cash_yen": float(cash_short.sum()),
        "securities_yen": float((share_short * vwap[accounts % n_stocks]).sum()),
    }

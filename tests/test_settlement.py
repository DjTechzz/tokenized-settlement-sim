"""Hand-checkable cases for the netting and pre-funding arithmetic, plus engine invariants."""

import numpy as np
import pandas as pd
import pytest

from src import config
from src.data_generator import generate_trading_day, intraday_volume_curve
from src.engine_tokenized import run as run_tokenized
from src.engine_traditional import run as run_traditional
from src.settlement import in_market_hours, net_positions, prefunding_need


def make_trades(rows, price=10.0, start="2025-11-14 09:00:00"):
    """rows: (buyer, seller, shares) or (buyer, seller, shares, stock). One trade a minute."""
    out = []
    for i, row in enumerate(rows):
        buyer, seller, shares = row[:3]
        stock = row[3] if len(row) > 3 else "7203"
        out.append({
            "trade_id": f"T_{i}",
            "timestamp": pd.Timestamp(start) + pd.Timedelta(minutes=i),
            "stock_code": stock,
            "stock_price": price,
            "shares": shares,
            "trade_value_yen": shares * price,
            "buyer_id": buyer,
            "seller_id": seller,
        })
    return pd.DataFrame(out)


# The worked example from BEGINNER_GUIDE.md, Part 7.
GUIDE_EXAMPLE = [("A", "B", 1000), ("B", "A", 800), ("A", "C", 500), ("C", "A", 300)]


def test_multilateral_netting_matches_the_guide_example():
    net = net_positions(make_trades(GUIDE_EXAMPLE)).set_index("participant_id")["net_shares"]
    assert net.to_dict() == {"A": 400, "B": -200, "C": -200}


def test_net_positions_sum_to_zero_per_stock():
    trades = generate_trading_day(n_trades=5_000, seed=1)["trades"]
    per_stock = net_positions(trades).groupby("stock_code")[["net_shares", "net_value"]].sum()
    assert (per_stock["net_shares"] == 0).all()
    assert np.allclose(per_stock["net_value"], 0)


def test_round_trip_needs_nothing_when_netted_and_full_funding_when_not():
    # A buys 100 from B, then sells the same 100 back at the same price.
    trades = make_trades([("A", "B", 100), ("B", "A", 100)])

    netted = prefunding_need(trades, [0, 0])
    assert netted == {"cash_yen": 0.0, "securities_yen": 0.0}

    # Settled one by one: A must have the cash, and B the shares, for the first trade.
    gross = prefunding_need(trades, [0, 1])
    assert gross == {"cash_yen": 1000.0, "securities_yen": 1000.0}


def test_incoming_cash_is_reusable_in_later_batches():
    # A sells first, then buys the same value: the sale proceeds fund the purchase.
    sell_then_buy = make_trades([("B", "A", 100), ("A", "C", 100)])
    # B funds the first trade; A needs nothing of its own. C never pays.
    assert prefunding_need(sell_then_buy, [0, 1])["cash_yen"] == 1000.0

    # Reverse the order and A has to fund its purchase before the sale pays in.
    buy_then_sell = make_trades([("A", "C", 100), ("B", "A", 100)])
    assert prefunding_need(buy_then_sell, [0, 1])["cash_yen"] == 2000.0


def test_market_hours_exclude_lunch_and_the_close():
    stamps = pd.Series(pd.to_datetime([
        "2025-11-14 08:59:59", "2025-11-14 09:00:00", "2025-11-14 11:29:59",
        "2025-11-14 11:30:00", "2025-11-14 12:30:00", "2025-11-14 15:29:59",
        "2025-11-14 15:30:00",
    ]))
    assert in_market_hours(stamps).tolist() == [False, True, True, False, True, True, False]


def test_volume_curve_is_a_distribution_with_an_empty_lunch_break():
    curve = intraday_volume_curve()
    assert curve.sum() == pytest.approx(1.0)
    assert (curve[150:210] == 0).all()        # 11:30-12:30
    assert (curve[:150] > 0).all() and (curve[210:] > 0).all()


@pytest.fixture(scope="module")
def day():
    trades = generate_trading_day(n_trades=20_000, seed=7)["trades"]
    return trades, run_traditional(trades, np.random.default_rng(7)), run_tokenized(trades)


def test_both_engines_settle_exactly_the_same_trades(day):
    trades, traditional, tokenized = day
    assert traditional["trades_rejected_off_hours"] == 0
    assert traditional["total_trades"] == tokenized["total_trades"] == len(trades)
    assert traditional["gross_trade_value_yen"] == tokenized["gross_trade_value_yen"]


def test_finer_batches_net_less_and_need_more_prefunding(day):
    _, traditional, tokenized = day
    slow_to_fast = [traditional, tokenized["hybrid_1h"], tokenized["hybrid"], tokenized["atomic"]]

    for slower, faster in zip(slow_to_fast, slow_to_fast[1:]):
        assert slower["netting_ratio"] >= faster["netting_ratio"]
        assert slower["net_obligations_yen"] <= faster["net_obligations_yen"]
        assert slower["prefunding_cash_yen"] <= faster["prefunding_cash_yen"] + 1e-6
        assert slower["prefunding_securities_yen"] <= faster["prefunding_securities_yen"] + 1e-6
        assert slower["total_capital_locked_yen"] >= faster["total_capital_locked_yen"]

    assert tokenized["atomic"]["netting_ratio"] == 0.0
    assert tokenized["atomic"]["net_obligations_yen"] == tokenized["gross_trade_value_yen"]


def test_net_obligations_never_exceed_gross(day):
    _, traditional, tokenized = day
    gross = traditional["gross_trade_value_yen"]
    for result in (traditional, tokenized["hybrid_1h"], tokenized["hybrid"], tokenized["atomic"]):
        assert 0 <= result["net_obligations_yen"] <= gross


def test_traditional_engine_rejects_off_hours_trades_and_tokenized_accepts_them():
    trades = make_trades(GUIDE_EXAMPLE, start="2025-11-14 03:00:00")
    assert run_traditional(trades)["total_trades"] == 0
    assert run_tokenized(trades)["total_trades"] == 4


def test_generation_is_reproducible_and_unbiased_between_buying_and_selling():
    a = generate_trading_day(n_trades=20_000, seed=3)["trades"]
    b = generate_trading_day(n_trades=20_000, seed=3)["trades"]
    pd.testing.assert_frame_equal(a, b)

    # No participant trades with itself, and the biggest one buys about as much as it sells.
    assert (a["buyer_id"] != a["seller_id"]).all()
    bought, sold = a["buyer_id"].value_counts(), a["seller_id"].value_counts()
    biggest = bought.index[0]
    assert bought[biggest] / sold[biggest] == pytest.approx(1.0, abs=0.08)


def test_fail_count_follows_the_configured_rate(day):
    trades, traditional, _ = day
    deliveries = (net_positions(trades)["net_shares"] < 0).sum()
    assert traditional["settlement_failures_count"] == int(deliveries * config.TRADITIONAL_FAILURE_RATE)

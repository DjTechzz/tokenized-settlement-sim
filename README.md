# Tokenized vs traditional equity settlement simulator

What changes if a stock market settles trades in minutes or seconds instead of two days?

This project takes one day of trades and settles it four ways, then compares collateral,
liquidity, netting and risk. It is loosely calibrated to the Tokyo Stock Exchange, where
cash equities settle on T+2 through a central counterparty (JSCC).

| Model | How trades are netted | When they settle |
|---|---|---|
| Traditional | Once, across the whole day | Two days later (T+2) |
| Hybrid 60 min | Inside each 60-minute window | When the window closes |
| Hybrid 15 min | Inside each 15-minute window | When the window closes |
| Atomic | Not at all | Trade by trade, within seconds |

![Collateral and pre-funding by settlement model](docs/sample_collateral_and_prefunding.png)

## The short version

Faster settlement swaps one cost for another.

- **Less collateral.** Less value sits unsettled, so less margin is needed against a default.
- **More pre-funding.** Less is netted away, so more cash and stock must already be in
  place when each settlement happens.

Default run (5 million synthetic trades, ¥5.63T traded, seed 42):

| | Traditional (T+2) | Hybrid 60 min | Hybrid 15 min | Atomic |
|---|---|---|---|---|
| Netting efficiency | 96.3% | 90.8% | 84.6% | 0% |
| Collateral locked (margin + default fund) | ¥62.2B | ¥28.8B | ¥16.8B | ¥0 |
| Cash needed on hand to settle | ¥17.4B | ¥24.9B | ¥28.4B | ¥34.6B |
| Stock needed on hand to settle | ¥208.6B | ¥306.1B | ¥341.7B | ¥381.2B |
| Exposure vs T+2 (yen-hours) | baseline | -94.8% | -97.8% | -99.8% |

These are outputs of a simplified model on simulated trades. Read
[Limitations](#limitations) before quoting any of them.

## Quick start

Tested on Python 3.11.

```bash
pip install -r requirements.txt
```

```bash
python run_simulation.py --fast
```

```bash
python run_simulation.py
```

`--fast` uses 50,000 trades and finishes in seconds; netting is much weaker with so few
trades, so treat it as a smoke test. The default uses 5 million trades and takes under a
minute. Both write `output/report.html` and the charts beside it.

Other options: `--trades N`, `--daily-value YEN`, `--seed S`, `--output-dir DIR`.
All model parameters live in [src/config.py](src/config.py).

To run the tests:

```bash
pip install pytest && pytest
```

## Real-data mode

```bash
export JQUANTS_API_KEY=your-key-here
python run_simulation.py --real --date 2025-11-14
```

This pulls each stock's real daily open, high, low, close, volume and traded value from
the [J-Quants API](https://jpx-jquants.com/en) and builds the day's trades to match.
J-Quants publishes daily bars, not individual trades, so trade sizes, timing and
counterparties are still simulated.

You need your own J-Quants key. Their data is licensed for personal use and may not be
redistributed ([usage terms](https://jpx-jquants.com/en/help/usage)), so the cache
directory `data/` is git-ignored. Do not commit it.

## How the model works

**Trades.** Synthetic mode draws trades for 200 stocks and 121 clearing participants.
Volume is concentrated in a few stocks and a few participants, and follows a U-shaped
curve through each session.

**Netting.** For each participant and stock, buys are offset against sells inside a
batch. The batch is the whole day (traditional), a time window (hybrid) or a single trade
(atomic). Netting efficiency is the share of gross value that never has to change hands.

**Collateral.** Margin is a flat 8% of each participant's open net position. The
traditional model also carries JSCC's published default fund; the hybrid models carry a
share of it in proportion to their peak open positions; atomic settlement carries none
because nothing stays open.

**Pre-funding.** The smallest amount of cash and stock participants must already hold so
that no settlement is short, assuming everyone starts the day with nothing and can reuse
whatever they receive in later batches. Under T+2 this is due two days after the trade.
In the tokenized models it is due at the moment of settlement.

**Exposure.** Unsettled value multiplied by how long it stays unsettled, in yen-hours.

![Value traded but not yet settled, by settlement model](docs/sample_unsettled_value.png)

**Settlement fails.** A fixed share of net deliveries is assumed to fail under T+2. The
tokenized models have no fails in that sense: a trade that is not funded does not execute.

**Off-hours scenarios.** A small table of illustrative scenarios for trading while the
exchange is closed. Every number in it is an assumption.

## Limitations

- **The trades are simulated.** Even in real-data mode, only daily totals are real.
- **Margin is a flat rate**, not JSCC's VaR-based method. Collateral figures do not
  reproduce JSCC's published totals.
- **One day in isolation.** Under T+2, two days of positions are open at once.
- **Pre-funding is a lower bound.** It assumes received cash and stock are reusable
  instantly. With no reuse, atomic settlement needs the full gross value in cash.
- **Participants start with no inventory**, so every net sale counts as stock to source.
- **The hybrid default fund scaling is a modelling choice**, as are the fail rate,
  penalties, operations figures and the off-hours scenarios. Each is tagged
  `[assumption]` in [src/config.py](src/config.py).
- **Costs of a tokenized system are not modelled:** transaction fees, finality and
  operational risk, custody, and legal or regulatory change.
- **Netting depends on the trade count and participant mix.** Fewer trades or less
  two-way flow means less netting in every model.

## Project layout

```
run_simulation.py           Entry point
src/
  config.py                 Every parameter, tagged [source] or [assumption]
  data_generator.py         Synthetic trades and off-hours scenarios
  jquants_fetcher.py        Real-data mode (J-Quants daily bars)
  settlement.py             Netting and pre-funding arithmetic shared by both engines
  engine_traditional.py     T+2 with end-of-day netting
  engine_tokenized.py       Netting windows and atomic settlement
  comparison.py             Side-by-side tables
  report_generator.py       Charts and the HTML report
tests/                      Hand-checkable cases and engine invariants
BEGINNER_GUIDE.md           Clearing and settlement explained from zero
```

## New to clearing and settlement?

[BEGINNER_GUIDE.md](BEGINNER_GUIDE.md) explains brokers, clearing houses, margin, netting
and settlement from scratch, then walks through what the simulation does.

## Disclaimer

An independent project. Not affiliated with or endorsed by Japan Exchange Group, the
Tokyo Stock Exchange or JSCC. Nothing here is investment advice.

## License

[MIT](LICENSE)

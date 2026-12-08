# Equity Settlement Simulation — The Complete Beginner's Guide
### Written for someone who's never touched finance before

---

## Part 1: What Even Is a Stock Exchange?

### The Marketplace Analogy

Imagine a massive farmers' market. Farmers bring tomatoes, buyers come to buy tomatoes. The market doesn't own any tomatoes — it just provides the **place** where buyers and sellers meet.

A **stock exchange** is exactly that, but instead of tomatoes, people are buying and selling tiny pieces of companies (called **shares** or **stocks**).

**Tokyo Stock Exchange (TSE)** is Japan's farmers' market for company shares. It's run by **JPX** (Japan Exchange Group) — think of JPX as the company that owns and operates the market building.

### What's a Share?

A company needs money to grow. One way to get money: split ownership of the company into millions of tiny pieces and sell them. Each piece = one **share**.

If Toyota has 1 billion shares and you buy 100 of them, you own 0.00001% of Toyota. Tiny, but real.

**Why would you buy shares?**
- The price might go up (you buy at ¥2,000, sell later at ¥2,500, profit ¥500 per share)
- The company might pay you a cut of its profits (**dividends**)

**Why would you sell?**
- You think the price will drop
- You need the cash
- You want to buy shares of a different company instead

### How a Trade Happens (Simplified)

1. **You** tell your broker: "Buy me 100 shares of Toyota at ¥2,000 each"
2. **Someone else** tells their broker: "Sell my 100 shares of Toyota at ¥2,000 each"
3. The exchange **matches** your buy order with their sell order
4. A trade is born: 100 shares of Toyota at ¥2,000

This matching happens millions of times per day. TSE processes about **5 million matched trades per day**, worth around **¥5-7 trillion** (that's 5,000,000,000,000 yen — roughly $35-50 billion USD).

---

## Part 2: What's a Broker?

You can't just walk into TSE and start trading. You need a **broker** — a licensed company that's allowed to trade on the exchange on your behalf.

Think of it like a concert venue. You can't just walk on stage. You need a ticket agent (broker) who has an agreement with the venue.

**Examples of brokers:**
- Japanese: Nomura, Daiwa, SMBC Nikko, Mizuho
- Foreign (operating in Japan): Goldman Sachs, Morgan Stanley, JPMorgan

When you place a trade through your phone app, your order goes:

```
You → Your Broker → Stock Exchange → Matched with another Broker's client
```

In clearing-speak, these brokers are called **Clearing Participants** — there are a little over a hundred of them on TSE. The simulation uses 121, with the top 10 handling 60% of the volume (both are settings you can change).

---

## Part 3: The Trade Is Done... But the Money Hasn't Moved Yet

Here's where most people get confused, and where our simulation lives.

**When a trade "happens" on the exchange, nothing actually changes hands at that moment.**

It's like buying something on eBay. The moment you click "Buy" isn't the moment you have the item. You still need to:
1. Pay (your money leaves your account)
2. Receive the item (the seller ships it)

In the stock market:
- The **buyer** needs to send **money** (yen)
- The **seller** needs to send **shares** (stock certificates, digitally)

The process of actually exchanging the money and shares is called **settlement**.

### T+2: The Two-Day Wait

In Japan, stocks settle on **T+2**, which means:
- **T** = Trade date (the day the trade happens)
- **+2** = Two business days later

So if you buy Toyota shares on Monday, the actual exchange of money and shares doesn't happen until **Wednesday**.

```
Monday (T):     Trade is matched on TSE. "You bought 100 Toyota at ¥2,000"
Tuesday (T+1):  Waiting... preparing paperwork...
Wednesday (T+2): Your ¥200,000 leaves your account.
                  100 Toyota shares arrive in your account.
                  SETTLEMENT COMPLETE.
```

**Why the delay?** Historical reasons. Back when shares were physical paper certificates, someone literally had to walk them across town. The systems got faster but the delay stayed — mostly because a huge industry was built around this 2-day window (more on that later).

For context: the US moved from T+2 to T+1 in 2024. Japan is still at T+2.

---

## Part 4: The Problem With Waiting — Counterparty Risk

Here's where things get interesting (and risky).

### What's a Counterparty?

In any trade, there are two sides:
- The **buyer** (you)
- The **seller** (the other person)

The other side of your trade is your **counterparty**. If you're buying, the seller is your counterparty.

### What's Counterparty Risk?

Remember, there's a 2-day gap between the trade and settlement. During those 2 days, **bad things can happen**.

**Scenario:** On Monday, Broker A agrees to sell 10,000 Toyota shares to Broker B for ¥20 million. Settlement is Wednesday.

On Tuesday, **Broker A goes bankrupt.**

Now Broker B has a problem:
- They were supposed to receive 10,000 Toyota shares on Wednesday
- Broker A is dead — no shares are coming
- Meanwhile, Toyota's price might have gone up — Broker B needs to buy those shares from someone else at a higher price

**That risk — the risk that your counterparty fails before settlement — is counterparty risk.**

The bigger the gap between trade and settlement, the bigger this risk. More time = more chances for bad things to happen.

### Measuring Counterparty Risk: Yen-Hours

We measure counterparty exposure in **yen-hours**: the amount of money at risk multiplied by how long it's at risk.

Example:
- ¥20 million trade × 48 hours (T+2) = **960 million yen-hours** of exposure

That same trade with instant settlement:
- ¥20 million × 0.0033 hours (12 seconds) = about **67,000 yen-hours**

That's a **14,400x reduction** in exposure (48 hours is 14,400 times longer than 12 seconds). The simulation reports this measure for a whole day of trades.

---

## Part 5: Enter the Clearing House — JSCC

If every broker had to worry about every other broker going bankrupt, the system would be chaos. Enter the **clearing house**.

**JSCC** (Japan Securities Clearing Corporation) sits in the middle of every trade. Here's the magic:

```
WITHOUT JSCC:
Broker A ←→ Broker B    (A worries about B, B worries about A)
Broker A ←→ Broker C    (A worries about C, C worries about A)
Broker B ←→ Broker C    (B worries about C, C worries about B)

Everyone worries about everyone. Nightmare.

WITH JSCC:
Broker A ←→ JSCC ←→ Broker B
Broker A ←→ JSCC ←→ Broker C
Broker B ←→ JSCC ←→ Broker C

Everyone only deals with JSCC. JSCC guarantees every trade.
```

JSCC is called a **CCP** — Central Counterparty. It becomes the buyer to every seller and the seller to every buyer.

If Broker A goes bankrupt, **JSCC** absorbs the hit and still delivers shares to Broker B. That's JSCC's entire job.

**How does JSCC survive if a broker goes bankrupt?** Two safety nets: **margin** and the **clearing fund**.

---

## Part 6: Margin — The Safety Deposit

### What Is Margin?

Before JSCC lets a broker trade, the broker must put up **margin** — cash or securities deposited with JSCC as a safety buffer.

Think of it like a security deposit on an apartment. If you trash the place (default on your trades), the landlord keeps the deposit.

### How Much Margin?

JSCC uses a statistical model called **VaR** (Value at Risk) to calculate margin:

- **Confidence level:** 99% — the margin should cover losses 99% of the time
- **Holding period:** 1 day — how much could the position move in one day?
- **Reference period:** 250 trading days — based on the last year of market data

The simulation does not reproduce that model. It uses a flat **8% of your net position** as a simple stand-in.

Example: If a broker's net obligations are ¥10 billion, they must deposit about **¥800 million** in margin with JSCC.

**As of December 2025, total initial margin across all brokers for cash equities was ¥77.8 billion.**

### Why Margin Matters for Our Simulation

Here's the key insight: **margin is locked capital**. That ¥77.8 billion can't be used for anything else while it's sitting at JSCC. It can't be invested, lent out, or used for other business.

If trades settled instantly, margin would approach **zero** — because there's no time for things to go wrong.

There is a catch, covered in Part 13: if nothing is netted, every trade has to be paid for in full, up front. The simulation measures both sides.

---

## Part 7: Netting — The Efficiency Trick

### The Problem Without Netting

Imagine a day where:
- Broker A buys 1,000 Toyota from Broker B
- Broker B buys 800 Toyota from Broker A
- Broker A buys 500 Toyota from Broker C
- Broker C buys 300 Toyota from Broker A

Without netting, every single trade requires a separate exchange of shares and money. That's 4 deliveries of shares and 4 transfers of cash = **8 movements**.

### What Is Netting?

**Netting** = calculating the net difference and only settling that.

```
Broker A:
  Bought: 1,000 + 500 = 1,500 Toyota
  Sold:   800 + 300 = 1,100 Toyota
  NET:    Needs to RECEIVE 400 Toyota (and pay for them)

Broker B:
  Bought: 800 Toyota
  Sold:   1,000 Toyota
  NET:    Needs to DELIVER 200 Toyota (and receive payment)

Broker C:
  Bought: 300 Toyota
  Sold:   500 Toyota
  NET:    Needs to DELIVER 200 Toyota (and receive payment)
```

Instead of 8 movements, we now only need **3**. JSCC coordinates:
- B delivers 200 Toyota to JSCC
- C delivers 200 Toyota to JSCC
- JSCC delivers 400 Toyota to A

### Multilateral Netting (JSCC's Superpower)

Because JSCC sits in the middle of **every** trade, it can net across **all** brokers simultaneously. This is called **multilateral netting**.

Clearing houses net away most of what is traded. The US equities clearing house reports around **98%**. At that rate:

```
Gross obligations (before netting):  ¥10 trillion
Net obligations (after netting):     ¥200 billion

98% of settlements are eliminated — they cancel each other out.
```

This is incredibly efficient. But there's a catch...

### The Netting Tradeoff (Critical for Our Simulation)

Netting works **better** when you have **more** trades to net against each other. The more trades in the batch, the more cancellations happen.

JSCC batches an **entire day's trades** and nets them all at once. Maximum netting efficiency.

Now imagine if trades settled **every 15 minutes** instead. You'd only net trades within that 15-minute window. Fewer trades in each batch = less netting = more actual settlements needed.

And if trades settled **instantly** (atomic)? No netting at all. Every single trade settles individually.

**This is the fundamental tradeoff our simulation explores:**

| Settlement Speed | Netting Efficiency (default run) | Settlement Risk |
|---|---|---|
| T+2 (48 hours) | 96% | High (48 hours of exposure) |
| Hybrid (15 minutes) | 85% | Very low (15 min of exposure) |
| Atomic (12 seconds) | 0% | Near zero |

Is the risk reduction from faster settlement worth the loss of netting efficiency? **The simulation puts numbers on both sides.**

---

## Part 8: The Clearing Fund — The Last Line of Defense

### What If Margin Isn't Enough?

Margin covers normal market conditions. But what about extreme events — a major market crash where a broker's losses exceed their margin?

That's what the **clearing fund** is for. It's an extra pool of money contributed by all brokers, sized to cover the **simultaneous default of the two largest brokers** under stress conditions.

**As of December 2025:** The clearing fund for cash equities was **¥28.8 billion**.

JSCC uses a statistical model called a **t-Copula** (don't worry about the math) to calculate worst-case losses across all stock positions.

Each broker's contribution is proportional to their margin requirement — bigger traders contribute more.

### The Waterfall

If a broker defaults, JSCC pays out in this order:

1. **Defaulter's margin** — use their own deposit first
2. **JSCC's own capital** — JSCC puts its own money at risk
3. **Clearing fund** — dip into the shared pool
4. **Additional assessments** — ask surviving brokers for more money

This layered approach is called the **default waterfall**.

---

## Part 9: Settlement Failures — When Things Go Wrong

### What's a Settlement Fail?

Even with T+2 and netting, sometimes settlement doesn't happen on time. Common reasons:
- The selling broker doesn't have the shares ready (maybe they're borrowing them and the borrow is late)
- **Late instructions** — someone didn't process the paperwork in time
- System errors

**Fail penalty:** If you fail to deliver on time, you pay a daily charge. The simulation assumes ¥0.04 per ¥100 per day plus a ¥0.02 delay charge. These are placeholders, not JSCC's published schedule.

### Why Fails Matter

Each fail requires:
- Manual intervention (humans investigating what went wrong)
- Additional margin (JSCC charges more to cover the extra risk)
- Legal and operational costs

The simulation assumes 1.5% of net deliveries fail under the traditional system (an assumption, not a measured rate). Under tokenized settlement there are no fails of this kind — atomic settlement means either both sides deliver or neither does. There's no "I sent shares but you didn't send money" scenario. The flip side: a trade that isn't fully funded doesn't happen at all.

---

## Part 10: DVP — Delivery Versus Payment

### The Chicken-and-Egg Problem

In settlement, who goes first?
- Does the buyer send money first? (Risk: seller takes money and never sends shares)
- Does the seller send shares first? (Risk: buyer takes shares and never sends money)

**DVP** (Delivery versus Payment) solves this: the share delivery and the cash payment happen **simultaneously**. Neither side can receive without the other side delivering.

JSCC uses **Net-Net DVP** for equities:
- **Net** the shares to deliver
- **Net** the cash to pay
- Exchange both at the same time

This eliminates **principal risk** — the risk that one side delivers and the other doesn't.

In tokenized settlement, DVP is even more powerful: it's **atomic**. A smart contract ensures the token-share and token-yen swap in a single, indivisible transaction. It literally cannot fail halfway.

---

## Part 11: Why Is TSE Only Open 5.5 Hours?

### Trading Hours

TSE trades for 5.5 hours per day:
- **Morning session:** 9:00 AM - 11:30 AM
- **Lunch break:** 11:30 AM - 12:30 PM
- **Afternoon session:** 12:30 PM - 3:30 PM

That's **5.5 hours out of 24** — the market is closed 77% of the time.

### The Problem: The World Doesn't Stop

Major market-moving events happen at all hours:

| Event | Time (JST) | TSE Status |
|---|---|---|
| US Fed interest rate decision | 3:00 or 4:00 AM | Closed |
| US CPI inflation data | 9:30 or 10:30 PM | Closed |
| US jobs report | 9:30 or 10:30 PM | Closed |
| European market crash | 4:00 PM - 1:00 AM | Closed |
| Weekend geopolitical crisis | All weekend | Closed |

(US times shift by an hour with US daylight saving.)

When a major event happens at 4:00 AM JST, Japanese investors **can't do anything** until 9:00 AM. By then:
- The news is 5 hours old
- Everyone rushes to trade at the open
- Prices gap up or down violently (the **opening gap**)
- Some investors panic, others exploit the chaos

### 24/7 Trading Opportunity

A tokenized market could theoretically operate **24/7**. If TSE were open when the Fed announced its rate decision at 4:00 AM JST, Japanese investors could trade immediately — no waiting, no gap.

The simulation includes a small table of **illustrative scenarios** — a Fed decision, a US inflation surprise, an overnight sell-off — with an assumed frequency and an assumed burst of trading for each. Every number in that table is an assumption, and trading that happens overnight may simply be trading that would otherwise have happened at the next open.

---

## Part 12: Foreign Investors — Why They Matter

### Who Trades on TSE?

Foreign investors (hedge funds, pension funds, banks outside Japan) account for over **60% of TSE's trading volume**. They hold approximately **¥320 trillion** in Japanese stocks.

### The Timezone Problem

A fund manager in New York works 9 AM - 5 PM EST = **11 PM - 7 AM JST**. TSE is closed during their entire work day.

They have to:
1. Decide what to trade during their day
2. Submit orders before going to sleep
3. Hope the market doesn't move against them overnight
4. Wake up to see what happened

24/7 trading would let foreign investors trade Japanese stocks **during their own business hours**. This could attract significantly more foreign capital to TSE.

---

## Part 13: What Is Tokenized Settlement?

### The Old Way (How It Works Now)

```
Trade happens on TSE
    ↓
Recorded in JSCC's database
    ↓
Wait 2 days
    ↓
JSCC tells Bank of Japan: "Move ¥X from Broker A's account to Broker B's account"
JSCC tells JASDEC (depository): "Move Y shares from Broker B to Broker A"
    ↓
Settlement complete (T+2)
```

Multiple databases, multiple systems, multiple reconciliation steps.

### The New Way (Tokenized)

Instead of shares existing as entries in JASDEC's database and yen existing in BOJ bank accounts, imagine:

- **Shares** are represented as **tokens** on a blockchain
- **Yen** is represented as a **stablecoin** (or digital yen) on the same blockchain
- A **smart contract** swaps them atomically

```
Trade happens
    ↓
Smart contract executes:
    IF buyer has enough token-yen AND seller has the token-shares:
        Swap them simultaneously
    ELSE:
        Do nothing (trade fails safely)
    ↓
Settlement complete (12 seconds — one blockchain block)
```

**One system, one database (the blockchain), one step.**

### The Catch: Everything Must Be Funded Up Front

Look at that `IF` again: the buyer must **already have** the token-yen and the seller must **already have** the token-shares.

Under T+2, a broker who buys ¥10 billion of shares in the morning and sells ¥10 billion in the afternoon ends the day owing nothing. Netting cancels the two, and no cash ever moves.

With atomic settlement, the morning purchases settle in the morning. The broker needs real cash for them **before** the afternoon sales bring any cash back in.

This is called **pre-funding**. Faster settlement means less netting, and less netting means more cash and shares have to be sitting ready. It is the main cost of atomic settlement, and the simulation measures it alongside the margin savings.

### What's a Smart Contract?

A smart contract is a program that runs on a blockchain. Once deployed, it executes exactly as written — no human can alter or override it.

For settlement, the smart contract is basically:
```
function settle(buyer, seller, shares, payment):
    check buyer has payment amount in their token-yen balance
    check seller has shares in their token-share balance
    if both checks pass:
        transfer payment from buyer to seller
        transfer shares from seller to buyer
    else:
        revert (nothing happens)
```

This is **atomic** — either everything happens or nothing happens. No partial execution, no fails.

### What's a Blockchain Block?

Transactions on a blockchain are grouped into **blocks**. On Ethereum (post-merge), a new block is produced every **12 seconds**. So the maximum settlement delay is 12 seconds.

Compare: traditional = 172,800 seconds (48 hours). Tokenized = 12 seconds.

---

## Part 14: What Our Simulation Actually Does

### The Setup

We take one trading day and settle the same trades four different ways:

```
                 [One day of trades]
   (synthetic by default: 5 million trades, ¥5.6 trillion)
                         |
                 ┌───────┴───────┐
                 |               |
          ┌──────▼──────┐ ┌─────▼──────┐
          | ENGINE A    | | ENGINE B    |
          | Traditional | | Tokenized   |
          | (T+2)       | | (Hybrid /   |
          |             | |  Atomic)    |
          └──────┬──────┘ └─────┬──────┘
                 |               |
                 └───────┬───────┘
                         |
                 [COMPARISON REPORT]
```

Both engines process the **exact same trades**. They just settle them differently.

By default the trades are synthetic: generated to look like a busy TSE day. With `--real`, each stock's actual price range, volume and traded value for the day come from the J-Quants API. The individual trades are still simulated in that mode, because J-Quants publishes daily totals, not every trade.

### Engine A: Traditional (How TSE Works Today)

1. **Keep** trades inside market hours (9:00-11:30 and 12:30-15:30)
2. **Net** the whole day's trades multilaterally (like a clearing house does)
3. **Calculate margin** on what's left (a flat 8%) and add the clearing fund
4. **Work out** how much cash and stock has to be on hand on settlement day
5. **Wait T+2** for settlement (48 hours of counterparty exposure)
6. **Assume** 1.5% of deliveries fail

### Engine B: Tokenized (What It Could Look Like)

Three variants:

**Atomic (pure):**
- Every trade settles in 12 seconds
- No netting
- No margin (nothing stays open long enough to need it)
- Every trade must be funded in full when it happens

**Hybrid 15-minute:**
- Trades are batched every 15 minutes
- Netted within each 15-minute window
- Settled at the end of each window
- Some netting, some margin, fast settlement

**Hybrid 1-hour:**
- Same as above but with 1-hour windows
- More netting, slightly more exposure than 15-minute

### What We Measure

| Metric | What It Means |
|---|---|
| **Netting efficiency** | % of gross value that never has to change hands |
| **Collateral locked** | Margin plus clearing fund sitting at the clearing house |
| **Pre-funding** | Cash and stock that must already be in place to settle |
| **Counterparty exposure** | Total yen-hours of unsettled value |
| **Settlement failures** | Deliveries that don't arrive on time |
| **Off-hours scenarios** | Illustrative trading while TSE is closed (all assumptions) |

---

## Part 15: Understanding the Results

### Results From the Default Run

5 million synthetic trades worth ¥5.63 trillion. Run `python run_simulation.py` and you'll get the same numbers.

| | Traditional (T+2) | Hybrid 1-hour | Hybrid 15-min | Atomic |
|---|---|---|---|---|
| Netting efficiency | 96.3% | 90.8% | 84.6% | 0% |
| Collateral locked | ¥62.2B | ¥28.8B | ¥16.8B | ¥0 |
| Cash needed on hand | ¥17.4B | ¥24.9B | ¥28.4B | ¥34.6B |
| Stock needed on hand | ¥208.6B | ¥306.1B | ¥341.7B | ¥381.2B |
| Exposure vs T+2 | baseline | 94.8% lower | 97.8% lower | 99.8% lower |
| Trading hours | 5.5 a day | 24 a day | 24 a day | 24 a day |

### What These Numbers Mean in Plain English

**Collateral falls.**
Under T+2, brokers leave ¥62 billion with the clearing house. With 15-minute windows that drops to ¥17 billion, and with atomic settlement to zero. That money can be used for something else.

**Pre-funding rises.**
With less netting, brokers need more cash and more shares ready to go: ¥28 billion of cash instead of ¥17 billion with 15-minute windows, and ¥342 billion of stock instead of ¥209 billion. And the timing changes. Under T+2 they have two days to line it up. With tokenized settlement it has to be there when the trade settles.

**Exposure almost disappears.**
Instead of ¥209 billion sitting unsettled for 48 hours, a much smaller amount sits unsettled for 15 minutes, or 12 seconds.

**Netting drops, but not to zero.**
End-of-day netting removes 96% of gross value. Fifteen-minute windows still remove 85%. Atomic settlement removes nothing.

**So is it worth it?**
The simulation doesn't answer that. It depends on what collateral costs compared with what holding spare cash and stock costs, and on things the model leaves out. The README lists the limitations. The main ones: margin is a flat rate rather than the clearing house's real model, the trades are simulated, and the pre-funding figures assume cash and shares can be reused the instant they arrive.

Real-data mode gives different numbers. With about 500,000 trades spread over 4,000 stocks, fewer trades offset each other, so netting is lower in every model.

---

## Part 16: Key Terms Glossary

| Term | Plain English |
|---|---|
| **TSE** | Tokyo Stock Exchange — Japan's main stock market |
| **JPX** | Japan Exchange Group — the company that runs TSE |
| **JSCC** | Japan Securities Clearing Corporation — the clearing house |
| **CCP** | Central Counterparty — JSCC's role; sits between every buyer and seller |
| **Clearing Participant** | A broker authorized to trade through JSCC (~121 firms) |
| **Settlement** | The actual exchange of money and shares after a trade |
| **T+2** | Trade date + 2 business days (when settlement happens in Japan) |
| **Counterparty** | The other side of your trade |
| **Counterparty Risk** | Risk that the other side defaults before settlement |
| **Margin** | Cash deposited with JSCC as a safety buffer |
| **VaR** | Value at Risk — statistical method to calculate margin |
| **Netting** | Canceling offsetting trades to reduce the number of settlements |
| **Multilateral Netting** | Netting across ALL participants through JSCC |
| **Clearing Fund** | Extra money pool covering worst-case broker defaults |
| **DVP** | Delivery versus Payment — shares and money swap simultaneously |
| **Settlement Fail** | When one side doesn't deliver by the deadline |
| **Atomic Settlement** | Both sides of a trade settle in one indivisible step |
| **Smart Contract** | A self-executing program on a blockchain |
| **Pre-funding** | Cash and shares that must already be in place before a trade can settle |
| **Tokenized** | Representing real assets (shares, yen) as blockchain tokens |
| **OHLC** | Open, High, Low, Close — the 4 key prices for a stock each day |
| **Prime Market** | TSE's top tier — largest, most liquid companies |
| **JASDEC** | Japan Securities Depository Center — holds the master record of who owns what shares |
| **BOJ** | Bank of Japan — the central bank; handles cash settlement |
| **FOMC** | Federal Open Market Committee — the US Fed's rate-setting body |
| **Haircut** | A discount applied to collateral (30% haircut = valued at 70%) |
| **Default Waterfall** | The order in which safety nets are used when a broker fails |
| **Yen-Hours** | Risk measure: money at risk × time at risk |

---

## Part 17: How to Run the Simulation Yourself

```bash
# Install what it needs
pip install -r requirements.txt

# Quick test with 50,000 trades (a few seconds)
python run_simulation.py --fast

# Full synthetic day with 5 million trades (under a minute)
python run_simulation.py

# Real daily prices and volumes (needs your own J-Quants API key)
export JQUANTS_API_KEY=your-key-here
python run_simulation.py --real --date 2025-11-14

# Open the report
open output/report.html
```

### What Each File Does

```
├── run_simulation.py          # Main entry point — run this
├── requirements.txt           # Python dependencies
├── src/
│   ├── config.py              # All parameters, tagged [source] or [assumption]
│   ├── data_generator.py      # Synthetic trades and off-hours scenarios
│   ├── jquants_fetcher.py     # Real-data mode (J-Quants API)
│   ├── settlement.py          # Netting and pre-funding arithmetic
│   ├── engine_traditional.py  # Engine A: T+2 settlement
│   ├── engine_tokenized.py    # Engine B: atomic + hybrid settlement
│   ├── comparison.py          # Compares Engine A vs B
│   └── report_generator.py    # Charts + HTML report
├── tests/                     # Checks on the netting and pre-funding maths
├── data/                      # Cached API data (auto-created, never shared)
└── output/                    # Report + charts (auto-created)
    ├── report.html                        # The report — open this
    ├── chart1_trading_hours.png           # When trading is possible
    ├── chart2_unsettled_value.png         # Exposure over time
    ├── chart3_collateral_and_prefunding.png  # The main trade-off
    ├── chart4_netting.png                 # Netting by model
    └── chart5_off_hours_scenarios.png     # Illustrative off-hours volume
```

---

*This guide was written to make Japanese equity market infrastructure understandable to anyone. If something is still unclear, that's the guide's fault, not yours.*

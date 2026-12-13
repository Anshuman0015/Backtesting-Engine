# Backtesting Engine

An event-driven backtesting engine in Python that replays historical price bars through a trading strategy, one bar at a time, and reports how it would have performed.

Built for **Trumble**, the algorithmic trading event at Parsec, IIT Dharwad. Re-scoring the previous edition's submissions with this engine reproduces the original results exactly (13 of 13 submissions, same PnL to the paisa, same ranking).

## Features

- **No look-ahead bias, by construction.** A strategy sees bar *t* after it closes. Its order fills at the **open of bar *t+1***, the first price available after the decision.
- **Long, short, close and reverse with one formula.** A position is a signed quantity, and every fill is `cash -= qty × price + fee`, `position += qty`.
- **Margin based on equity, not cash.** A trade that increases exposure is rejected if `|position after trade| × price + fee > equity`. Using cash alone would count short-sale proceeds as your own money and allow unlimited shorting.
- **Risk-reducing trades are always allowed**, so a losing position can always be closed.
- **Liquidation.** When equity reaches 0, the position is closed at the next open and the run stops.
- **Strategies see their current equity and cash** (`self.equity`, `self.capital`), set by the engine before every call, so positions can be sized as a fraction of the account.
- **Percentage fees** on every fill.
- **Data validation on load:** missing columns, non-numeric values, NaN and infinity, non-positive prices, `high`/`low` inconsistent with `open`/`close`, and a non-increasing index. Every error names the line in the file.
- **Metrics:** total return, max drawdown, Sharpe ratio (with an optional risk-free rate), round-trip trade count and win rate.

## Project layout

```
bar.py                Bar: one row of price data (immutable dataclass)
loader.py             load_bar(): reads and validates a CSV
engine.py             engine: fills orders, tracks cash, position, equity and the trade book
metrics.py            total_return, max_drawdown, sharpe, trades (round trips), win_rate
run.py                runs one strategy on one data file and prints a report
strategy_template.py  the strategy template to copy and fill in
```

## Quick start

```bash
pip install -r requirements.txt      # Python 3.10+

python run.py data.csv my_strategy        # runs my_strategy.py
python run.py data.csv                    # runs strategy.py
```

The second argument is the strategy file's name **without** `.py`. Without it, `run.py` looks for `strategy.py`.

Settings are at the top of `run.py`:

| Setting | Meaning |
|---|---|
| `INITIAL_CAP` | starting capital |
| `FEE` | fee per fill, in percent of the traded value (`0.08` = 0.08%) |
| `k` | bars per year, for the Sharpe ratio (`365*24*60` for one-minute crypto bars, `252` for daily stock bars) |
| `MIN_TRADES` | minimum number of round trips (competition rule), or `None` |

Example output:

```
Final equity        1000.67
PnL                   +0.67
Total return         +0.07%
Max drawdown          0.12%
Sharpe                2.826
Trades                    1
Win rate            100.00%
Fills                     2
```

## Data format

A CSV with these columns (any letter case, surrounding spaces ignored):

| Column | Required | Notes |
|---|---|---|
| `open`, `close` | yes | must be positive |
| `high`, `low` | no | if present: `high ≥ max(open, close)`, `low ≤ min(open, close)`; if missing: NaN |
| `volume` | no | if present: `≥ 0`; if missing: NaN |
| `index` | no | whole numbers, strictly increasing; created as 0, 1, 2, … if missing |

Missing optional columns are filled with **NaN rather than invented values**. The engine itself only uses `open` and `close`.

## Writing a strategy

Copy `strategy_template.py`, and fill in `signal`:

```python
class Strategy:
    def __init__(self):
        self.equity = 0      # set by the engine before every call to signal
        self.capital = 0     # set by the engine before every call to signal

    def signal(self, bar, holding_quantity, active_received):
        # bar:               the bar that just closed (bar.open, bar.close, bar.high, bar.low, bar.volume, bar.index)
        # holding_quantity:  your current position, from the engine
        # active_received:   True if you hold a position
        # self.equity:       current equity = cash + position × this bar's close
        # self.capital:      current cash
        # return:            > 0 buy, < 0 sell, 0 or None do nothing. Fills at the next bar's open.
        return None

    def on_order_fail(self, qty):
        # optional: called when an order is rejected. Your position did not change.
        return
```

Example: size a new position at 90% of current equity.

```python
units = 0.9 * self.equity / bar.close
```

`self.equity` and `self.capital` are overwritten by the engine on every bar, so don't use those two names for anything else in your strategy.

## How a bar is processed

```
for each bar t:
    1. FILL     the order from bar t-1 at bar t's open (or reject it: margin)
    2. RECORD   equity[t] = cash + position × close[t]
    3. DECIDE   if equity > 0: order = strategy.signal(bar t)   → filled at bar t+1
                else:          close the whole position         → filled at bar t+1, then the run stops
```

An order placed on the last bar is never filled, since there is no next open.

## Metrics

| Metric | Definition |
|---|---|
| Total return | `(E_T − E_0) / E_0` |
| Max drawdown | `max over t of (peak_t − E_t) / peak_t`, where `peak_t` is the highest equity so far. One pass, O(n) |
| Sharpe | `(mean(r) − r_f) / std(r) × √k`, with per-bar returns `r_t = E_t / E_(t−1) − 1` and `k` bars per year. The annual risk-free rate is converted per bar as `(1 + R_f)^(1/k) − 1`. A wipeout counts as a single −100% step |
| Trades | round trips: a trade opens when the position leaves 0 and closes when it returns to 0. A reversal is split into a close and a new open, with the fee split between them by quantity |
| Win rate | share of round trips with a positive PnL (net of fees) |

## Performance

About **2.8 s for 1,000,000 bars**, end to end (load, run and metrics).

## Design notes

- **Fills at the next open, not the current close.** Filling at the close of the bar the strategy just saw would trade at a price that is already in the past.
- **The engine owns the position.** It passes the position to the strategy on every bar, so the two can never disagree.
- **Bars are immutable** (`@dataclass(frozen=True, slots=True)`), so a strategy cannot change prices the engine uses later.
- **Floating-point safety:** an order that would leave a dust position (e.g. `0.1 + 0.2 − 0.3 = 5.55e-17`) is adjusted to close the position exactly, so round trips are always recorded.

## Limitations and roadmap

- Single asset only; market orders only (no limit or stop orders); no slippage model.
- Strategies run in the same process as the engine, so a malicious strategy could read the data file ahead of time or modify engine state. For competitions, each submission should run in a separate, sandboxed process that receives bars one at a time.
- **Planned:** multiple assets sharing one cash balance, walk-forward validation, parallel parameter sweeps, and a **C++ port** benchmarked against this version.

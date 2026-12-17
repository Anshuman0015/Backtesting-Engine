# Backtesting Engine

A general-purpose, event-driven backtesting engine in Python that replays historical price bars through a trading strategy, one bar at a time, and reports how it would have performed.

## Features

- **No look-ahead bias, by construction.** A strategy sees bar *t* after it closes. Its order fills at the **open of bar *t+1***, the first price available after the decision.
- **Long, short, close and reverse with one formula.** A position is a signed quantity, and every fill is `cash -= qty × price + fee`, `position += qty`.
- **Margin based on equity.** An order that **increases exposure or flips the position** is rejected if `|position after trade| × price + fee > equity`, where `price` is the fill price (the bar's open) and equity is marked at that price. A rejected order calls `on_order_fail` exactly once and leaves the position unchanged.
- **Risk-reducing trades are always allowed**, so a losing position can always be closed.
- **Bankruptcy.** When recorded equity reaches 0 or below, the engine returns without calling the strategy and the loop in `run.py` stops immediately. If the price gaps through the account's equity, final equity can be negative (a loss of more than 100%).
- **No forced position closure.** Positions remaining open at the end of a backtest or at bankruptcy are left unclosed. Unrealized PnL is reflected in final equity and total return, but incomplete round trips are excluded from trade count and win rate. No synthetic exit fee is charged.
- **Warm-up.** The first `WARM_UP` bars are fed to the strategy so its indicators can fill up, but no order is filled and the bars are excluded from every metric.
- **Strategies see their current equity and cash** (`self.equity`, `self.capital`), set by the engine before every call once warm-up is over, so positions can be sized as a fraction of the account.
- **Percentage fees** on every fill.
- **Data validation on load:** missing columns, non-numeric values, NaN and infinity, non-positive prices, negative volume, `high`/`low` inconsistent with `open`/`close`, a negative or fractional index, and an index that is not consecutive. Invalid row values are reported with their line numbers in the file; index gaps produce a separate error.
- **Metrics:** total return, max drawdown, Sharpe ratio (with an optional risk-free rate), Calmar ratio, round-trip trade count and win rate.

## Project layout

```
bar.py                Bar: one row of price data (immutable dataclass)
loader.py             load_bar(): reads and validates a CSV
engine.py             engine: fills orders, tracks cash, position, equity and the trade book
metrics.py            total_return, max_drawdown, sharpe, calmar, trades (round trips), win_rate
run.py                runs one strategy on one data file, prints a report and optionally outputs JSON
strategy_template.py  the strategy template to copy and fill in
```

## Quick start

```bash
pip install -r requirements.txt      # Python 3.10+

python run.py data.csv my_strategy        # runs my_strategy.py
python run.py data.csv                    # runs strategy.py
python run.py data.csv my_strategy --json # prints the report and raw JSON metrics
```

The second argument is the strategy file's name **without** `.py`. Without it, `run.py` looks for `strategy.py`.

Use `--json` after an explicit strategy name (including `strategy` if using the default module). The normal report is still printed, followed by a line beginning with `METRICS_JSON:` containing the raw numerical results as JSON. The values are not rounded for display (for example, a total return of 0.01234 represents 1.234%). An unavailable Calmar ratio is represented by `null`. The `report()` and `main()` functions also return the raw metrics dictionary when called from Python.

Settings are at the top of `run.py`:

| Setting | Meaning |
|---|---|
| `INITIAL_CAP` | starting capital |
| `FEE` | fee per fill, in percent of the traded value (`0.08` = 0.08%) |
| `k` | bars per year, for the Sharpe and Calmar ratios (`365*24*60` for one-minute crypto bars, `252` for daily stock bars). **Set it to match your data**; it is not detected from the file |
| `MIN_TRADES` | minimum number of round trips (competition rule), or `None` |
| `WARM_UP` | number of bars at the start used only to warm up the strategy (default `14*24*60`, 14 days of one-minute bars). Set it to `0` for no warm-up, and keep it **below the number of bars in the file** |

Example output:

```
Final equity        1000.67
PnL                   +0.67
Total return         +0.07%
Max drawdown          0.12%
Sharpe Ratio          2.826
Calmar Ratio          1.468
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
| `index` | no | non-negative whole numbers, increasing by exactly 1; created as 0, 1, 2, … if missing |

A supplied `index` is checked for missing or duplicate indices. If it is generated, missing source bars cannot be detected from the index alone.

Missing optional columns are filled with **NaN rather than invented values**. The engine itself only uses `open` and `close`. Any other column in the file (for example a timestamp) is ignored and not passed to the strategy. Columns can be changed in `REQUIRED` in `loader.py` and the fields of `Bar` in `bar.py`.

## Writing a strategy

Copy `strategy_template.py`, and fill in `signal`:

```python
class Strategy:
    def __init__(self):
        self.equity = 0      # set by the engine before every live call to signal
        self.capital = 0     # set by the engine before every live call to signal (stays 0 during warm-up)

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
        # Also called if you return an order during warm-up (it is discarded).
        return
```

Example: size a new position at 90% of current equity.

```python
units = 0.9 * self.equity / bar.close
```

`self.equity` and `self.capital` are overwritten by the engine on every live bar, so don't use those two names for anything else in your strategy.

## Order rules

What `signal` may return, and what the engine does with it:

| Return value | Result |
|---|---|
| a number `> 0` / `< 0` | buy / sell that many units, filled at the next open |
| `None`, `0`, or `\|x\| < 1e-9` | no order (tiny values are treated as float dust) |
| `NaN`, `inf`, a `bool`, or a non-number | `ValueError` naming the bar; the run stops |
| a number within float tolerance of `-holding_quantity`, when the position is non-zero | snapped to close the position **exactly** |

Accepted live orders are converted to Python `float` before being stored as pending orders, including NumPy numeric order quantities.

## Warm-up

Many strategies need some history before they are meaningful (a 200-bar moving average, say). With `WARM_UP = n`:

- `signal` is called on the first `n` bars, with the real `bar` and `holding_quantity` (always 0).
- Any order it returns (anything other than `None` or `0`) is **discarded**, and `on_order_fail` is called with it. That includes the order returned on the last warm-up bar, so the first fill can happen at the second live bar.
- `self.equity` and `self.capital` are **not** updated during warm-up.
- No equity is recorded, so total return, drawdown, Sharpe, Calmar and PnL cover the live bars only, and the first recorded equity equals `INITIAL_CAP`.
- If `n` is at least the number of bars, the run stops with an error, since nothing would be left to test.

Keep position state in `holding_quantity`, not in your own flag: orders from warm-up are never filled, so a flag that assumes they were will be wrong.

## Using the engine directly

`run.py` is a thin driver. To use the engine from your own code:

```python
from engine import engine

account = engine(strategy, fee=0.08, initial_cap=10000, warm_up=0)   # warm_up is optional, default 0

for bar in bars:                  # Bar objects, in order
    account.backtest(bar)
    if account.equity and account.equity[-1] <= 0:
        break                     # bust: stop immediately

account.equity        # equity after each live bar
account.trade_book    # (index, price, qty, fee) per fill
account.pnl           # final equity - initial capital
```

The engine returns without calling the strategy when recorded equity is non-positive. Your loop must stop feeding bars at that point.

## How a bar is processed

```
for each bar t:
    if t is in warm-up:
        strategy.signal(bar t); discard any order           (no fill, no equity recorded)
    else:
        1. FILL     the order from bar t-1 at bar t's open (or reject it: margin)
        2. RECORD   equity[t] = cash + position × close[t]
        3. DECIDE   if equity > 0: order = strategy.signal(bar t)   → filled at bar t+1
                    else:          stop immediately                 (no forced close, no strategy call)
```

An order placed on the last bar is never filled, since there is no next open.

If a position is still open when the data ends (or the run stops due to bankruptcy), it is not force-closed and is not counted as a completed round trip for **Trades**, **Win rate** or the `MIN_TRADES` check. **Final equity, PnL and return** are mark-to-market at the last processed close, with no synthetic exit fee.

## Metrics

All metrics are computed over the live bars only (after warm-up).

| Metric | Definition |
|---|---|
| Total return | `(E_T − E_0) / E_0` |
| Max drawdown | `max over t of (peak_t − E_t) / peak_t`, where `peak_t` is the highest equity so far. One pass, O(n). Can exceed 100% if equity goes negative |
| Sharpe | `(mean(r) − r_f) / std(r) × √k`, with per-bar returns `r_t = E_t / E_(t−1) − 1` and `k` bars per year. The annual risk-free rate is converted per bar as `(1 + R_f)^(1/k) − 1`. A negative final equity uses the actual final return (which can be less than −100%); no clamping is applied |
| Calmar | annualized return divided by max drawdown: `((E_T / E_0)^(k/(n−1)) − 1) / max_drawdown`, where `n` is the number of recorded equity values. N/A if fewer than two equity values, drawdown is zero or final equity is non-positive |
| Trades | round trips: a trade opens when the position leaves 0 and closes when it returns to 0. A reversal is split into a close and a new open, with the fee split between them by quantity |
| Win rate | share of round trips with a positive PnL (net of fees) |

## Performance

About **2.8 s for 1,000,000 bars**, end to end (load, run and metrics).

## Design notes

- **Fills at the next open, not the current close.** Filling at the close of the bar the strategy just saw would trade at a price that is already in the past.
- **The engine owns the position.** It passes the position to the strategy on every bar, so the two can never disagree.
- **Bars are immutable** (`@dataclass(frozen=True, slots=True)`), so a strategy cannot change prices the engine uses later.
- **Floating-point safety:** an order that is within float tolerance of closing the position (e.g. `0.1 + 0.2 − 0.3 = 5.55e-17`) is adjusted to close it exactly. The adjustment applies only to an existing non-zero position and uses `math.isclose` with relative and absolute tolerances of `1e-9`. This prevents near-zero residual positions from being left open. Orders smaller than `1e-9` are discarded before execution.

## Limitations and roadmap

- Single asset only; market orders only (no limit or stop orders); no slippage model.
- Bars have no timestamps, and `k` (bars per year) is set by hand in `run.py`. A wrong `k` gives wrong Sharpe and Calmar ratios.
- The "stop on bankruptcy" rule is in the loop in `run.py`. Code that calls `engine` from its own loop must stop feeding bars immediately when recorded equity is 0 or below.
- Strategies run in the same process as the engine, so a malicious strategy could read the data file ahead of time or modify engine state. For competitions, each submission should run in a separate, sandboxed process that receives bars one at a time.

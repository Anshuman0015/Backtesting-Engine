import sys
import importlib
import json
from engine import engine
from bar import Bar
from loader import load_bar 
from metrics import sharpe, calmar, max_drawdown, total_return, win_rate, trades

MIN_TRADES = None
k = 365*24*60
FEE = 0.08
INITIAL_CAP = 10000
WARM_UP = 14*24*60   # in number of bars

def report(account, k, MIN_TRADES):
    if not account.equity:
        raise ValueError("No equity recorded.")

    trips = trades(account.trade_book)
    drawdown = max_drawdown(account.equity)

    # Raw numerical results
    metrics = {
        "Final equity": account.equity[-1],
        "PnL": account.pnl,
        "Total return": total_return(account.equity),
        "Max drawdown": drawdown,
        "Sharpe Ratio": sharpe(account.equity, k),
        "Calmar Ratio": calmar(drawdown, account.equity, k),
        "Trades": len(trips),
        "Win rate": win_rate(trips),
        "Fills": len(account.trade_book)
    }

    # Formatted results for display
    rows = [
        ("Final equity", f"{metrics['Final equity']:.2f}"),
        ("PnL", f"{metrics['PnL']:+.2f}"),
        ("Total return", f"{metrics['Total return']:+.2%}"),
        ("Max drawdown", f"{metrics['Max drawdown']:.2%}"),
        ("Sharpe Ratio", f"{metrics['Sharpe Ratio']:.3f}"),
        ("Calmar Ratio", f"{metrics['Calmar Ratio']:.3f}"
         if metrics["Calmar Ratio"] is not None else "N/A"),
        ("Trades", f"{metrics['Trades']}"),
        ("Win rate", f"{metrics['Win rate']:.2%}"),
        ("Fills", f"{metrics['Fills']}"),
    ]

    for name, value in rows:
        print(f"{name:<15}{value:>12}")

    if MIN_TRADES:
        result = "FAILED" if metrics["Trades"] < MIN_TRADES else "PASSED"
        print(f"Minimum trade criteria: {result}")

    return metrics

def main():
    path = sys.argv[1]
    module_name = sys.argv[2] if len(sys.argv) > 2 else "strategy"
    module = importlib.import_module(module_name)

    check = getattr(module.Strategy, "signal", None)
    if check is None:
        raise TypeError("strategy needs a 'signal()' method.")
    
    data = load_bar(path)

    account = engine(module.Strategy(), fee=FEE, initial_cap=INITIAL_CAP, warm_up=WARM_UP)

    for row in data.itertuples(index=False):
        bar = Bar(**row._asdict())
        account.backtest(bar)

        if account.equity and account.equity[-1] <= 0: 
            print(f"Account bankrupt at bar {bar.index}. Backtest terminated.")
            break

    if account.quantity != 0 and account.equity[-1] > 0:
        print(f"Run complete. Order with quntity: {account.quantity} left unclosed. This will not be counted as a trade.")

    metrics = report(account, k, MIN_TRADES)

    if "--json" in sys.argv[3:]:
        print("METRICS_JSON:" + json.dumps(metrics, allow_nan=False))

    return metrics
    
if __name__ == "__main__":
    main()
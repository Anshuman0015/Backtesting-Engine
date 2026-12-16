import sys
import importlib
from engine import engine
from bar import Bar
from loader import load_bar 
from metrics import sharpe, max_drawdown, total_return, win_rate, trades

MIN_TRADES = None
k = 365*24*60
FEE = 0.08
INITIAL_CAP = 10000
WARM_UP = 14*24*60   # in number of bars

def report(account, last_bar, k, MIN_TRADES):
    if not account.equity:
        raise ValueError("No equity recorded, probably warmup bars are more than the given bars.")

    book = list(account.trade_book)                 # forcefully closing any active position after backtesting ends
    if account.quantity != 0:
        qty = -account.quantity
        fee = abs(qty * last_bar.close) * FEE / 100
        book.append((last_bar.index, last_bar.close, qty, fee))
    trips = trades(book)
    
    rows = [
        ("Final equity",  f"{account.equity[-1]:.2f}"),
        ("PnL",           f"{account.pnl:+.2f}"),
        ("Total return",  f"{total_return(account.equity):+.2%}"),
        ("Max drawdown",  f"{max_drawdown(account.equity):.2%}"),
        ("Sharpe",        f"{sharpe(account.equity, k):.3f}"),
        ("Trades",        f"{len(trips)}"),
        ("Win rate",      f"{win_rate(trips):.2%}"),
        ("Fills",         f"{len(account.trade_book)}"),
    ]
    for name, value in rows:
        print(f"{name:<15}{value:>12}")

    if MIN_TRADES:
            num_of_trades = len(trips)
            result = "FAILED" if num_of_trades < MIN_TRADES else "PASSED"
            print(f"strategy has {result} the minimum trade criteria. Trades taken: {num_of_trades}. Minimum required: {MIN_TRADES}")
            
    return

def main():
    path = sys.argv[1]
    module_name = sys.argv[2] if len(sys.argv) > 2 else "strategy"
    module = importlib.import_module(module_name)

    check = getattr(module.Strategy, "signal", None)
    if check is None:
        raise TypeError("strategy needs a 'signal()' method.")
    
    data = load_bar(path)

    account = engine(module.Strategy(), fee=FEE, initial_cap=INITIAL_CAP, warm_up=WARM_UP)

    last_bar = None
    flag = False
    for row in data.itertuples(index=False):
        bar = Bar(**row._asdict())
        account.backtest(bar)

        last_bar = row 

        if flag:
            break
        if account.equity and account.equity[-1] <= 0: 
            flag = True
            print(f"Equity hits 0, holding positions will be closed and algorithm stops at {row.index}")

    report(account, last_bar, k, MIN_TRADES)
    
if __name__ == "__main__":
    main()
import statistics 
import math 

def total_return(equity):
    if len(equity) < 2:
        return 0.0
    return (equity[-1]-equity[0])/equity[0]

def max_drawdown(equity):
    if len(equity) < 2:
        return 0.0

    drawdown = 0.0
    peak = equity[0]

    for e in equity:
        peak = max(peak, e)
        drawdown = max(drawdown, 1 - (e / peak))

    return drawdown

def sharpe(equity, k = 365, rf = 0.0):
    # if len(equity) >= 2 and equity[-2] <= 0:
    #     equity = equity[:-2] + [0.0]
    # elif equity and equity[-1] <= 0:
    #     equity = equity[:-1] + [0.0]

    if len(equity) < 3:
        return 0.0
    
    returns = [equity[i] / equity[i-1] - 1 for i in range(1, len(equity))]
    rf_bar = (1 + rf) ** (1 / k) - 1
    sd = statistics.stdev(returns)
    if sd == 0:
        return 0.0
    sharpe_ratio = (statistics.mean(returns) - rf_bar) * math.sqrt(k) / sd

    return sharpe_ratio

def trades(trade_book):
    if not trade_book:
        return []
    
    current_qty = 0
    avg = 0
    pnl = 0
    trade = []
    for index, price, qty, fee in trade_book:
        pnl -= fee
        if current_qty == 0 or current_qty*qty > 0:
            avg = (avg*current_qty + qty*price) / (current_qty + qty)
            current_qty += qty
        else:
            if abs(qty) > abs(current_qty):
                open_fee = fee * (abs(qty) - abs(current_qty)) / abs(qty)   
                pnl += open_fee           
                pnl += (price-avg)*current_qty
                trade.append(pnl)
                pnl = -open_fee 
                avg = price
                current_qty += qty
            else:
                pnl += (price-avg)*(-qty)
                current_qty += qty
                if(current_qty == 0):
                    trade.append(pnl)
                    avg = 0
                    pnl = 0

    return trade

def win_rate(trade):
    if not trade:
        return 0.0
    
    win = 0
    for pnl in trade:
        win = win + 1 if pnl > 0 else win

    return win/len(trade)

def calmar(max_drawdown, equity, k):
    if len(equity) < 2 or max_drawdown == 0 or equity[-1] <= 0:
        return None

    try:
        returns = (equity[-1] / equity[0])**(k/(len(equity)-1)) - 1
        ratio = returns / max_drawdown
    except OverflowError:
        return None

    return ratio if math.isfinite(ratio) else None
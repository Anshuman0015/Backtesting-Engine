import math
import numbers

class engine:
    def __init__(self, strategy, fee, initial_cap):
        self.initial_cap = initial_cap
        self.strat = strategy
        self.capital = initial_cap
        self.trade_book = []
        self.equity = []        
        self.quantity = 0
        self.fee_pct = fee              
        self.pending_order = None     

    def backtest(self, bar):
        if self.pending_order is not None and self.pending_order !=  0:
            qty = self.pending_order
            if abs(self.quantity + qty) < 1e-9:
                qty = (-self.quantity)
            cash = bar.open * qty
            fee = abs(cash)*self.fee_pct/100

            if abs(self.quantity + qty) > abs(self.quantity) and abs((self.quantity+qty)*bar.open) + fee > self.capital + self.quantity*bar.open:
                fail = getattr(self.strat, "on_order_fail", None)
                if fail is not None:
                    fail(qty)
            else:  
                self.quantity += qty
                self.capital -= cash + fee

                self.trade_book.append((bar.index, bar.open, qty, fee))


        self.equity.append(self.capital + self.quantity*bar.close)
        
        if self.equity[-1] <= 0:
            self.pending_order = (-self.quantity)
        else:
            self.strat.equity = self.equity[-1]
            self.strat.capital = self.capital
            order = self.strat.signal(bar, self.quantity, self.active)
            if order is not None and (isinstance(order, bool) or not isinstance(order, numbers.Real) or not math.isfinite(order)):
                raise ValueError(f"bar {bar.index}, invalid order: {order}")
            
            self.pending_order = order

    @property
    def active(self):
        return self.quantity != 0 

    @property
    def pnl(self):         
        return self.equity[-1] - self.initial_cap if self.equity else 0.0
        
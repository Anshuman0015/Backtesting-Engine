import math
import numbers

class engine:
    def __init__(self, strategy, fee, initial_cap, warm_up=0):
        self.initial_cap = initial_cap
        self.strat = strategy
        self.capital = initial_cap
        self.trade_book = []
        self.equity = []        
        self.quantity = 0
        self.fee_pct = fee              
        self.pending_order = None
        self.flag = False  
        self.warm_up = warm_up

    def backtest(self, bar):
        if self.warm_up > 0:
            qty = self.strat.signal(bar, self.quantity, self.active)
            if qty:
                self.failed_order(qty)     # order fail if strategy returns on warmup
                self.flag = False
            self.warm_up -= 1
        else:
            if self.pending_order is not None and self.pending_order !=  0:
                qty = self.pending_order
                if self.quantity != 0 and math.isclose(qty, -self.quantity, rel_tol=1e-9, abs_tol=1e-9):
                    qty = (-self.quantity)
                cash = bar.open * qty
                fee = abs(cash)*self.fee_pct/100

                if abs(self.quantity + qty) > abs(self.quantity) and abs((self.quantity+qty)*bar.open) + fee > self.capital + self.quantity*bar.open:
                    self.failed_order(qty)
                elif (self.quantity+qty)*self.quantity < 0: 
                    new_qty = self.quantity+qty 
                    new_cash = (-self.quantity)*bar.open
                    new_capital = self.capital - new_cash - abs(new_cash)*self.fee_pct/100
            
                    if abs(new_qty*bar.open) + abs(new_qty*bar.open)*self.fee_pct/100 > new_capital:
                        self.failed_order(qty) 

                if not self.flag:  
                    self.quantity += qty
                    self.capital -= cash + fee

                    self.trade_book.append((bar.index, bar.open, qty, fee))

                self.flag = False


            self.equity.append(self.capital + self.quantity*bar.close)

            if self.equity[-1] <= 0:
                return
        
            self.strat.equity = self.equity[-1]
            self.strat.capital = self.capital
            order = self.strat.signal(bar, self.quantity, self.active)

            if order is not None and (isinstance(order, bool) or not isinstance(order, numbers.Real) or not math.isfinite(order)): 
                raise ValueError(f"bar {bar.index}, invalid order: {order}")

            order = None if order is not None and abs(order) < 1e-9 else order

            order = float(order) if order is not None else order
            
            self.pending_order = order

    def failed_order(self, qty):
        fail = getattr(self.strat, "on_order_fail", None)
        if fail is not None:
            fail(qty)
        self.flag = True
        return

    @property
    def active(self):
        return self.quantity != 0 

    @property
    def pnl(self):         
        return self.equity[-1] - self.initial_cap if self.equity else 0.0
        
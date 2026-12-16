class Strategy:
    def __init__(self):
        self.equity = 0
        self.capital = 0      # only assigned after warm up
        
    def signal(self, bar, holding_quantity, active_received):
        quantity = holding_quantity
        active = active_received

        """
        Here you will write your code.
   
        if buy or reduce short position:
            return positive value
        if sell or reduce long position:
            return negative value
        else:
            return None
        """

    def on_order_fail(self, qty):
        """
        In case any order of order quantity 'qty' fails due to any reason, this function gets called.

        However this function is not necessary.
        """

        return
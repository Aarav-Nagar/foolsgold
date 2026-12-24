"""An ordinary backtesting.py script. It does not mention foolsgold.

    pip install backtesting
    foolsgold run examples/google_sma.py

It tries moving-average crossovers on Google's share price from 2004 to 2013,
the sample data that comes with backtesting.py, and prints the best one.
"""
import warnings

import pandas as pd
from backtesting import Backtest, Strategy
from backtesting.lib import crossover
from backtesting.test import GOOG

warnings.filterwarnings("ignore")


class SmaCross(Strategy):
    fast = 10
    slow = 30

    def init(self):
        price = self.data.Close
        self.a = self.I(lambda p: pd.Series(p).rolling(self.fast).mean(), price)
        self.b = self.I(lambda p: pd.Series(p).rolling(self.slow).mean(), price)

    def next(self):
        if crossover(self.a, self.b):
            self.position.close()
            self.buy()
        elif crossover(self.b, self.a):
            self.position.close()
            self.sell()


if __name__ == "__main__":
    backtest = Backtest(GOOG, SmaCross, cash=10_000, commission=0.002, finalize_trades=True)
    best = backtest.optimize(fast=range(5, 45, 5), slow=range(20, 200, 15), maximize="Sharpe Ratio",
                             constraint=lambda p: p.fast < p.slow)
    print("Best of the search: %s" % best["_strategy"])
    print("Return %.0f%%, Sharpe ratio %.2f" % (best["Return [%]"], best["Sharpe Ratio"]))

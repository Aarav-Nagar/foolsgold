# Patch notes

## 0.2.0 (December 2026)

Version 0.1.0 could judge a search, but only from the command line, and only if you
had logged every try yourself. This version removes both limits.

**New**

- **A web page you can try.** Search 192 strategies on random numbers, watch one look
  brilliant, then rub it on the tile to see what it does on five years it was not
  picked on. The page runs this package in the browser, so its numbers are the
  package's numbers. A test fails if the two ever differ.
- **`foolsgold run script.py`** logs every backtest in a backtesting.py script,
  including each try inside `optimize()`. The script needs no changes.
  `fg.watch("study")` does the same in a notebook.
- **`foolsgold check file.csv`** judges a file with one column per strategy. The web
  page does the same, without uploading your file.
- **Probability of Backtest Overfitting.** It re-runs the act of picking a winner on 252
  halves of the history and reports how often that winner flops on the other half.

**Fixed**

- Returns that repeat from day to day, such as stale or smoothed prices, made a strategy
  look better tested than it was. The number of observations is now cut to allow for
  this. The change can only make a verdict stricter.
- A strategy that loses everything is still a try. `foolsgold run` logs it as one.

**Still missing**

- Automatic logging for vectorbt and backtrader.
- A way to know about tries made before you installed foolsgold.

## 0.1.0 (November 2026)

First release: the hash-chained trial log, the Deflated Sharpe verdict, `report`, `log`,
`verify`, `badge` and `demo`.

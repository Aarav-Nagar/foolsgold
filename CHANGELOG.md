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

- **Tries of different lengths were counted as one idea.** One near-copy among 40 unrelated
  strategies of other lengths made 41 tries count as 1.1, and random numbers could pass. Tries
  that cannot be compared now count as separate ideas.
- **A pool of processes hid the search.** With the pool backtesting.py suggests on Windows,
  1 of 90 tries was logged. All of them are now, and `foolsgold run` says so if any is not.
- **Account values read as daily returns could pass.** Files are checked for that, for days in
  the wrong order, missing numbers, number headings and one share's own prices.
- A killed run left a lock behind that made the next run lose tries.
- Several sentences claimed too much. A 95% test result is not a 95% chance that a strategy
  is real, and the luck line is an average, not a limit.

- Returns that repeat from day to day, such as stale or smoothed prices, made a strategy
  look better tested than it was. The number of observations is now cut to allow for
  this. The change can only make a verdict stricter.
- A strategy that loses everything is still a try. `foolsgold run` logs it as one.

**Still missing**

- Automatic logging for vectorbt and backtrader.
- A way to know about tries made before you installed foolsgold.
- Near-copies of one idea still pass on random numbers about 7% of the time, not 5%.

## 0.1.0 (November 2026)

First release: the hash-chained trial log, the Deflated Sharpe verdict, `report`, `log`,
`verify`, `badge` and `demo`.

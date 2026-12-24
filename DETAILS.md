# Fool's Gold: the full details

This is the long version, with the method, test results, sources and limits. The short version is in [README.md](README.md).

**The odometer for backtests.** It counts every strategy you try, then tells you
whether your best result beats what luck alone would have produced.

**[Try it in your browser](https://aarav-nagar.github.io/foolsgold/)**: search
192 worthless strategies, watch one look brilliant, then test it. You can check a
CSV of your own strategies there too. Nothing is uploaded.

[![CI](https://github.com/Aarav-Nagar/foolsgold/actions/workflows/ci.yml/badge.svg)](https://github.com/Aarav-Nagar/foolsgold/actions/workflows/ci.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen)
![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)

```
$ foolsgold demo
Searching 192 moving-average strategies on 10 years of pure noise.
By construction none of them has any edge.

foolsgold | study "noise-search"
--------------------------------------------------------------------
  Trials recorded           192      127.8 independent, typical correlation 0.58
  Best trial                #120 fast=13 side=fade slow=200
  Track record              10.0 yrs 2520 observations

  Sharpe you would report   0.68     annualized
  Luck threshold            0.91     expected best of 128 zero-edge tries
  Naive confidence (PSR)    98.4%    ignores the search
  Deflated Sharpe (DSR)     23.7%    counts the search
  Haircut Sharpe            0.00     Bonferroni-adjusted
  Track record needed       not reachable at today's luck threshold

  Overfitting (PBO)         43.3%    of 252 re-splits drop the winner to the bottom half
  Winner averages a loss    43.3%    of those re-splits

  Verdict: FOOL'S GOLD - no better than the best of that many zero-edge tries.
```

That market was random numbers. The winning strategy still passes the usual test
at 98.4%, until you count the 191 others that were tried with it.

## The problem

Try enough strategies and one will look good by chance. The statistics to
correct for that have existed since 2014, and they all need one input: **how
many things did you try?** Nobody knows. The losing runs were in a notebook
cell that got overwritten, a parameter sweep nobody saved, or an AI agent's
overnight session that reported only the winner.

Other tools compute the correction if you type in the trial count. foolsgold
measures it. One line in your backtest logs every run to a tamper-evident
file, and `foolsgold report` does the rest.

## Install

```
pip install git+https://github.com/Aarav-Nagar/foolsgold
```

Pure Python, 3.9+, no dependencies. Accepts lists, NumPy arrays and pandas
Series without importing either.

## Use

### With backtesting.py: change nothing

```
foolsgold run my_backtest.py
```

Your script runs as usual. foolsgold logs every backtest in it, including each
try inside `optimize()`, then judges the best one.
[examples/google_sma.py](examples/google_sma.py) is an ordinary script that never
mentions foolsgold. It searches Google's share price from 2004 to 2013:

```
$ foolsgold run examples/google_sma.py
Best of the search: SmaCross(fast=10,slow=35)
Return 595%, Sharpe ratio 0.68

foolsgold logged 90 backtests from this run.

  Naive confidence (PSR)    99.7%    ignores the search
  Deflated Sharpe (DSR)     86.3%    counts the search
  Verdict: UNPROVEN - beats the luck threshold, but not at 95% confidence.
```

(Shortened. The 90 are 89 different rules and one repeat of the winner, which is
not counted twice. The full report shows foolsgold's own Sharpe ratio, 0.92: it uses the
average daily return, and backtesting.py uses the compounded one.)

In a notebook, call `fg.watch("momentum")` once before you start.

### With a spreadsheet

```
foolsgold check strategies.csv
```

The file needs one row per day and one column per strategy. A date column is
used to put the days in order, then left out. Add `--equity` if the columns are account values instead of returns.

### With anything else

Decorate the function that runs one backtest:

```python
import foolsgold as fg

@fg.trial(study="momentum")
def backtest(lookback, hold):
    ...
    return daily_returns        # list, array or Series

for lookback in range(5, 120, 5):
    for hold in (1, 5, 21):
        backtest(lookback, hold)

print(fg.report("momentum"))
```

Or log a run from anywhere:

```python
fg.record(returns, study="momentum", params={"lookback": 20, "hold": 5})
fg.record(equity=equity_curve, study="momentum", periods_per_year=52)
```

A **study** is a set of attempts at the same goal. The search penalty is
computed per study, so every variation you would have been happy to report
belongs in the same one.

Then, from the shell:

| Command | What it does |
|---|---|
| `foolsgold run script.py` | Runs a backtesting.py script, logs every try, judges the best. Options for foolsgold go before the file name. |
| `foolsgold check file.csv` | Judges a file with one column per strategy. |
| `foolsgold report` | The verdict for each study. `--json` for machines, `--md` for a receipt to paste beside your result. |
| `foolsgold report --strict` | Exits 1 unless every study passes. Use it in CI. |
| `foolsgold log` | Lists recorded trials. |
| `foolsgold verify` | Checks that no trial was edited or removed. |
| `foolsgold badge -o badge.svg` | A badge showing trial count and Deflated Sharpe. |
| `foolsgold demo` | The noise search above, plus one planted real strategy that passes. |

## Reading the report

| Line | Meaning |
|---|---|
| Trials recorded | Distinct backtests in this study, and how many independent bets they amount to once correlation between them is taken into account. |
| Luck threshold | The best Sharpe you should expect from that many strategies if none of them worked. |
| Naive confidence (PSR) | How strongly the record beats zero if this had been your only attempt (one minus the p-value). It is not the chance that the strategy is real. |
| Deflated Sharpe (DSR) | The same test against the luck threshold. 95% or more is a `PASS`. |
| Haircut Sharpe | What the Sharpe is worth after a Bonferroni correction for the number of trials. |
| Track record needed | How much data this Sharpe would need if the luck threshold stayed where it is now. |
| Overfitting (PBO) | Split the history in half 252 ways and pick a winner on one half each time. This is how often that winner lands in the bottom half of the field on the other half. The winner is picked again each time, so it is not always your best trial. Pure noise averages about 50%. |

The formulas, their sources and the reasoning are in
[docs/how-it-works.md](docs/how-it-works.md).

## With AI coding agents

An agent asked to "find a profitable strategy" will run dozens of backtests
and report the best one. Put this in your `AGENTS.md` or `CLAUDE.md`:

```markdown
## Backtesting rules
- Log every backtest with `foolsgold.record(returns, study=..., params=...)`,
  including the ones that fail or look bad.
- Never report a Sharpe ratio alone. Run `foolsgold report --study <name>` and
  report its verdict, trial count and Deflated Sharpe Ratio.
- Never edit or delete anything in `.foolsgold/`. Run `foolsgold verify`
  before reporting results.
```

Because each ledger entry includes a hash of the one before it, a deleted or
edited trial is detectable afterwards.

## Does it work?

`tools/evidence.py` repeats the 192-strategy search on 300 different
pure-noise markets (5 years each), where every "discovery" is false:

| | Searches fooled |
|---|---|
| Judging the winner as if it were the only try (PSR >= 95%) | 226 of 300 (75%) |
| foolsgold verdict `PASS` | 0 of 300 |

Zero is stricter than the 5% a perfectly calibrated test would allow, because
the count of independent trials usually errs on the high side. Near-copies of
one idea are the exception: with five strategies that move almost together,
224 of 3,000 noise searches passed (7%). Run it yourself; it takes a few minutes.
Every figure quoted here and on the web page comes from
[docs/data/evidence.json](docs/data/evidence.json), and a test compares them.

## What it does not do

- **It only counts trials that reach it.** Ideas you tested before installing
  it, or discarded after reading someone else's backtest, are invisible.
  Treat the trial count as a lower bound.
- **It is tamper-evident, not tamper-proof.** Deleting the whole ledger starts
  a clean history. Commit `.foolsgold/ledger.jsonl` to git, or publish the
  ledger head hash with your result, to pin it.
- **It tests for luck, not for bugs.** A backtest that peeks at future data
  can produce a Sharpe so high it passes every test here. Check for lookahead
  bias separately.
- **Smoothed returns are only partly handled.** Returns that repeat (illiquid
  assets, stale prices) make a record look longer than it is. The number of
  observations is cut to allow for that, but the Sharpe ratio itself is not
  changed.
- **It misses some real strategies.** With a true Sharpe ratio of 2 hidden among
  192 useless ones and five years of data, 171 of 300 passed.
- **It compares with zero, not with the market.** When prices rise for years,
  simply holding can pass.
- **Only trials of the same length can be compared.** Any others count as
  separate ideas, which is the strict side.
- Nothing here is investment advice.

## Roadmap

- Automatic logging for vectorbt and backtrader, as there now is for
  backtesting.py
- An MCP server and agent hook so an AI agent's runs are logged whether or not
  it cooperates
- A notebook cell magic
- PyPI release

Issues and pull requests are welcome, especially adapters for backtest
libraries you use.

## How it was made

Aarav Nagar chose the problem and directed the work. Claude Code wrote the software.
The changes in each version are in the [patch notes](CHANGELOG.md).

## License

MIT

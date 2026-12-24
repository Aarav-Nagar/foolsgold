# Fool's Gold

**Try enough trading strategies and one will look brilliant by luck. Fool's Gold counts every try, then tells you if your best one beats luck.**

[**Try it in your browser**](https://aarav-nagar.github.io/foolsgold/) · [Full details](DETAILS.md) · [How the math works](docs/how-it-works.md) · [What changed](CHANGELOG.md)

[![CI](https://github.com/Aarav-Nagar/foolsgold/actions/workflows/ci.yml/badge.svg)](https://github.com/Aarav-Nagar/foolsgold/actions/workflows/ci.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen)
![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)

![192 random strategies stacked as gold blocks. The best one falls short of what luck alone would give](docs/social.png)

## The problem

Flip enough coins and one of them will land heads ten times in a row. Testing strategies on old prices works the same way. If you try 192 and show only the best, it can look great and mean nothing.

The fix needs one number: **how many did you try?** Most people don't know. Fool's Gold keeps count for you.

## See it work

This searches 192 strategies on made-up random prices, so none of them can really work:

```
$ foolsgold demo

  Trials recorded           192
  Naive confidence (PSR)    98.4%    ignores the search
  Deflated Sharpe (DSR)     23.7%    counts the search

  Verdict: FOOL'S GOLD - no better than the best of that many zero-edge tries.
```

(Shortened.) Looked at alone, the winner scores 98.4% on the usual test, where 95% is a pass. Count all 192 tries and it scores 23.7%.

## Use it

```sh
pip install git+https://github.com/Aarav-Nagar/foolsgold
```

**You have a [backtesting.py](https://kernc.github.io/backtesting.py/) script.** Change nothing:

```sh
foolsgold run my_backtest.py
```

**You have a spreadsheet,** with one row per day and one column per strategy:

```sh
foolsgold check strategies.csv
```

**You have your own Python code.** Add one line above the function that runs a test:

```python
import foolsgold as fg

@fg.trial(study="momentum")
def backtest(lookback, hold):
    ...
    return daily_returns

print(fg.report("momentum"))    # after you have run your tests
```

It is plain Python with no other packages needed. The other commands, and rules you can give an AI coding agent, are in [DETAILS.md](DETAILS.md).

## Does it work?

We ran that 192-strategy search on 300 random markets, where every "discovery" is false:

| | Fooled |
|---|---|
| Judging the winner as if it were the only try | 226 of 300 |
| Fool's Gold | 0 of 300 |

It is strict, so it also misses good strategies. With one real strategy hidden among 192 useless ones, 171 of 300 passed and 129 were missed. It can still be fooled by near-copies of one idea: 224 of 3,000 noise searches passed (7%).

## Good to know

- It counts only the tries it sees. Anything you tested before installing it is missing.
- The log shows if someone edits or removes a try, but deleting the whole log starts a clean one.
- It tests for luck, not for bugs. A test that peeks at future prices can still pass.
- It compares with zero, not with the market. When prices rise for years, simply holding can pass.
- Nothing here is investment advice.

## Credits

Aarav Nagar chose the problem and directed the work. **AI help:** Claude Code wrote the software. Code: [MIT](LICENSE).

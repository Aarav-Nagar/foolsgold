"""Log every backtesting.py run without touching the script that makes them.

backtesting.py sends each attempt through `Backtest.run`, including every try
inside `optimize()`. Wrapping that one method counts the whole search.
"""
from __future__ import annotations

import functools
import math
import os
import runpy
import sys
import warnings
from typing import Any, Dict, List, Optional, Tuple

from .api import record
from .ledger import Ledger

_active: Dict[str, Any] = {}


def _daily(equity: Any) -> Tuple[List[float], float]:
    """Turn an equity curve into returns and a number of periods a year.
    Several prices a day are first cut to the last one of each day."""
    index = equity.index
    if not hasattr(index, "normalize"):                  # plain row numbers: assume trading days
        return [float(v) for v in equity.tolist()], 252.0
    day = index.normalize()
    equity = equity[~day.duplicated(keep="last")]
    values, days = [float(v) for v in equity.tolist()], equity.index
    years = (days[-1] - days[0]).total_seconds() / (365.25 * 86400) if len(days) > 1 else 0.0
    if years <= 0:
        return values, 252.0
    rate = (len(values) - 1) / years
    # Snap to the usual calendars: every day, trading days, weeks, months, quarters, years.
    return values, min((365.0, 252.0, 52.0, 12.0, 4.0, 1.0), key=lambda p: abs(math.log(rate / p)))


def _returns(values: List[float]) -> List[float]:
    """Unlike a normal equity curve, a backtest can go broke. It then earns nothing more."""
    return [max(b, 0.0) / a - 1.0 if a > 0 else 0.0 for a, b in zip(values, values[1:])]


def _log(backtest: Any, params: Dict[str, Any], stats: Any) -> None:
    strategy = getattr(backtest, "_strategy", None)
    values, per_year = _daily(stats["_equity_curve"]["Equity"])
    if len(values) < 3:
        return
    record(_returns(values), study=_active["study"], params={"strategy": getattr(strategy, "__name__", "?"), **params},
           periods_per_year=per_year, ledger=_active["ledger"])


def watch(study: str = "default", ledger: Optional[Ledger] = None) -> None:
    """From now on, log every backtesting.py run in this program to `study`."""
    try:
        from backtesting import Backtest
    except ImportError:
        raise ImportError("watch() logs runs made with backtesting.py, which is not installed here. "
                          "For other tools, log each run with foolsgold.record(returns).") from None
    _active.update(study=study, ledger=ledger or Ledger())
    if getattr(Backtest.run, "_foolsgold", False):
        return
    original = Backtest.run

    @functools.wraps(original)
    def run(self, **kwargs):
        stats = original(self, **kwargs)
        try:
            _log(self, kwargs, stats)
        except Exception as e:                           # a logging problem must not end someone's search
            warnings.warn("foolsgold could not log this run: %s" % e, RuntimeWarning, stacklevel=2)
        return stats

    run._foolsgold = True
    Backtest.run = run


def run_script(path: str, args: List[str], study: Optional[str] = None, ledger: Optional[Ledger] = None) -> str:
    """Run a Python file with every backtest logged. Returns the study's name."""
    study = study or os.path.splitext(os.path.basename(path))[0]
    watch(study, ledger)
    before = sys.argv[:], sys.path[:]
    sys.argv = [path] + list(args)
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    try:
        runpy.run_path(path, run_name="__main__")
    finally:
        sys.argv, sys.path[:] = before
    return study

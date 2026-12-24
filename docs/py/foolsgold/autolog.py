"""Log every backtesting.py run without touching the script that makes them.

backtesting.py sends each attempt through `Backtest.run`, including every try
inside `optimize()`. Wrapping that one method counts the whole search.
"""
from __future__ import annotations

import contextlib
import functools
import math
import multiprocessing
import multiprocessing.dummy
import os
import runpy
import sys
import warnings
from typing import Any, Dict, List, Optional, Tuple

from .api import record
from .ledger import Ledger

_active: Dict[str, Any] = {}
lost: List[str] = []            # why a try could not be logged, one line for each


def _daily(equity: Any, opening: Optional[float] = None) -> Tuple[List[float], float]:
    """Turn an equity curve into returns and a number of periods a year.
    Several prices a day are first cut to the last one of each day."""
    index = equity.index
    if not hasattr(index, "normalize"):                  # plain row numbers: assume trading days
        return [float(v) for v in equity.tolist()], 252.0
    day = index.normalize()
    last = ~day.duplicated(keep="last")
    within_days, equity = not last.all(), equity[last]
    values, days = [float(v) for v in equity.tolist()], equity.index
    if within_days and opening:
        values.insert(0, float(opening))                 # or the first day's trading would be missed
    years = (days[-1] - days[0]).total_seconds() / (365.25 * 86400) if len(days) > 1 else 0.0
    if years <= 0:
        return values, 252.0
    rate = (len(days) - 1) / years
    # Snap to the usual calendars: every day, currency days, trading days, weeks, months, quarters, years.
    return values, min((365.0, 312.0, 252.0, 52.0, 12.0, 4.0, 1.0), key=lambda p: abs(math.log(rate / p)))


def _returns(values: List[float]) -> List[float]:
    """Unlike a normal equity curve, a backtest can go broke. It then earns nothing more."""
    return [max(b, 0.0) / a - 1.0 if a > 0 else 0.0 for a, b in zip(values, values[1:])]


def _log(backtest: Any, params: Dict[str, Any], stats: Any) -> None:
    strategy = getattr(backtest, "_strategy", None)
    values, per_year = _daily(stats["_equity_curve"]["Equity"], getattr(backtest, "_cash", None))
    if len(values) < 3:
        raise ValueError("it covers fewer than three days")
    record(_returns(values), study=_active["study"], params={"strategy": getattr(strategy, "__name__", "?"), **params},
           periods_per_year=per_year, ledger=_active["ledger"])


@contextlib.contextmanager
def _in_sight():
    """Keep the tries where they can be counted.

    A pool of new processes starts without foolsgold in it, so every try in there would
    go unseen. A forked process keeps it, and so does a thread."""
    import backtesting
    pool = getattr(backtesting, "Pool", None)
    theirs = getattr(pool, "__module__", "") != "backtesting"
    forks = multiprocessing.get_start_method() == "fork" if theirs else sys.platform.startswith("linux")
    if pool is None or forks:
        yield
        return
    backtesting.Pool = multiprocessing.dummy.Pool
    try:
        yield
    finally:
        backtesting.Pool = pool


def _count_inside(cls: Any, name: str) -> None:
    original = getattr(cls, name)

    @functools.wraps(original)
    def method(self, *args, **kwargs):
        with _in_sight():
            return original(self, *args, **kwargs)

    setattr(cls, name, method)


def watch(study: str = "default", ledger: Optional[Ledger] = None) -> None:
    """From now on, log every backtesting.py run in this program to `study`."""
    try:
        from backtesting import Backtest
    except ImportError:
        raise ImportError("watch() logs runs made with backtesting.py, which is not installed here. "
                          "For other tools, log each run with foolsgold.record(returns).") from None
    if not _active.get("fixed"):                         # `foolsgold run` has already chosen a study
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
            lost.append(str(e))
            warnings.warn("foolsgold could not log this run: %s" % e, RuntimeWarning, stacklevel=2)
        return stats

    run._foolsgold = True
    Backtest.run = run
    if hasattr(Backtest, "optimize"):
        _count_inside(Backtest, "optimize")
    try:
        from backtesting.lib import MultiBacktest
    except ImportError:
        return
    _count_inside(MultiBacktest, "run")


def study_name(path: str) -> str:
    """The file's name. For main.py, which every project has, the folder's name goes in front."""
    folder, file = os.path.split(os.path.abspath(path))
    stem = os.path.splitext(file)[0]
    return "%s/%s" % (os.path.basename(folder), stem) if stem in ("main", "__main__") else stem


def run_script(path: str, args: List[str], study: Optional[str] = None, ledger: Optional[Ledger] = None) -> str:
    """Run a Python file with every backtest logged. Returns the study's name."""
    study = study or study_name(path)
    watch(study, ledger)
    _active["fixed"] = True
    lost.clear()
    before = sys.argv[:], sys.path[:]
    sys.argv = [path] + list(args)
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    try:
        runpy.run_path(path, run_name="__main__")
    finally:
        sys.argv, sys.path[:] = before
        _active["fixed"] = False
    return study

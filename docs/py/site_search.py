"""What the web page runs. tools/build_site.py calls it ahead of time and the
page's worker calls the same file in the browser, so both give the same numbers.

Every statistic comes from the foolsgold package. This file only arranges them.
"""
from __future__ import annotations

import math
import tempfile
from operator import mul
from typing import Any, Dict, List

from foolsgold import demo, stats
from foolsgold.api import record
from foolsgold.ledger import Ledger
from foolsgold.reporting import build, render_text
from foolsgold.table import BadFile, check_table      # noqa: F401  (the page catches BadFile)

DAYS = 252
PICKED, FRESH = 10, 5          # years the winner is chosen on, then years it has never seen
EDGE = 2.0                     # true Sharpe ratio of the planted strategy
STEP = 5                       # the drawn line keeps one point per trading week


def _annual(returns: List[float]) -> float:
    return stats.moments(returns).sharpe * math.sqrt(DAYS)


def _growth(returns: List[float]) -> List[float]:
    out, value = [1.0], 1.0
    for i, r in enumerate(returns, 1):
        value *= 1.0 + r
        if i % STEP == 0:
            out.append(round(value, 4))
    return out


def _luck_so_far(series: List[List[float]], sharpes: List[float]) -> List[float]:
    """The luck threshold after 1, 2, 3... tries, for the moving line on the page."""
    unit = []
    for s in series:
        mean = math.fsum(s) / len(s)
        sd = math.sqrt(math.fsum((x - mean) ** 2 for x in s) / len(s))
        unit.append([(x - mean) / sd for x in s])
    n, total, out = len(series[0]), 0.0, []
    known: Dict[tuple, float] = {}
    for k in range(len(series)):
        for j in range(k):
            # Tries come in mirrored twos (with the trend, against it), and a mirror
            # image has the same squared correlation, so each pair of ideas is done once.
            pair = (j // 2, k // 2)
            if pair not in known:
                known[pair] = (math.fsum(map(mul, unit[j], unit[k])) / n) ** 2
            total += known[pair]
        count = k + 1
        if count < 2:
            out.append(0.0)
            continue
        r2 = min(1.0, max(0.0, total / (count * k / 2.0) - 1.0 / n))
        mean = math.fsum(sharpes[:count]) / count
        var = math.fsum((x - mean) ** 2 for x in sharpes[:count]) / k
        out.append(round(stats.expected_max_sharpe(stats.effective_trials(count, r2), var), 4))
    return out


def _numbers(report) -> Dict[str, Any]:
    d = report.to_dict()
    keep = ("verdict", "n_trials", "n_effective", "sharpe", "luck_threshold", "psr", "dsr",
            "haircut_sharpe", "years_needed", "pbo", "pbo_loss", "pbo_splits", "observations", "years")
    return {k: d[k] for k in keep}


def search(seed: int, planted: bool = False) -> Dict[str, Any]:
    """Try all 192 strategies on one random market, then follow the winner onto fresh days."""
    warmup = max(demo.SLOWS)
    split = DAYS * PICKED
    market = demo.noise_market(DAYS * (PICKED + FRESH) + warmup, seed)
    tries, whole = [], []
    for fast, slow, direction in demo.grid():
        tries.append({"fast": fast, "slow": slow, "side": "trend" if direction > 0 else "fade"})
        whole.append(demo.sma_crossover(market, fast, slow, direction))
    if planted:
        tries.append({})
        whole.append(demo.real_edge(DAYS * (PICKED + FRESH), seed + 1, EDGE))
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(tmp)
        for params, returns in zip(tries, whole):
            record(returns[:split], study="your search", params=params, ledger=ledger,
                   name=None if params else "the planted one")
        report = build("your search", ledger)
    picked = [r[:split] for r in whole]
    sharpes = [_annual(r) for r in picked]
    best = report.best_seq - 1
    luck = _luck_so_far(picked, sharpes)
    luck[-1] = round(report.luck_threshold, 4)
    after = whole[best][split:]
    growth = _growth(whole[best])
    return {
        "seed": seed,
        "planted": planted,
        "tries": [[t.get("fast"), t.get("slow"), t.get("side")] for t in tries],
        "sharpes": [round(s, 4) for s in sharpes],
        "luck": luck,
        "best": best,
        "growth": growth,
        "split": split // STEP,
        "after": {"sharpe": round(_annual(after), 4), "gain": growth[-1] / growth[split // STEP] - 1.0},
        "gain": growth[split // STEP] - 1.0,
        "report": _numbers(report),
        "text": _without_head(report),
    }


def _without_head(report) -> str:
    """The report as the command line prints it, minus the ledger hash (it changes with the clock)."""
    return "\n".join(line for line in render_text(report).splitlines() if "Ledger head" not in line)


def check_csv(text: str, kind: str = "returns", per_year: float = 252.0) -> Dict[str, Any]:
    """Judge a visitor's file."""
    report, used, dropped = check_table(text, kind, per_year)
    return {
        "names": [name for name, _ in used],
        "sharpes": [round(e["sharpe"] * math.sqrt(per_year), 4) for _, e in used],
        "best": [e["seq"] for _, e in used].index(report.best_seq),
        "repeats": report.n_duplicates,
        "dropped": dropped,
        "report": _numbers(report),
        "text": _without_head(report),
    }

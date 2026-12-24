"""Work out every number the web page and README quote about how often foolsgold is right.

    python tools/evidence.py             all of it (a few minutes)
    python tools/evidence.py --runs 20   a quick look

Writes docs/data/evidence.json. A test checks that the page and README quote that file.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

import site_search                                  # noqa: E402
from foolsgold import __version__, demo             # noqa: E402
from foolsgold.api import record                    # noqa: E402
from foolsgold.ledger import Ledger                 # noqa: E402
from foolsgold.reporting import PASS, build         # noqa: E402

YEARS, EDGE = 5, 2.0


def five_years(seed: int):
    """192 strategies on five years of random numbers, judged without and with one that really works."""
    market = demo.noise_market(252 * YEARS + max(demo.SLOWS), seed)
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(tmp)
        for fast, slow, side in demo.grid():
            record(demo.sma_crossover(market, fast, slow, side), study="search",
                   params={"fast": fast, "slow": slow, "side": side}, ledger=ledger)
        noise = build("search", ledger)
        record(demo.real_edge(252 * YEARS, seed + 1, EDGE), study="search", name="the real one", ledger=ledger)
        hidden = build("search", ledger)
    return noise.psr >= 0.95, noise.verdict == PASS, hidden.verdict == PASS and hidden.best_name == "the real one"


def fresh_years(seed: int):
    """The page's own search: chosen on ten years, then followed for five it has never seen."""
    r = site_search.search(seed)
    return r["report"]["psr"] >= 0.95, r["report"]["sharpe"], r["after"]["sharpe"]


def near_copies(seed: int) -> bool:
    """Five useless strategies that move almost together (correlation 0.9), over three years."""
    rng = random.Random(1_000_000 + seed)
    shared = [rng.gauss(0, 1) for _ in range(756)]
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(tmp)
        for _ in range(5):
            record([0.01 * (0.9 ** 0.5 * s + 0.1 ** 0.5 * rng.gauss(0, 1)) for s in shared], study="copies", ledger=ledger)
        return build("copies", ledger).verdict == PASS


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=300)
    parser.add_argument("--fresh", type=int, default=60)
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--copies", type=int, default=3000)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        five = list(pool.map(five_years, range(args.runs)))
        fresh = list(pool.map(fresh_years, range(args.fresh)))
        copies = sum(pool.map(near_copies, range(args.copies), chunksize=50))
    out = {
        "version": __version__,
        "five_years": {"searches": args.runs, "fooled_judging_it_alone": sum(a for a, _, _ in five),
                       "fooled_counting_every_try": sum(b for _, b, _ in five),
                       "real_one_hidden_and_passed": sum(c for _, _, c in five)},
        "fresh_years": {"searches": args.fresh, "looked_real": sum(a for a, _, _ in fresh),
                        "sharpe_when_picked": round(sum(b for _, b, _ in fresh) / len(fresh), 2),
                        "sharpe_on_fresh_years": round(sum(c for _, _, c in fresh) / len(fresh), 2)},
    }
    out["near_copies"] = {"searches": args.copies, "passed": copies}
    print(json.dumps(out, indent=1))
    if args.runs == 300 and args.fresh == 60:
        (ROOT / "docs/data/evidence.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Build the parts of the web page that come from the package.

    python tools/build_site.py           write docs/data and docs/py
    python tools/build_site.py --check   exit 1 if they are out of date
    python tools/build_site.py --code    only the package copy and the sample file

docs/py holds a copy of the package for the browser. docs/data holds twelve random
markets worked out ahead of time, so the page is ready before Python has loaded.
"""
from __future__ import annotations

import json
import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

import site_search                                  # noqa: E402
from foolsgold import __version__, demo             # noqa: E402

DOCS = ROOT / "docs"
MARKETS = 12
MODULES = ("__init__", "api", "autolog", "demo", "ledger", "reporting", "stats", "table")


def _clean(text: str) -> bytes:
    return text.replace("\r\n", "\n").encode("utf-8")


def python_files() -> dict:
    files = {"foolsgold/%s.py" % m: _clean((ROOT / "src/foolsgold" / (m + ".py")).read_text(encoding="utf-8"))
             for m in MODULES}
    files["site_search.py"] = _clean((ROOT / "tools/site_search.py").read_text(encoding="utf-8"))
    return {"py/" + name: data for name, data in files.items()}


def _job(job):
    return site_search.search(*job)


def _compact(value) -> bytes:
    return (json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8")


def markets() -> dict:
    jobs = [(seed, planted) for seed in range(MARKETS) for planted in (False, True)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        done = list(pool.map(_job, jobs))
    noise = {"version": __version__, "markets": [r for r in done if not r["planted"]]}
    planted = {"version": __version__, "markets": [r for r in done if r["planted"]]}
    return {"data/noise.json": _compact(noise), "data/planted.json": _compact(planted)}


def sample_csv() -> dict:
    """Three years of 24 moving-average strategies on random numbers, for the file checker."""
    days = 756
    market = demo.noise_market(days + max(demo.SLOWS), 42)
    combos = random.Random(1).sample(list(demo.grid()), 24)
    columns = [demo.sma_crossover(market, *c) for c in combos]
    names = ["%s %d/%d" % ("with" if c[2] > 0 else "against", c[0], c[1]) for c in combos]
    lines = ["day," + ",".join(names)]
    lines += ["%d," % (d + 1) + ",".join("%.5f" % c[d] for c in columns) for d in range(days)]
    return {"data/sample.csv": ("\n".join(lines) + "\n").encode("utf-8")}


def _same(a, b) -> bool:
    """Equal, apart from the last digits of a decimal, which differ between operating systems."""
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-3)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(_same, a, b))
    return a == b


def _current(name: str, data: bytes) -> bool:
    if not (DOCS / name).exists():
        return False
    saved = (DOCS / name).read_bytes().replace(b"\r\n", b"\n")   # Git may check text out with Windows line endings
    return saved == data or (name.endswith(".json") and _same(json.loads(saved), json.loads(data)))


def main() -> int:
    files = {**python_files(), **sample_csv()}
    if "--code" not in sys.argv:                         # the markets take about 40 seconds
        files.update(markets())
    if "--check" in sys.argv:
        stale = [n for n, data in files.items() if not _current(n, data)]
        print("out of date: " + ", ".join(stale) if stale else "docs/ is up to date")
        return 1 if stale else 0
    for name, data in files.items():
        path = DOCS / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print("%8.1f KB  %s" % (len(data) / 1024.0, name))
    return 0


if __name__ == "__main__":
    sys.exit(main())

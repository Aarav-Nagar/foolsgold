"""The web page must run this package, not an old copy, and show the package's own numbers."""
import json
import re
import sys
from pathlib import Path

import pytest

from foolsgold.cli import main

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build_site  # noqa: E402
import site_search  # noqa: E402

DOCS = ROOT / "docs"


def test_browser_copy_of_the_package_is_current():
    for name, data in {**build_site.python_files(), **build_site.sample_csv()}.items():
        assert (DOCS / name).read_bytes().replace(b"\r\n", b"\n") == data, "run python tools/build_site.py: " + name


def test_worker_loads_every_file_it_needs():
    listed = re.findall(r"'([\w/]+\.py)'", (DOCS / "worker.js").read_text(encoding="utf-8"))
    assert sorted("py/" + f for f in listed) == sorted(build_site.python_files())


def test_first_market_is_the_one_the_command_line_shows(capsys):
    saved = json.loads((DOCS / "data/noise.json").read_text(encoding="utf-8"))["markets"][0]
    fresh = site_search.search(0)
    for key in ("sharpes", "luck", "growth"):
        assert fresh[key] == pytest.approx(saved[key])
    assert json.loads(json.dumps(fresh["tries"])) == saved["tries"] and fresh["best"] == saved["best"]
    main(["demo"])
    shown = capsys.readouterr().out
    r = saved["report"]
    assert "%.1f%%" % (100 * r["dsr"]) in shown and "%.2f" % r["sharpe"] in shown and "%.2f" % r["luck_threshold"] in shown


def test_saved_markets_are_honest():
    for name, planted in (("noise", False), ("planted", True)):
        markets = json.loads((DOCS / "data" / (name + ".json")).read_text(encoding="utf-8"))["markets"]
        assert [m["seed"] for m in markets] == list(range(12))
        for m in markets:
            assert m["planted"] is planted and len(m["sharpes"]) == (193 if planted else 192)
            assert m["sharpes"][m["best"]] == max(m["sharpes"])
            assert (m["report"]["verdict"] == "PASS") is planted


def test_quoted_evidence_matches_the_evidence_file():
    five, fresh = (json.loads((DOCS / "data/evidence.json").read_text(encoding="utf-8"))[k] for k in ("five_years", "fresh_years"))
    alone = "%d of %d" % (five["fooled_judging_it_alone"], five["searches"])
    counted = "%d of %d" % (five["fooled_counting_every_try"], five["searches"])
    page = (DOCS / "index.html").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert alone in page and alone in readme and counted in page and counted in readme
    assert "%d passed" % five["real_one_hidden_and_passed"] in page
    assert "%d of %d passed" % (five["real_one_hidden_and_passed"], five["searches"]) in readme
    assert "on %d random markets. In %d of them" % (fresh["searches"], fresh["looked_real"]) in page
    assert "scored %.2f on average, down from %.2f" % (fresh["sharpe_on_fresh_years"], fresh["sharpe_when_picked"]) in page


def test_quoted_near_copies():
    copies = json.loads((DOCS / "data/evidence.json").read_text(encoding="utf-8"))["near_copies"]
    assert "%d of 3,000 noise searches passed" % copies["passed"] in (ROOT / "README.md").read_text(encoding="utf-8")
    assert copies["searches"] == 3000


def test_sample_file_can_be_checked():
    result = site_search.check_csv((DOCS / "data/sample.csv").read_text(encoding="utf-8"))
    assert len(result["names"]) == 24 and "day" not in result["names"]

"""Automatic logging and the CSV check. A small stand-in plays backtesting.py, so the tests need no other packages."""
import subprocess
import sys
import types

import pytest

import foolsgold as fg
from foolsgold import autolog
from foolsgold.cli import main
from foolsgold.ledger import Ledger
from foolsgold.table import BadFile, read_table


class Curve:
    """Looks enough like a pandas Series of account values with plain row numbers."""
    index = range(3)

    def __init__(self, values):
        self.values = values

    def tolist(self):
        return list(self.values)


@pytest.fixture
def library(monkeypatch):
    module = types.ModuleType("backtesting")

    class Backtest:
        _strategy = type("SmaCross", (), {})

        def run(self, **params):
            step = params.get("fast", 1)
            curve = [100.0 + (i * step) % 7 for i in range(80)] if step else [100.0, 50.0] + [0.0] * 78
            return {"_equity_curve": {"Equity": Curve(curve)}}

        def optimize(self, fast):
            return [self.run(fast=f) for f in fast]

    module.Backtest = Backtest
    monkeypatch.setitem(sys.modules, "backtesting", module)
    return module


def test_watch_logs_every_try_inside_an_optimization(library, tmp_path):
    ledger = Ledger(tmp_path)
    fg.watch("momentum", ledger)
    fg.watch("momentum", ledger)                         # asking twice must not log twice
    library.Backtest().optimize(fast=[1, 2, 3])
    entries = ledger.entries("momentum")
    assert [e["params"] for e in entries] == [{"strategy": "SmaCross", "fast": f} for f in (1, 2, 3)]
    assert ledger.verify()[0]


def test_a_backtest_that_goes_broke_is_still_a_try(library, tmp_path):
    ledger = Ledger(tmp_path)
    fg.watch("momentum", ledger)
    library.Backtest().run(fast=0)
    assert ledger.load_returns(ledger.entries()[0])[:3] == [-0.5, -1.0, 0.0]


def test_a_logging_problem_does_not_stop_the_search(library, tmp_path, monkeypatch):
    fg.watch("momentum", Ledger(tmp_path))
    monkeypatch.setattr(autolog, "record", lambda *a, **k: 1 / 0)
    with pytest.warns(RuntimeWarning, match="could not log"):
        assert library.Backtest().run(fast=2)


SCRIPT = """import sys
from backtesting import Backtest
if __name__ == "__main__":
    Backtest().optimize(fast=[int(a) for a in sys.argv[1:]])
    print("argv", sys.argv[1:])
"""


def test_run_counts_a_script_that_never_mentions_foolsgold(library, tmp_path, capsys):
    script = tmp_path / "search.py"
    script.write_text(SCRIPT)
    before = sys.argv[:]
    assert main(["run", "--dir", str(tmp_path / "log"), str(script), "1", "2", "3", "4"]) == 0
    out = capsys.readouterr().out
    assert "argv ['1', '2', '3', '4']" in out
    assert "logged 4 backtests" in out and 'study "search"' in out
    assert sys.argv == before
    assert main(["run", "--strict", "--dir", str(tmp_path / "log"), str(script), "5"]) == 1


def test_run_explains_what_went_wrong(library, tmp_path, capsys, monkeypatch):
    quiet = tmp_path / "quiet.py"
    quiet.write_text("print('hello')")
    assert main(["run", "--dir", str(tmp_path / "log"), str(quiet)]) == 1
    assert "nothing to judge" in capsys.readouterr().err
    assert main(["run", "missing.py"]) == 2
    leaves = tmp_path / "leaves.py"
    leaves.write_text("raise SystemExit(7)")
    assert main(["run", "--dir", str(tmp_path / "log"), str(leaves)]) == 7
    monkeypatch.setitem(sys.modules, "backtesting", None)
    capsys.readouterr()
    assert main(["run", "--dir", str(tmp_path / "log"), str(quiet)]) == 2
    assert "not installed" in capsys.readouterr().err


REAL = """from backtesting import Backtest, Strategy
from backtesting.test import GOOG

class Hold(Strategy):
    size = 0.5
    def init(self):
        pass
    def next(self):
        if not self.position:
            self.buy(size=self.size)

if __name__ == "__main__":
    Backtest(GOOG.iloc[:300], Hold, cash=100000, finalize_trades=True).optimize(size=[0.25, 0.5, 0.75])
"""


@pytest.mark.filterwarnings("ignore")
def test_the_real_library_if_it_is_here(tmp_path):
    # A script in its own process: on Linux, optimize() hands its tries to forked workers.
    pytest.importorskip("backtesting")
    script = tmp_path / "hold.py"
    script.write_text(REAL)
    done = subprocess.run([sys.executable, "-W", "ignore", "-m", "foolsgold", "run", "--dir", str(tmp_path / "log"),
                           str(script)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    ledger = Ledger(tmp_path / "log")
    entries = ledger.entries("hold")
    assert {e["params"]["size"] for e in entries} == {0.25, 0.5, 0.75}
    assert all(e["ppy"] == 252 and e["n"] == 299 for e in entries)
    assert ledger.verify()[0]


# ---- files ----------------------------------------------------------------

def rows(first, value, n=80):
    return "\n".join(["%s,a,b" % first] + [value(i) for i in range(n)])


@pytest.mark.parametrize("text", [
    rows("day", lambda i: "%d,%.4f,%.4f" % (i + 1, (i % 5 - 2) / 100, (i % 3 - 1) / 100)),
    rows("date", lambda i: "2026-01-%02d,%.2f%%,%.2f%%" % (i % 28 + 1, i % 5 - 2, i % 3 - 1)),
    rows("", lambda i: "%d,%.4f,%.4f" % (20260101 + i * 3, (i % 5 - 2) / 100, (i % 3 - 1) / 100)),
    rows("date", lambda i: "x;%.4f;%.4f" % ((i % 5 - 2) / 100, (i % 3 - 1) / 100)).replace("date,a,b", "date;a;b"),
])
def test_dates_and_row_numbers_are_not_strategies(text):
    columns = read_table("\ufeff" + text)
    assert [name for name, _ in columns] == ["a", "b"]
    assert columns[0][1][:3] == [-0.02, -0.01, 0.0]


@pytest.mark.parametrize("text, kind, words", [
    ("", "returns", "empty"),
    ("a\n0.01\n", "returns", "at least 60"),
    ("a\n" + "\n".join(["0.01"] * 70 + ["oops"]), "returns", "oops"),
    ("a\n" + "\n".join(["101.5"] * 70), "returns", "daily return of 1%"),
    ("a\n" + "\n".join(["10"] * 70 + ["0"]), "equity", "above zero"),
    ("a,b\n" + "\n".join(["0.01,0.02"] * 70 + ["0.01"]), "returns", "first row has 2"),
])
def test_bad_files_say_what_to_change(text, kind, words):
    with pytest.raises(BadFile, match=words):
        read_table(text, kind)


def test_check_command(tmp_path, capsys):
    f = tmp_path / "mine.csv"
    f.write_text(rows("day", lambda i: "%d,%.4f,%.4f" % (i + 1, (i % 5 - 2) / 100, (i % 3 - 1) / 100)))
    assert main(["check", str(f)]) == 0
    assert "Trials recorded           2" in capsys.readouterr().out
    assert main(["check", str(f), "--strict"]) == 1
    assert main(["check", str(tmp_path / "none.csv")]) == 2
    f.write_text("a\nhello\n")
    assert main(["check", str(f)]) == 2
    assert "at least 60" in capsys.readouterr().err

"""Automatic logging and the CSV check. A small stand-in plays backtesting.py, so the tests need no other packages."""
import subprocess
import sys
import types
from datetime import date, timedelta

import pytest

import foolsgold as fg
from foolsgold import autolog
from foolsgold.cli import main
from foolsgold.ledger import Ledger
from foolsgold.table import BadFile, check_table, read_table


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


@pytest.mark.parametrize("pool", ["", "    import backtesting, multiprocessing\n    backtesting.Pool = multiprocessing.Pool\n"])
def test_the_real_library_if_it_is_here(tmp_path, pool):
    # A script in its own process: on Linux, optimize() hands its tries to forked workers.
    # With a pool of new processes, which backtesting.py suggests on Windows, only 1 of 90 used to be seen.
    pytest.importorskip("backtesting")
    script = tmp_path / "hold.py"
    script.write_text(REAL.replace('"__main__":\n', '"__main__":\n' + pool))
    done = subprocess.run([sys.executable, "-W", "ignore", "-m", "foolsgold", "run", "--dir", str(tmp_path / "log"),
                           str(script)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    ledger = Ledger(tmp_path / "log")
    entries = ledger.entries("hold")
    assert {e["params"]["size"] for e in entries} == {0.25, 0.5, 0.75}
    assert all(e["ppy"] == 252 and e["n"] == 299 for e in entries)
    assert ledger.verify()[0]


MANY = """from backtesting.lib import MultiBacktest
from backtesting.test import GOOG
from hold import Hold
if __name__ == "__main__":
    print(MultiBacktest([GOOG.iloc[:300], GOOG.iloc[300:600]], Hold, cash=100000, finalize_trades=True).run().shape)
"""


def test_several_shares_at_once(tmp_path):
    pytest.importorskip("backtesting")
    (tmp_path / "hold.py").write_text(REAL)
    (tmp_path / "main.py").write_text(MANY)
    done = subprocess.run([sys.executable, "-W", "ignore", "-m", "foolsgold", "run", "--dir", str(tmp_path / "log"),
                           str(tmp_path / "main.py")], capture_output=True, text=True)
    assert "logged 2 backtests" in done.stdout, done.stderr
    assert Ledger(tmp_path / "log").studies() == [tmp_path.name + "/main"]


def test_tries_made_before_a_script_breaks_are_judged(library, tmp_path, capsys):
    script = tmp_path / "breaks.py"
    script.write_text(SCRIPT + "    import foolsgold\n    foolsgold.watch('elsewhere')\n    Backtest().run(fast=9)\n    1 / 0\n")
    assert main(["run", "--dir", str(tmp_path / "log"), str(script), "1", "2"]) == 1
    shown = capsys.readouterr()
    assert "logged 3 backtests" in shown.out and "ZeroDivisionError" in shown.err


def test_tries_that_could_not_be_logged_are_reported(library, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(autolog, "record", lambda *a, **k: 1 / 0)
    script = tmp_path / "search.py"
    script.write_text(SCRIPT)
    with pytest.warns(RuntimeWarning):
        assert main(["run", "--dir", str(tmp_path / "log"), str(script), "1", "2"]) == 1
    assert "2 backtests could not be logged" in capsys.readouterr().err


def test_a_message_given_to_exit_is_shown(library, tmp_path, capsys):
    script = tmp_path / "stops.py"
    script.write_text("raise SystemExit('no data file')")
    assert main(["run", "--dir", str(tmp_path / "log"), str(script)]) == 1
    assert "no data file" in capsys.readouterr().err


# ---- files ----------------------------------------------------------------

def rows(first, value, n=80):
    return "\n".join(["%s,a,b" % first] + [value(i) for i in range(n)])


@pytest.mark.parametrize("text", [
    rows("day", lambda i: "%d,%.4f,%.4f" % (i + 1, (i % 5 - 2) / 100, (i % 3 - 1) / 100)),
    rows("date", lambda i: "%s,%.2f%%,%.2f%%" % (date(2026, 1, 1) + timedelta(days=i), i % 5 - 2, i % 3 - 1)),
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


def test_account_values_are_not_taken_for_returns():
    # The usual pandas (1 + r).cumprod(). Read as returns, six losers scored 277 and passed.
    value, lines = 1.0, ["losing"]
    for i in range(300):
        value *= 1 + ((i * 7) % 11 - 5.2) / 1000
        lines.append("%.4f" % value)
    with pytest.raises(BadFile, match="prices or account values"):
        read_table("\n".join(lines))
    assert len(read_table("\n".join(lines), "equity")) == 1


def test_newest_day_first_is_turned_round():
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(90)]
    for form in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y%m%d", "%d-%b-%Y"):
        up = ["%s,%d,%d" % (d.strftime(form), 100 + i, 300 - i) for i, d in enumerate(days)]
        assert read_table("\n".join(["date,a,b"] + up[::-1]), "equity") == read_table("\n".join(["date,a,b"] + up), "equity")


def test_one_row_per_share_and_day_is_explained():
    text = "\n".join(["date,r"] + ["2026-01-%02d,0.01" % (i // 5 + 1) for i in range(100)])
    with pytest.raises(BadFile, match="same date"):
        read_table(text)


def test_titles_totals_and_european_numbers():
    text = "\n".join(["My results"] + ["date;a;b"] + ["%02d.01.2026;%s;%s" % (i % 28 + 1, "0,01", "-0,02") for i in range(28)]
                     + ["%02d.02.2026;%s;%s" % (i % 28 + 1, "0,01", "-0,02") for i in range(28)]
                     + ["%02d.03.2026;%s;%s" % (i + 1, "0,01", "-0,02") for i in range(28)] + ["Total;0,84;-1,68"])
    assert [(n, len(v), v[0]) for n, v in read_table(text)] == [("a", 84, 0.01), ("b", 84, -0.02)]


def test_files_saved_by_excel_as_unicode(tmp_path, capsys):
    f = tmp_path / "excel.csv"
    f.write_bytes(rows("day", lambda i: "%d,%.4f,%.4f" % (i + 1, (i % 5 - 2) / 100, (i % 3 - 1) / 100)).encode("utf-16"))
    assert main(["check", str(f)]) == 0
    assert "Trials recorded           2" in capsys.readouterr().out


def cells(i):
    return "%.4f,%.4f" % ((i % 5 - 2) / 100, (i % 3 - 1) / 100)


def test_number_headings_clocks_and_trailing_commas():
    pandas = "\n".join([",5,10"] + ["%d,%s" % (i, cells(i)) for i in range(80)])
    assert [(n, len(v)) for n, v in read_table(pandas)] == [("5", 80), ("10", 80)]
    clock = "\n".join(["open_time,a,b"] + ["%d,%d,%d" % (1700000000000 + i * 86400000, 100 + i % 5, 90 + i % 3) for i in range(80)])
    assert [n for n, _ in read_table(clock, "equity")] == ["a", "b"]
    commas = "\n".join(["day,a,b,"] + ["%d,%s," % (i, cells(i)) for i in range(80)])
    assert [n for n, _ in read_table(commas)] == ["a", "b"]
    tabs = "\n".join(["\ta\tb"] + ["%d\t%s" % (i, cells(i).replace(",", "\t")) for i in range(80)])
    assert [n for n, _ in read_table(tabs)] == ["a", "b"]


def test_days_with_a_missing_number_are_left_out_for_everyone():
    lines = ["day,a,b"] + ["%d,%s" % (i, cells(i)) for i in range(80)]
    lines[11], lines[31] = "10,,0.01", "30,0.01,"
    report, used, dropped = check_table("\n".join(lines))
    assert dropped == 2 and report.observations == 78 and len(used) == 2


def test_the_prices_of_one_share_are_not_five_strategies():
    text = "\n".join(["Date,Open,High,Low,Close,Volume"] + ["%s,10,11,9,10.5,%d" % (date(2026, 1, 1) + timedelta(days=i), 1000 + i) for i in range(80)])
    with pytest.raises(BadFile, match="one share"):
        read_table(text, "equity")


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

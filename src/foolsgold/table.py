"""Judge a CSV file that has one row per day and one column per strategy."""
from __future__ import annotations

import csv
import io
import math
import tempfile
from typing import Any, Dict, List, Optional, Tuple

from .api import record
from .ledger import Ledger
from .reporting import StudyReport, build


class BadFile(ValueError):
    """The visitor's file cannot be read. The message says what to change."""


def _number(cell: str) -> Optional[float]:
    text = cell.strip().replace(",", "").replace("$", "")
    percent = text.endswith("%")
    if text.lower() in ("", "nan", "na", "n/a", "null", "none"):
        return None
    try:
        value = float(text[:-1] if percent else text)
    except ValueError:
        return math.nan
    return value / 100.0 if percent else value


def _counts_up(cells: List[Optional[float]], name: str, kind: str) -> bool:
    """True when a first column only numbers the rows. An account value that rises by whole dollars is kept."""
    if any(v is None or v != int(v) for v in cells) or any(b <= a for a, b in zip(cells, cells[1:])):
        return False
    steady = all(b - a == 1 for a, b in zip(cells, cells[1:]))
    return kind == "returns" or steady or name.lower() in ("", "day", "date", "time", "timestamp", "index")


def read_table(text: str, kind: str = "returns") -> List[Tuple[str, List[float]]]:
    """Read a file with one row per day and one column per strategy."""
    lines = text.lstrip("\ufeff").strip()
    if not lines:
        raise BadFile("This file is empty.")
    first = lines.splitlines()[0]
    delimiter = max(",;\t", key=first.count)
    rows = [r for r in csv.reader(io.StringIO(lines), delimiter=delimiter) if any(c.strip() for c in r)]
    width = len(rows[0])
    values = [_number(c) for c in rows[0]]
    header = any(v is not None and math.isnan(v) for v in values)
    names = [c.strip() for c in rows[0]] if header else ["column %d" % (i + 1) for i in range(width)]
    body = rows[1:] if header else rows
    if len(body) < 60:
        raise BadFile("This file has %d %s of numbers. Use at least 60, one for each day." % (
            len(body), "row" if len(body) == 1 else "rows"))
    for i, row in enumerate(body):
        if len(row) != width:
            raise BadFile("Row %d has %d cells, but the first row has %d." % (i + 1 + header, len(row), width))
    columns = []
    for c in range(width):
        cells = [_number(row[c]) for row in body]
        words = [i for i, v in enumerate(cells) if v is not None and math.isnan(v)]
        if c == 0 and len(words) > len(cells) / 2:
            continue                                     # a column of dates
        if c == 0 and width > 1 and not words and _counts_up(cells, names[c], kind):
            continue                                     # row numbers, or dates such as 20260102
        if words:
            raise BadFile('Row %d of "%s" says "%s", which is not a number.' % (
                words[0] + 1 + header, names[c] or "column %d" % (c + 1), body[words[0]][c].strip()[:24]))
        numbers = [v for v in cells if v is not None]
        if len(numbers) < 60:
            raise BadFile('"%s" has only %d numbers in it. Use at least 60.' % (names[c], len(numbers)))
        columns.append((names[c] or "column %d" % (c + 1), numbers))
    if not columns:
        raise BadFile("There are no columns of numbers in this file.")
    if len(columns) > 1000:
        raise BadFile("This file has %d strategies. This page handles up to 1,000." % len(columns))
    if kind == "returns":
        for name, numbers in columns:
            big = max(numbers, key=abs)
            if min(numbers) < -1.0 or big > 3.0:
                raise BadFile('"%s" contains %g. A daily return of 1%% should be written 0.01 or 1%%. '
                              "If these are prices or account values, choose that option." % (name, big))
    else:
        for name, numbers in columns:
            if min(numbers) <= 0:
                raise BadFile('"%s" contains %g. Prices and account values must be above zero.' % (name, min(numbers)))
    return columns


def check_table(text: str, kind: str = "returns", per_year: float = 252.0,
                title: str = "your file") -> Tuple[StudyReport, List[Tuple[str, Dict[str, Any]]]]:
    """The verdict on a file, and each different column with its ledger entry."""
    columns = read_table(text, kind)
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(tmp)
        entries = [record(study=title, name=name, periods_per_year=per_year, ledger=ledger,
                          **{"returns" if kind == "returns" else "equity": numbers}) for name, numbers in columns]
        report = build(title, ledger)
    return report, [(name, e) for (name, _), e in zip(columns, entries) if not e["dup"]]

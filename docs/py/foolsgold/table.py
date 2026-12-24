"""Judge a CSV file that has one row per day and one column per strategy."""
from __future__ import annotations

import csv
import io
import math
import tempfile
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from .api import record
from .ledger import Ledger
from .reporting import StudyReport, build


class BadFile(ValueError):
    """The visitor's file cannot be read. The message says what to change."""


def decode(data: bytes) -> str:
    """Text from a file saved by Excel, a notebook or a plain editor."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _number(cell: str, comma: bool = False) -> Optional[float]:
    text = cell.strip().replace("$", "").replace("\u2212", "-")
    text = text.replace(".", "").replace(",", ".") if comma else text.replace(",", "")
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


_DATES = ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%m/%d/%Y", "%d/%m/%Y", "%d.%m.%Y", "%m/%d/%y", "%d-%b-%Y", "%b %d, %Y")


def _dates(cells: List[str]) -> Optional[List[datetime]]:
    """The first column as dates, in the one format that fits every row."""
    cells = [c.strip() for c in cells]
    try:
        return [datetime.fromisoformat(c.replace("Z", "").replace("T", " ")).replace(tzinfo=None) for c in cells]
    except ValueError:
        pass
    for form in _DATES:
        try:
            return [datetime.strptime(c, form) for c in cells]
        except ValueError:
            continue
    return None


def _oldest_first(body: List[List[str]]) -> List[List[str]]:
    """Many sites list the newest day first. Judged that way round, a loser looks like a winner."""
    days = _dates([row[0] for row in body]) or []
    if len(set(days)) < len(days) * 0.9:
        raise BadFile("Many rows have the same date. Use one row for each day and one column for each strategy.")
    return [row for _, row in sorted(zip(days, body), key=lambda pair: pair[0])]


def _check_returns(name: str, numbers: List[float]) -> None:
    big, middle = max(numbers, key=abs), sorted(abs(v) for v in numbers)[len(numbers) // 2]
    if min(numbers) < -1.0 or big > 3.0:
        raise BadFile('"%s" contains %g. A daily return of 1%% should be written 0.01 or 1%%. '
                      "If these are prices or account values, choose that option." % (name, big))
    # An account curve such as 1.00, 1.01, 0.99 would otherwise look like a gain of 100% every day.
    if middle > 0.2 or (middle > 0.05 and min(numbers) >= 0):
        raise BadFile('A typical number in "%s" is %g, which would be a move of %.0f%% in one day. '
                      "These look like prices or account values, so choose that option. "
                      "If they are percentages, write 1%% or 0.01 instead of 1." % (name, middle, 100 * middle))


def read_table(text: str, kind: str = "returns") -> List[Tuple[str, List[float]]]:
    """Read a file with one row per day and one column per strategy."""
    lines = text.lstrip("\ufeff").strip()
    if not lines:
        raise BadFile("This file is empty.")
    some = lines.splitlines()[:200]
    # A comma can also be a decimal point, so the other two are tried first.
    delimiter = next((d for d in "\t;" if sum(d in line for line in some) > len(some) / 2), ",")
    rows = [r for r in csv.reader(io.StringIO(lines), delimiter=delimiter) if any(c.strip() for c in r)]
    sizes = [len(r) for r in rows]
    width = max(set(sizes), key=sizes.count)
    while len(rows) > 60 and len(rows[0]) != width:
        rows.pop(0)                                      # a title above the table
    # In much of Europe 1,5 means one and a half, and columns are split by semicolons.
    cells_in_use = [c for r in rows[1:200] for c in r[-(width - 1 or 1):]]
    comma = delimiter != "," and any("," in c for c in cells_in_use) and not any(
        "." in c and (c.rfind(".") > c.rfind(",")) for c in cells_in_use)
    values = [_number(c, comma) for c in rows[0]]
    header = any(v is not None and math.isnan(v) for v in values)
    names = [c.strip() for c in rows[0]] if header else ["column %d" % (i + 1) for i in range(width)]
    body = rows[1:] if header else rows
    if len(body) > 1 and body[-1][0].strip().lower().rstrip(":") in ("total", "sum", "average", "mean", "return"):
        body.pop()                                       # a summary row is not a day
    if len(body) < 60:
        raise BadFile("This file has %d %s of numbers. Use at least 60, one for each day." % (
            len(body), "row" if len(body) == 1 else "rows"))
    for i, row in enumerate(body):
        if len(row) != width:
            raise BadFile("Row %d has %d cells, but the first row has %d." % (i + 1 + header, len(row), width))
    dated = width > 1 and _dates([row[0] for row in body]) is not None
    if dated:
        body = _oldest_first(body)
    columns = []
    for c in range(int(dated), width):
        cells = [_number(row[c], comma) for row in body]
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
            _check_returns(name, numbers)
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

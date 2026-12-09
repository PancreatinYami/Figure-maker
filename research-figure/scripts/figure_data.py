"""Read explicitly selected tables, preserving Excel coordinates and source order."""

import csv
import math
from dataclasses import dataclass, replace
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils.cell import get_column_letter, range_boundaries


@dataclass
class Table:
    headers: tuple
    rows: list
    first_row: int
    first_column: int
    source: str
    excel: bool = False
    row_numbers: tuple = ()

    def column_index(self, name):
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{self.source}: specify a column header or Excel column letter")
        if self.excel and name.startswith("@"):
            physical = [f"@{get_column_letter(self.first_column + i)}"
                        for i in range(len(self.headers))]
            if name.upper() in physical:
                return physical.index(name.upper())
        matches = [i for i, header in enumerate(self.headers) if header == name]
        if len(matches) != 1:
            detail = "is ambiguous" if matches else "was not found"
            raise ValueError(f"{self.source}: column {name!r} {detail}")
        return matches[0]

    def column(self, name):
        index = self.column_index(name)
        return [row[index] for row in self.rows]

    def numbers(self, name, allow_missing=False):
        values = []
        rows = self.row_numbers or range(self.first_row, self.first_row + len(self.rows))
        for row, value in zip(rows, self.column(name)):
            location = f"{self.source}, row {row}, column {name}"
            if blank(value) and allow_missing:
                values.append(None)
                continue
            try:
                value = float(value) if not isinstance(value, bool) else math.nan
            except (TypeError, ValueError):
                value = math.nan
            if not math.isfinite(value):
                raise ValueError(f"{location}: expected a finite number")
            values.append(value)
        return values

    def labels(self, name, allow_missing=False):
        values = self.column(name)
        if not allow_missing and any(blank(value) for value in values):
            raise ValueError(f"{self.source}: blank label in {name!r}")
        return [None if blank(value) else str(value).strip() for value in values]

    def select(self, where):
        columns = [(self.column_index(name), str(value).strip()) for name, value in where.items()]
        rows = self.row_numbers or range(self.first_row, self.first_row + len(self.rows))
        selected = [(row, values) for row, values in zip(rows, self.rows)
                    if all(not blank(values[index]) and str(values[index]).strip() == match
                           for index, match in columns)]
        if not selected:
            raise ValueError(f"{self.source}: no rows match {where}")
        row_numbers, values = zip(*selected)
        description = ", ".join(f"{name}={value!r}" for name, value in where.items())
        return replace(self, rows=list(values), row_numbers=row_numbers,
                       source=f"{self.source} where {description}")


def blank(value):
    return value is None or isinstance(value, str) and not value.strip()


def read_table(source, base):
    path = (base / source["file"]).resolve()
    header = source.get("header", True)
    excel = path.suffix.lower() in (".xlsx", ".xlsm")
    first_row, first_column = 1, 1
    if excel:
        first_column, first_row, last_column, last_row = range_boundaries(source["range"])
        if None in (first_column, first_row, last_column, last_row):
            raise ValueError("Specify a finite Excel rectangle such as R15:T21")
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = book[source["sheet"]]
            rows = list(sheet.iter_rows(min_row=first_row, max_row=last_row,
                                        min_col=first_column, max_col=last_column,
                                        values_only=True))
        finally:
            book.close()
        label = f"{path.name} / {source['sheet']}!{source['range']}"
    elif path.suffix.lower() == ".csv":
        with path.open(newline="", encoding=source.get("encoding", "utf-8-sig")) as handle:
            rows = list(csv.reader(handle, delimiter=source.get("delimiter", ",")))
        label = path.name
    else:
        raise ValueError(f"{path.name}: expected CSV or Excel (.xlsx or .xlsm)")
    if not rows:
        raise ValueError(f"{label}: expected data rows")
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise ValueError(f"{label}: inconsistent row lengths in the selected table")
    if source.get("transpose"):
        rows = list(zip(*rows))
        first_row, first_column, excel = 1, 1, False
        label += " (transposed)"
    if not rows or header and len(rows) < 2:
        raise ValueError(f"{label}: expected data rows")
    width = len(rows[0])
    headers = (tuple(None if blank(value) else str(value).strip() for value in rows[0])
               if header else tuple(str(i) for i in range(1, width + 1)))
    table = Table(headers, rows[int(header):], first_row + int(header), first_column, label, excel)
    return table.select(source["where"]) if source.get("where") else table

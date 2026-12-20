from __future__ import annotations

import typing

import openpyxl.styles
import openpyxl.workbook
import openpyxl.worksheet.worksheet

from conflowgen.cli.spreadsheet.constants import DEFAULT_ROW_OFFSET_OF_TABLE


def create_sheet(
    workbook: openpyxl.workbook.Workbook,
    title: str,
    index: int | None = None,
    last_column: str = "C",
) -> openpyxl.worksheet.worksheet.Worksheet:
    sheet = workbook.create_sheet(title, index)
    sheet["B2"] = title
    sheet["B2"].font = openpyxl.styles.Font(bold=True)
    sheet["B2"].alignment = openpyxl.styles.Alignment(horizontal="center")
    sheet.merge_cells(f"B2:{last_column}2")
    return sheet


def write_table(
    sheet: openpyxl.worksheet.worksheet.Worksheet,
    headers: list[str],
    rows: typing.Iterable[typing.Sequence[typing.Any]],
) -> None:
    for column_index, header in enumerate(headers, start=2):
        sheet.cell(
            row=DEFAULT_ROW_OFFSET_OF_TABLE - 1,
            column=column_index,
            value=header,
        )
    for row_index, row in enumerate(rows, start=DEFAULT_ROW_OFFSET_OF_TABLE):
        for column_index, value in enumerate(row, start=2):
            sheet.cell(row=row_index, column=column_index, value=value)


def read_table_rows(
    sheet: openpyxl.worksheet.worksheet.Worksheet, column_count: int
) -> typing.Iterator[tuple[typing.Any, ...]]:
    for row in sheet.iter_rows(
        min_row=DEFAULT_ROW_OFFSET_OF_TABLE,
        min_col=2,
        max_col=column_count + 1,
        values_only=True,
    ):
        if any(value is not None for value in row):
            yield row

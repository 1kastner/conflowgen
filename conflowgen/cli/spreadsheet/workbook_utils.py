from __future__ import annotations

import typing

import openpyxl.styles
import openpyxl.utils
import openpyxl.workbook
import openpyxl.worksheet.worksheet
from openpyxl.formatting.rule import FormulaRule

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
        column_index_cell = sheet.cell(
            row=DEFAULT_ROW_OFFSET_OF_TABLE,
            column=column_index,
            value=header,
        )
        column_index_cell.font = openpyxl.styles.Font(bold=True)

    percentage_columns = {
        column_index
        for column_index, header in enumerate(headers, start=2)
        if header.lower().endswith(("fraction", "percentage"))
    }
    for row_index, row in enumerate(rows, start=DEFAULT_ROW_OFFSET_OF_TABLE + 1):
        for column_index, value in enumerate(row, start=2):
            value_cell = sheet.cell(row=row_index, column=column_index, value=value)
            value_cell.protection = openpyxl.styles.Protection(locked=False)
            if column_index in percentage_columns:
                value_cell.number_format = "0.0%"

    configure_editable_columns(sheet, 2, len(headers) + 1)


def configure_editable_columns(
    sheet: openpyxl.worksheet.worksheet.Worksheet,
    first_column: int,
    last_column: int,
    first_row: int = DEFAULT_ROW_OFFSET_OF_TABLE,
) -> None:
    for column_index in range(first_column, last_column + 1):
        column_letter = openpyxl.utils.get_column_letter(column_index)
        sheet.column_dimensions[
            column_letter
        ].protection = openpyxl.styles.Protection(locked=False)
        for row_index in range(1, first_row):
            sheet.cell(row=row_index, column=column_index).protection = (
                openpyxl.styles.Protection(locked=True)
            )


def protect_workbook(workbook: openpyxl.workbook.Workbook) -> None:
    workbook.security.lockStructure = True
    for sheet in workbook.worksheets:
        sheet.protection.sheet = True
        sheet.protection.selectLockedCells = False
        sheet.protection.selectUnlockedCells = False
        sheet.protection.insertRows = False
        if sheet.sheet_state == "visible":
            sheet.conditional_formatting.add(
                "A1:XFD1048576",
                FormulaRule(
                    formula=['CELL("protect",A1)=1'],
                    fill=openpyxl.styles.PatternFill(
                        fill_type="solid", fgColor="FFE7E6E6"
                    ),
                ),
            )


def read_table_rows(
    sheet: openpyxl.worksheet.worksheet.Worksheet, column_count: int
) -> typing.Iterator[tuple[typing.Any, ...]]:
    for row in sheet.iter_rows(
        min_row=DEFAULT_ROW_OFFSET_OF_TABLE + 1,
        min_col=2,
        max_col=column_count + 1,
        values_only=True,
    ):
        if row[0] is None:
            print(f"Skipping row in table {sheet.title} with empty first column: {row}")
            continue
        if any(value is not None for value in row):  # Skip rows where all values except the first column are None
            yield row

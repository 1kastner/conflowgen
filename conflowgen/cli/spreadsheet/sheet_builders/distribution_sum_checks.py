from __future__ import annotations

import colorsys
import itertools

import openpyxl.styles
import openpyxl.utils
import openpyxl.workbook
import openpyxl.worksheet.worksheet
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.utils.cell import coordinate_from_string

from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    DEFAULT_ROW_OFFSET_OF_TABLE,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations.common import (
    unique_column_values,
)

SUM_CHECK_FIRST_ROW = 30
SUM_CHECK_HEADER_ROW = SUM_CHECK_FIRST_ROW - 1
MINIMUM_SUM = 0.95
MAXIMUM_SUM = 1.05
WARNING_FONT = openpyxl.styles.Font(color="FF9C0006", bold=True)
LAST_EXCEL_ROW = 1048576


def _check_fill(index: int) -> openpyxl.styles.PatternFill:
    hue = (index * 0.618033988749895) % 1
    rgb = colorsys.hsv_to_rgb(hue, 0.35, 0.95)
    color = "FF" + "".join(f"{round(channel * 255):02X}" for channel in rgb)
    return openpyxl.styles.PatternFill(fill_type="solid", fgColor=color)


def _visualization_column(
    sheet: openpyxl.worksheet.worksheet.Worksheet,
) -> int:
    if sheet.title == MODE_OF_TRANSPORT_DISTRIBUTION_SHEET:
        return 6
    anchor = sheet._charts[0].anchor  # pylint: disable=protected-access
    if isinstance(anchor, str):
        column_letter, _row = coordinate_from_string(anchor)
        return openpyxl.utils.column_index_from_string(column_letter)
    return anchor._from.col + 1


def _add_sum_check(
    sheet: openpyxl.worksheet.worksheet.Worksheet,
    row: int,
    sum_column: int,
    group: str | None,
    group_column: int | None,
    fraction_column: int,
    color_index: int,
) -> None:
    label_cell = sheet.cell(
        row=row, column=sum_column - 1, value="All entries" if group is None else group
    )
    sum_cell = sheet.cell(row=row, column=sum_column)
    fraction_column_letter = openpyxl.utils.get_column_letter(fraction_column)
    if group_column is None:
        sum_cell.value = f"=SUM(${fraction_column_letter}:${fraction_column_letter})"
    else:
        group_column_letter = openpyxl.utils.get_column_letter(group_column)
        sum_cell.value = (
            f"=SUMIF(${group_column_letter}:${group_column_letter},"
            f"{label_cell.coordinate},${fraction_column_letter}:${fraction_column_letter})"
        )
    sum_cell.number_format = "0.0%"
    sum_reference = sum_cell.coordinate
    sheet.conditional_formatting.add(
        sum_reference,
        CellIsRule(operator="lessThan", formula=[str(MINIMUM_SUM)], font=WARNING_FONT),
    )
    sheet.conditional_formatting.add(
        sum_reference,
        CellIsRule(operator="greaterThan", formula=[str(MAXIMUM_SUM)], font=WARNING_FONT),
    )
    warning_cell = sheet.cell(row=row, column=sum_column + 1)
    warning_cell.value = (
        f'=IF({sum_reference}<{MINIMUM_SUM},'
        '"Please increase the percentages in the input area",'
        f'IF({sum_reference}>{MAXIMUM_SUM},'
        '"Please decrease the percentages in the input area",""))'
    )
    check_fill = _check_fill(color_index)
    absolute_sum = f"${sum_cell.column_letter}${row}"
    sheet.conditional_formatting.add(
        f"{label_cell.coordinate}:{sum_reference}",
        FormulaRule(formula=[f"_xlfn.ISFORMULA({absolute_sum})"], fill=check_fill),
    )
    input_columns = [fraction_column]
    if group_column is not None:
        input_columns.insert(0, group_column)
    for column in input_columns:
        letter = openpyxl.utils.get_column_letter(column)
        first_row = DEFAULT_ROW_OFFSET_OF_TABLE + 1
        first_input = f"{letter}{first_row}"
        condition = f"_xlfn.ISFORMULA({absolute_sum}),NOT(ISBLANK({first_input}))"
        if group_column is not None:
            group_letter = openpyxl.utils.get_column_letter(group_column)
            condition += f",${group_letter}{first_row}=${label_cell.column_letter}${row}"
        sheet.conditional_formatting.add(
            f"{first_input}:{letter}{LAST_EXCEL_ROW}",
            FormulaRule(formula=[f"AND({condition})"], fill=check_fill),
        )
    sheet.conditional_formatting.add(
        warning_cell.coordinate,
        FormulaRule(
            formula=[f"_xlfn.ISFORMULA({warning_cell.coordinate})"],
            fill=_check_fill(color_index + 1),
        ),
    )


def add_distribution_sum_checks(workbook: openpyxl.workbook.Workbook) -> None:
    color_indices = itertools.count(step=2)
    sheet_configurations = (
        (CONTAINER_LENGTH_DISTRIBUTION_SHEET, None, 3),
        (CONTAINER_WEIGHT_DISTRIBUTION_SHEET, 2, 4),
        (STORAGE_REQUIREMENT_DISTRIBUTION_SHEET, 2, 4),
        (MODE_OF_TRANSPORT_DISTRIBUTION_SHEET, 2, 4),
        (TRUCK_ARRIVAL_DISTRIBUTION_SHEET, None, 3),
    )
    for sheet_name, group_column, fraction_column in sheet_configurations:
        sheet = workbook[sheet_name]
        sum_column = _visualization_column(sheet) + 1
        sheet.cell(
            row=SUM_CHECK_HEADER_ROW, column=sum_column - 1, value="Distribution group"
        ).font = openpyxl.styles.Font(bold=True)
        sheet.cell(
            row=SUM_CHECK_HEADER_ROW, column=sum_column, value="Sum of percentages"
        ).font = openpyxl.styles.Font(bold=True)
        groups = (
            [None]
            if group_column is None
            else unique_column_values(sheet, group_column)
        )
        for row, group in enumerate(groups, start=SUM_CHECK_FIRST_ROW):
            _add_sum_check(
                sheet, row, sum_column, group, group_column, fraction_column,
                next(color_indices),
            )

from __future__ import annotations

import typing

import openpyxl.styles
import openpyxl.workbook
import openpyxl.worksheet.worksheet
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    DEFAULT_ROW_OFFSET_OF_TABLE,
)
from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations.common import (
    CHART_DATA_SHEET,
    add_chart_next_to_data,
    configure_scatter_series,
    quoted_sheet_name,
    set_axis_title_spacing,
    set_chart_title_spacing,
    unique_column_values,
)

DWELL_VISUALIZATION_MAXIMUM_DAYS = 14
DWELL_VISUALIZATION_MAXIMUM_HOURS = 24 * DWELL_VISUALIZATION_MAXIMUM_DAYS
DWELL_SAMPLE_INTERVAL_HOURS = 1
DWELL_SAMPLE_COUNT = (
    DWELL_VISUALIZATION_MAXIMUM_HOURS // DWELL_SAMPLE_INTERVAL_HOURS + 1
)


def add_list_validation(
    sheet: openpyxl.worksheet.worksheet.Worksheet,
    cell_reference: str,
    values: list[typing.Any],
) -> None:
    validation = DataValidation(
        type="list",
        formula1='"' + ",".join(str(value) for value in values) + '"',
        allow_blank=False,
    )
    validation.error = "Select a value from the list."
    validation.errorTitle = "Invalid selection"
    sheet.add_data_validation(validation)
    validation.add(sheet[cell_reference])


def write_dwell_lookup(
    source_sheet: openpyxl.worksheet.worksheet.Worksheet,
    helper_sheet: openpyxl.worksheet.worksheet.Worksheet,
) -> tuple[int, int]:
    header_row = 10
    first_data_row = header_row + 1
    headers = ["Key", "Distribution", "Average", "Variance", "Minimum", "Maximum"]
    for column, header in enumerate(headers, start=1):
        helper_sheet.cell(row=header_row, column=column, value=header)
    quoted_sheet = quoted_sheet_name(source_sheet.title)
    source_rows = range(DEFAULT_ROW_OFFSET_OF_TABLE, source_sheet.max_row + 1)
    for helper_row, source_row in enumerate(source_rows, start=first_data_row):
        helper_sheet.cell(
            row=helper_row,
            column=1,
            value=(
                f"={quoted_sheet}!B{source_row}&\"|\"&{quoted_sheet}!C{source_row}"
                f"&\"|\"&{quoted_sheet}!D{source_row}"
            ),
        )
        for helper_column, source_column in enumerate("EFGHI", start=2):
            helper_sheet.cell(
                row=helper_row,
                column=helper_column,
                value=f"={quoted_sheet}!{source_column}{source_row}",
            )
    return first_data_row, first_data_row + len(source_rows) - 1


def write_dwell_selected_parameters(
    source_sheet: openpyxl.worksheet.worksheet.Worksheet,
    helper_sheet: openpyxl.worksheet.worksheet.Worksheet,
    first_lookup_row: int,
    last_lookup_row: int,
    selected_column_letter: str,
) -> None:
    quoted_sheet = quoted_sheet_name(source_sheet.title)
    labels = [
        "Selected key",
        "Distribution",
        "Average",
        "Variance",
        "Minimum",
        "Maximum",
        "Sigma squared",
        "Mu",
    ]
    for row, label in enumerate(labels, start=10):
        helper_sheet.cell(row=row, column=8, value=label)
    helper_sheet["I10"] = (
        f"={quoted_sheet}!${selected_column_letter}$3&\"|\"&"
        f"{quoted_sheet}!${selected_column_letter}$4&\"|\"&"
        f"{quoted_sheet}!${selected_column_letter}$5"
    )
    helper_sheet["I11"] = (
        f"=INDEX($B${first_lookup_row}:$B${last_lookup_row},"
        f"MATCH($I$10,$A${first_lookup_row}:$A${last_lookup_row},0))"
    )
    for row, lookup_column in zip(range(12, 16), "CDEF"):
        helper_sheet.cell(
            row=row,
            column=9,
            value=(
                f"=SUMIFS(${lookup_column}${first_lookup_row}:${lookup_column}${last_lookup_row},"
                f"$A${first_lookup_row}:$A${last_lookup_row},$I$10)"
            ),
        )
    helper_sheet["I16"] = "=LN($I$13/($I$12-$I$14)^2+1)"
    helper_sheet["I17"] = "=LN($I$12-$I$14)-$I$16/2"


def write_dwell_samples(
    helper_sheet: openpyxl.worksheet.worksheet.Worksheet,
) -> tuple[int, int]:
    helper_sheet["H20"] = "Dwell time (hours)"
    helper_sheet["I20"] = "Raw density"
    helper_sheet["J20"] = "Probability"
    helper_sheet["K20"] = "Dwell time (days)"
    first_sample_row = 21
    last_sample_row = first_sample_row + DWELL_SAMPLE_COUNT - 1
    for index in range(DWELL_SAMPLE_COUNT):
        row = first_sample_row + index
        helper_sheet.cell(
            row=row,
            column=8,
            value=index * DWELL_SAMPLE_INTERVAL_HOURS,
        )
        helper_sheet.cell(
            row=row,
            column=11,
            value=index * DWELL_SAMPLE_INTERVAL_HOURS / 24,
        )
        raw_density = (
            f"=IF(OR(H{row}<$I$14,H{row}>$I$15),0,"
            f"IF($I$11=\"uniform\",1,IF(H{row}=$I$14,0,"
            f"EXP(-((LN(H{row}-$I$14)-$I$17)^2)/(2*$I$16))/"
            f"((H{row}-$I$14)*SQRT(2*PI()*$I$16)))))"
        )
        helper_sheet.cell(row=row, column=9, value=raw_density)
        helper_sheet.cell(
            row=row,
            column=10,
            value=f"=IFERROR(I{row}/SUM($I${first_sample_row}:$I${last_sample_row}),0)",
        )
    return first_sample_row, last_sample_row


def add_dwell_time_visualization(
    workbook: openpyxl.workbook.Workbook,
) -> None:
    sheet = workbook[CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET]
    helper_sheet = workbook[CHART_DATA_SHEET]
    delivered_by = unique_column_values(sheet, 2)
    picked_up_by = unique_column_values(sheet, 3)
    storage_requirements = unique_column_values(sheet, 4)
    selector_column = sheet.max_column + 2
    selected_column = selector_column + 1
    selected_column_letter = get_column_letter(selected_column)
    selectors = [
        (3, "Delivered by", delivered_by, "truck"),
        (4, "Picked up by", picked_up_by, "deep_sea_vessel"),
        (5, "Storage requirement", storage_requirements, "standard"),
    ]
    for row, label, values, default_value in selectors:
        sheet.cell(row=row, column=selector_column, value=label).font = (
            openpyxl.styles.Font(bold=True)
        )
        assert default_value in values
        selected_cell = sheet.cell(
            row=row, column=selected_column, value=default_value
        )
        selected_cell.protection = openpyxl.styles.Protection(locked=False)
        add_list_validation(sheet, f"{selected_column_letter}{row}", values)

    first_lookup_row, last_lookup_row = write_dwell_lookup(sheet, helper_sheet)
    write_dwell_selected_parameters(
        sheet,
        helper_sheet,
        first_lookup_row,
        last_lookup_row,
        selected_column_letter,
    )
    first_sample_row, last_sample_row = write_dwell_samples(helper_sheet)

    chart = ScatterChart()
    chart.title = "Selected dwell time distribution"
    set_chart_title_spacing(chart)
    chart.style = 13
    chart.height = 15
    chart.width = 15
    chart.scatterStyle = "line"
    chart.legend = None
    chart.x_axis.title = "Dwell time (days)"
    chart.y_axis.title = "Probability per sample"
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.y_axis.scaling.min = 0
    chart.x_axis.scaling.min = 0
    chart.x_axis.scaling.max = DWELL_VISUALIZATION_MAXIMUM_DAYS
    chart.x_axis.majorUnit = 1
    x_values = Reference(
        helper_sheet,
        min_col=11,
        min_row=first_sample_row,
        max_row=last_sample_row,
    )
    y_values = Reference(
        helper_sheet,
        min_col=10,
        min_row=first_sample_row - 1,
        max_row=last_sample_row,
    )
    series = Series(y_values, x_values, title_from_data=True)
    configure_scatter_series(series)
    chart.series.append(series)
    set_axis_title_spacing(chart)
    add_chart_next_to_data(sheet, chart)
    sheet.column_dimensions[get_column_letter(selector_column)].width = 24
    sheet.column_dimensions[selected_column_letter].width = 24

from __future__ import annotations

import typing

import openpyxl.styles
import openpyxl.workbook
import openpyxl.worksheet.worksheet
from openpyxl.chart import BarChart, Reference, ScatterChart, Series
from openpyxl.chart.layout import Layout, ManualLayout
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    DEFAULT_ROW_OFFSET_OF_TABLE,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)

CHART_DATA_SHEET = "_chart_data"
DWELL_VISUALIZATION_MAXIMUM_DAYS = 14
DWELL_VISUALIZATION_MAXIMUM_HOURS = 24 * DWELL_VISUALIZATION_MAXIMUM_DAYS
DWELL_SAMPLE_INTERVAL_HOURS = 1
DWELL_SAMPLE_COUNT = (
    DWELL_VISUALIZATION_MAXIMUM_HOURS // DWELL_SAMPLE_INTERVAL_HOURS + 1
)


def _unique_column_values(
    sheet: openpyxl.worksheet.worksheet.Worksheet, column: int
) -> list[typing.Any]:
    values = (
        sheet.cell(row=row_index, column=column).value
        for row_index in range(DEFAULT_ROW_OFFSET_OF_TABLE + 1, sheet.max_row + 1)
    )
    return list(dict.fromkeys(value for value in values if value is not None))


def _quoted_sheet_name(sheet_name: str) -> str:
    return f"'{sheet_name}'"


def _add_chart_next_to_data(
    sheet: openpyxl.worksheet.worksheet.Worksheet,
    chart: BarChart | ScatterChart,
) -> None:
    chart_column = get_column_letter(sheet.max_column + 2)
    sheet.add_chart(chart, f"{chart_column}2")


def _set_chart_title_spacing(chart: BarChart | ScatterChart) -> None:
    chart.title.overlay = False
    chart.layout = Layout(
        manualLayout=ManualLayout(x=0.05, y=0.05, w=0.7, h=0.7)
    )


def _set_axis_title_spacing(chart: BarChart | ScatterChart) -> None:
    horizontal_bar_chart = isinstance(chart, BarChart) and chart.type == "bar"
    horizontal_axis = chart.y_axis if horizontal_bar_chart else chart.x_axis
    vertical_axis = chart.x_axis if horizontal_bar_chart else chart.y_axis
    horizontal_axis.title.layout = Layout(
        manualLayout=ManualLayout(x=0.0, y=0.0)
    )
    vertical_axis.title.layout = Layout(
        manualLayout=ManualLayout(x=0.0, y=0.0)
    )


def _set_common_bar_chart_properties(chart: BarChart, title: str) -> None:
    chart.title = title
    _set_chart_title_spacing(chart)
    chart.style = 10
    chart.height = 12
    chart.width = 20
    chart.y_axis.title = "Fraction"
    chart.y_axis.numFmt = "0%"
    chart.y_axis.scaling.min = 0
    chart.gapWidth = 50


def _add_container_length_chart(workbook: openpyxl.workbook.Workbook) -> None:
    sheet = workbook[CONTAINER_LENGTH_DISTRIBUTION_SHEET]
    chart = BarChart()
    chart.type = "bar"
    chart.legend = None
    _set_common_bar_chart_properties(chart, "Container length distribution")
    chart.x_axis.title = "Container length"
    chart.add_data(
        Reference(
            sheet,
            min_col=3,
            min_row=DEFAULT_ROW_OFFSET_OF_TABLE + 1,
            max_row=sheet.max_row,
        ),
        titles_from_data=True,
    )
    chart.set_categories(
        Reference(
            sheet,
            min_col=2,
            min_row=DEFAULT_ROW_OFFSET_OF_TABLE + 1,
            max_row=sheet.max_row,
        )
    )
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    _set_axis_title_spacing(chart)
    _add_chart_next_to_data(sheet, chart)


def _sumifs_fraction_formula(
    sheet_name: str, row_category: str, column_category: str
) -> str:
    quoted_sheet = _quoted_sheet_name(sheet_name)
    return (
        f"=SUMIFS({quoted_sheet}!$D:$D,{quoted_sheet}!$B:$B,{row_category},"
        f"{quoted_sheet}!$C:$C,{column_category})"
    )


def _add_conditional_bar_chart(
    workbook: openpyxl.workbook.Workbook,
    sheet_name: str,
    row_categories: list[typing.Any],
    column_categories: list[typing.Any],
    helper_first_column: int,
    title: str,
    row_axis_title: str,
    stacked: bool,
) -> None:
    source_sheet = workbook[sheet_name]
    helper_sheet = workbook[CHART_DATA_SHEET]
    helper_sheet.cell(row=1, column=helper_first_column, value=row_axis_title)
    for offset, category in enumerate(column_categories, start=1):
        helper_sheet.cell(
            row=1, column=helper_first_column + offset, value=category
        )
    for row_offset, row_category in enumerate(row_categories, start=2):
        helper_sheet.cell(
            row=row_offset, column=helper_first_column, value=row_category
        )
        for column_offset, _column_category in enumerate(
            column_categories, start=1
        ):
            helper_column = helper_first_column + column_offset
            helper_sheet.cell(
                row=row_offset,
                column=helper_column,
                value=_sumifs_fraction_formula(
                    sheet_name,
                    f"${get_column_letter(helper_first_column)}{row_offset}",
                    f"{get_column_letter(helper_column)}$1",
                ),
            )

    chart = BarChart()
    chart.type = "col"
    chart.grouping = "percentStacked" if stacked else "clustered"
    if stacked:
        chart.overlap = 100
    _set_common_bar_chart_properties(chart, title)
    chart.x_axis.title = row_axis_title
    chart.add_data(
        Reference(
            helper_sheet,
            min_col=helper_first_column + 1,
            max_col=helper_first_column + len(column_categories),
            min_row=1,
            max_row=1 + len(row_categories),
        ),
        titles_from_data=True,
    )
    chart.set_categories(
        Reference(
            helper_sheet,
            min_col=helper_first_column,
            min_row=2,
            max_row=1 + len(row_categories),
        )
    )
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.legend.position = "r"  # right side
    chart.legend.overlay = False
    _set_axis_title_spacing(chart)
    _add_chart_next_to_data(source_sheet, chart)


def _add_mode_of_transport_heatmap(
    workbook: openpyxl.workbook.Workbook,
) -> None:
    sheet = workbook[MODE_OF_TRANSPORT_DISTRIBUTION_SHEET]
    delivered_by = _unique_column_values(sheet, 2)
    picked_up_by = _unique_column_values(sheet, 3)
    first_column = sheet.max_column + 2
    first_column_letter = get_column_letter(first_column)
    title_cell = sheet.cell(
        row=2, column=first_column, value="Mode of transport fractions"
    )
    title_cell.font = openpyxl.styles.Font(bold=True)
    header_cell = sheet.cell(row=3, column=first_column, value="Delivered by")
    header_cell.font = openpyxl.styles.Font(bold=True)
    for column_offset, vehicle_type in enumerate(
        picked_up_by, start=first_column + 1
    ):
        cell = sheet.cell(row=3, column=column_offset, value=vehicle_type)
        cell.font = openpyxl.styles.Font(bold=True)
    first_data_row = 4
    for row_offset, vehicle_type in enumerate(delivered_by, start=first_data_row):
        sheet.cell(row=row_offset, column=first_column, value=vehicle_type)
        for column_offset, _picked_up_by in enumerate(
            picked_up_by, start=first_column + 1
        ):
            column_letter = get_column_letter(column_offset)
            cell = sheet.cell(
                row=row_offset,
                column=column_offset,
                value=_sumifs_fraction_formula(
                    sheet.title,
                    f"${first_column_letter}{row_offset}",
                    f"{column_letter}$3",
                ),
            )
            cell.number_format = "0.0%"

    first_data_column = get_column_letter(first_column + 1)
    last_data_column = get_column_letter(first_column + len(picked_up_by))
    last_data_row = first_data_row + len(delivered_by) - 1
    sheet.conditional_formatting.add(
        f"{first_data_column}{first_data_row}:{last_data_column}{last_data_row}",
        ColorScaleRule(
            start_type="min",
            start_color="FFFFFF",
            mid_type="percentile",
            mid_value=50,
            mid_color="BDD7EE",
            end_type="max",
            end_color="1F4E78",
        ),
    )
    sheet.column_dimensions[first_column_letter].width = 24


def _configure_scatter_series(series: Series) -> None:
    series.marker.symbol = "none"
    series.graphicalProperties.line.solidFill = "4472C4"
    series.graphicalProperties.line.width = 20000
    series.smooth = False


def _add_truck_arrival_chart(workbook: openpyxl.workbook.Workbook) -> None:
    sheet = workbook[TRUCK_ARRIVAL_DISTRIBUTION_SHEET]
    chart = ScatterChart()
    chart.title = "Truck arrival probability by hour of week"
    _set_chart_title_spacing(chart)
    chart.style = 13
    chart.height = 12
    chart.width = 15
    chart.scatterStyle = "line"
    chart.legend = None
    chart.x_axis.title = "Hour in week"
    chart.x_axis.scaling.min = 0
    chart.x_axis.majorUnit = 24
    chart.y_axis.title = "Fraction"
    chart.y_axis.numFmt = "0.0%"
    chart.y_axis.scaling.min = 0
    hours = _unique_column_values(sheet, 2)
    numeric_hours = [hour for hour in hours if isinstance(hour, (int, float))]
    if numeric_hours:
        chart.x_axis.scaling.max = max(numeric_hours)

    x_values = Reference(
        sheet,
        min_col=2,
        min_row=DEFAULT_ROW_OFFSET_OF_TABLE,
        max_row=sheet.max_row,
    )
    y_values = Reference(
        sheet,
        min_col=3,
        min_row=DEFAULT_ROW_OFFSET_OF_TABLE - 1,
        max_row=sheet.max_row,
    )
    series = Series(y_values, x_values, title_from_data=True)
    _configure_scatter_series(series)
    chart.series.append(series)
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    _set_axis_title_spacing(chart)
    _add_chart_next_to_data(sheet, chart)


def _add_list_validation(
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


def _write_dwell_lookup(
    source_sheet: openpyxl.worksheet.worksheet.Worksheet,
    helper_sheet: openpyxl.worksheet.worksheet.Worksheet,
) -> tuple[int, int]:
    header_row = 10
    first_data_row = header_row + 1
    headers = ["Key", "Distribution", "Average", "Variance", "Minimum", "Maximum"]
    for column, header in enumerate(headers, start=1):
        helper_sheet.cell(row=header_row, column=column, value=header)
    quoted_sheet = _quoted_sheet_name(source_sheet.title)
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


def _write_dwell_selected_parameters(
    source_sheet: openpyxl.worksheet.worksheet.Worksheet,
    helper_sheet: openpyxl.worksheet.worksheet.Worksheet,
    first_lookup_row: int,
    last_lookup_row: int,
    selected_column_letter: str,
) -> None:
    quoted_sheet = _quoted_sheet_name(source_sheet.title)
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


def _write_dwell_samples(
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


def _add_dwell_time_visualization(
    workbook: openpyxl.workbook.Workbook,
) -> None:
    sheet = workbook[CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET]
    helper_sheet = workbook[CHART_DATA_SHEET]
    delivered_by = _unique_column_values(sheet, 2)
    picked_up_by = _unique_column_values(sheet, 3)
    storage_requirements = _unique_column_values(sheet, 4)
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
        _add_list_validation(sheet, f"{selected_column_letter}{row}", values)

    first_lookup_row, last_lookup_row = _write_dwell_lookup(sheet, helper_sheet)
    _write_dwell_selected_parameters(
        sheet,
        helper_sheet,
        first_lookup_row,
        last_lookup_row,
        selected_column_letter,
    )
    first_sample_row, last_sample_row = _write_dwell_samples(helper_sheet)

    chart = ScatterChart()
    chart.title = "Selected dwell time distribution"
    _set_chart_title_spacing(chart)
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
    _configure_scatter_series(series)
    chart.series.append(series)
    _set_axis_title_spacing(chart)
    _add_chart_next_to_data(sheet, chart)
    sheet.column_dimensions[get_column_letter(selector_column)].width = 24
    sheet.column_dimensions[selected_column_letter].width = 24


def add_distribution_visualizations(workbook: openpyxl.workbook.Workbook) -> None:
    """Add native Excel visualizations for all input distribution sheets."""
    helper_sheet = workbook.create_sheet(CHART_DATA_SHEET)
    length_sheet = workbook[CONTAINER_LENGTH_DISTRIBUTION_SHEET]
    container_lengths = _unique_column_values(length_sheet, 2)
    weight_categories = _unique_column_values(
        workbook[CONTAINER_WEIGHT_DISTRIBUTION_SHEET], 3
    )
    storage_requirement_categories = _unique_column_values(
        workbook[STORAGE_REQUIREMENT_DISTRIBUTION_SHEET], 3
    )

    _add_container_length_chart(workbook)
    _add_conditional_bar_chart(
        workbook,
        CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
        container_lengths,
        weight_categories,
        helper_first_column=1,
        title="Container weight distribution by length",
        row_axis_title="Container length",
        stacked=False,
    )
    _add_conditional_bar_chart(
        workbook,
        STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
        container_lengths,
        storage_requirement_categories,
        helper_first_column=len(weight_categories) + 3,
        title="Storage requirements by container length",
        row_axis_title="Container length",
        stacked=True,
    )
    _add_mode_of_transport_heatmap(workbook)
    _add_truck_arrival_chart(workbook)
    _add_dwell_time_visualization(workbook)

    helper_sheet.sheet_state = "veryHidden"
    workbook.calculation.calcMode = "auto"
    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True

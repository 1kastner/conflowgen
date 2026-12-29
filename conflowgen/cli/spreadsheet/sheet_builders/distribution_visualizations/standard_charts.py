from __future__ import annotations

import typing

import openpyxl.styles
import openpyxl.workbook
from openpyxl.chart import BarChart, Reference, ScatterChart, Series
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils import get_column_letter

from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    DEFAULT_ROW_OFFSET_OF_TABLE,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations.common import (
    CHART_DATA_SHEET,
    add_chart_next_to_data,
    configure_scatter_series,
    set_axis_title_spacing,
    set_chart_title_spacing,
    set_common_bar_chart_properties,
    sumifs_fraction_formula,
    unique_column_values,
)


def add_container_length_chart(workbook: openpyxl.workbook.Workbook) -> None:
    sheet = workbook[CONTAINER_LENGTH_DISTRIBUTION_SHEET]
    chart = BarChart()
    chart.type = "bar"
    chart.legend = None
    set_common_bar_chart_properties(chart, "Container length distribution")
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
    set_axis_title_spacing(chart)
    add_chart_next_to_data(sheet, chart)


def add_conditional_bar_chart(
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
                value=sumifs_fraction_formula(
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
    set_common_bar_chart_properties(chart, title)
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
    chart.legend.position = "r"
    chart.legend.overlay = False
    set_axis_title_spacing(chart)
    add_chart_next_to_data(source_sheet, chart)


def add_mode_of_transport_heatmap(
    workbook: openpyxl.workbook.Workbook,
) -> None:
    sheet = workbook[MODE_OF_TRANSPORT_DISTRIBUTION_SHEET]
    delivered_by = unique_column_values(sheet, 2)
    picked_up_by = unique_column_values(sheet, 3)
    first_column = sheet.max_column + 2
    first_column_letter = get_column_letter(first_column)
    title_cell = sheet.cell(
        row=2, column=first_column, value="Mode of transport percentages"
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
                value=sumifs_fraction_formula(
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


def add_truck_arrival_chart(workbook: openpyxl.workbook.Workbook) -> None:
    sheet = workbook[TRUCK_ARRIVAL_DISTRIBUTION_SHEET]
    chart = ScatterChart()
    chart.title = "Truck arrival probability by hour of week"
    set_chart_title_spacing(chart)
    chart.style = 13
    chart.height = 12
    chart.width = 15
    chart.scatterStyle = "line"
    chart.legend = None
    chart.x_axis.title = "Hour in week"
    chart.x_axis.scaling.min = 0
    chart.x_axis.majorUnit = 24
    chart.y_axis.title = "Percentage"
    chart.y_axis.numFmt = "0.0%"
    chart.y_axis.scaling.min = 0
    hours = unique_column_values(sheet, 2)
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
    configure_scatter_series(series)
    chart.series.append(series)
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    set_axis_title_spacing(chart)
    add_chart_next_to_data(sheet, chart)


def add_standard_distribution_visualizations(
    workbook: openpyxl.workbook.Workbook,
) -> None:
    length_sheet = workbook[CONTAINER_LENGTH_DISTRIBUTION_SHEET]
    container_lengths = unique_column_values(length_sheet, 2)
    weight_categories = unique_column_values(
        workbook[CONTAINER_WEIGHT_DISTRIBUTION_SHEET], 3
    )
    storage_requirement_categories = unique_column_values(
        workbook[STORAGE_REQUIREMENT_DISTRIBUTION_SHEET], 3
    )

    add_container_length_chart(workbook)
    add_conditional_bar_chart(
        workbook,
        CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
        container_lengths,
        weight_categories,
        helper_first_column=1,
        title="Container weight distribution by length",
        row_axis_title="Container length",
        stacked=False,
    )
    add_conditional_bar_chart(
        workbook,
        STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
        container_lengths,
        storage_requirement_categories,
        helper_first_column=len(weight_categories) + 3,
        title="Storage requirements by container length",
        row_axis_title="Container length",
        stacked=True,
    )
    add_mode_of_transport_heatmap(workbook)
    add_truck_arrival_chart(workbook)

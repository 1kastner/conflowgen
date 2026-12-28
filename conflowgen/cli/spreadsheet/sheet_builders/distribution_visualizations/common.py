from __future__ import annotations

import typing

import openpyxl.worksheet.worksheet
from openpyxl.chart import BarChart, ScatterChart, Series
from openpyxl.chart.layout import Layout, ManualLayout
from openpyxl.utils import get_column_letter

from conflowgen.cli.spreadsheet.constants import DEFAULT_ROW_OFFSET_OF_TABLE

CHART_DATA_SHEET = "_chart_data"


def unique_column_values(
    sheet: openpyxl.worksheet.worksheet.Worksheet, column: int
) -> list[typing.Any]:
    values = (
        sheet.cell(row=row_index, column=column).value
        for row_index in range(DEFAULT_ROW_OFFSET_OF_TABLE + 1, sheet.max_row + 1)
    )
    return list(dict.fromkeys(value for value in values if value is not None))


def quoted_sheet_name(sheet_name: str) -> str:
    return f"'{sheet_name}'"


def add_chart_next_to_data(
    sheet: openpyxl.worksheet.worksheet.Worksheet,
    chart: BarChart | ScatterChart,
) -> None:
    chart_column = get_column_letter(sheet.max_column + 2)
    sheet.add_chart(chart, f"{chart_column}2")


def set_chart_title_spacing(chart: BarChart | ScatterChart) -> None:
    chart.title.overlay = False
    chart.layout = Layout(
        manualLayout=ManualLayout(x=0.05, y=0.05, w=0.7, h=0.7)
    )


def set_axis_title_spacing(chart: BarChart | ScatterChart) -> None:
    horizontal_bar_chart = isinstance(chart, BarChart) and chart.type == "bar"
    horizontal_axis = chart.y_axis if horizontal_bar_chart else chart.x_axis
    vertical_axis = chart.x_axis if horizontal_bar_chart else chart.y_axis
    horizontal_axis.title.layout = Layout(
        manualLayout=ManualLayout(x=0.0, y=0.0)
    )
    vertical_axis.title.layout = Layout(
        manualLayout=ManualLayout(x=0.0, y=0.0)
    )


def set_common_bar_chart_properties(chart: BarChart, title: str) -> None:
    chart.title = title
    set_chart_title_spacing(chart)
    chart.style = 10
    chart.height = 12
    chart.width = 20
    chart.y_axis.title = "Percentage"
    chart.y_axis.numFmt = "0%"
    chart.y_axis.scaling.min = 0
    chart.gapWidth = 50


def sumifs_fraction_formula(
    sheet_name: str, row_category: str, column_category: str
) -> str:
    quoted_sheet = quoted_sheet_name(sheet_name)
    return (
        f"=SUMIFS({quoted_sheet}!$D:$D,{quoted_sheet}!$B:$B,{row_category},"
        f"{quoted_sheet}!$C:$C,{column_category})"
    )


def configure_scatter_series(series: Series) -> None:
    series.marker.symbol = "none"
    series.graphicalProperties.line.solidFill = "4472C4"
    series.graphicalProperties.line.width = 20000
    series.smooth = False

import unittest

from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations.common import (
    add_chart_next_to_data,
    configure_scatter_series,
    sumifs_fraction_formula,
    unique_column_values,
)
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference, Series


class TestDistributionVisualizationCommon(unittest.TestCase):
    def setUp(self):
        self.workbook = Workbook()
        self.sheet = self.workbook.active

    def tearDown(self):
        self.workbook.close()

    def test_unique_column_values_ignores_empty_cells_and_duplicates(self):
        self.sheet["B4"] = "Container length"
        for row, value in enumerate(("20", None, "20", "40"), start=5):
            self.sheet.cell(row=row, column=2, value=value)

        self.assertEqual(unique_column_values(self.sheet, 2), ["20", "40"])

    def test_sumifs_fraction_formula_uses_sheet_and_category_references(self):
        formula = sumifs_fraction_formula("Input Data", "$A2", "B$1")

        self.assertEqual(
            formula,
            "=SUMIFS('Input Data'!$D:$D,'Input Data'!$B:$B,$A2,"
            "'Input Data'!$C:$C,B$1)",
        )

    def test_add_chart_next_to_data_leaves_one_empty_column(self):
        self.sheet["A1"] = "Data"
        chart = BarChart()

        add_chart_next_to_data(self.sheet, chart)

        anchor = self.sheet._charts[0].anchor._from
        self.assertEqual(anchor.row, 1)
        self.assertEqual(anchor.col, 2)

    def test_configure_scatter_series_uses_unsmoothed_line(self):
        values = Reference(self.sheet, min_col=1, min_row=1, max_row=2)
        x_values = Reference(self.sheet, min_col=2, min_row=1, max_row=2)
        series = Series(values, x_values)

        configure_scatter_series(series)

        self.assertEqual(series.marker.symbol, "none")
        self.assertEqual(series.graphicalProperties.line.solidFill, "4472C4")
        self.assertEqual(series.graphicalProperties.line.width, 20000)
        self.assertFalse(series.smooth)

import os
import tempfile
import unittest

from conflowgen.cli.spreadsheet import create_input_spreadsheet
from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations import (
    CHART_DATA_SHEET,
)
from conflowgen.domain_models.base_model import database_proxy
from openpyxl import load_workbook  # pylint: disable=wrong-import-order
from openpyxl.chart import BarChart, ScatterChart
from openpyxl.utils.cell import range_boundaries


class TestDistributionVisualizations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary_directory = tempfile.TemporaryDirectory()  # pylint: disable=consider-using-with
        spreadsheet_path = os.path.join(
            cls.temporary_directory.name, "input_distributions.xlsx"
        )
        create_input_spreadsheet(spreadsheet_path, overwrite=False)
        cls.workbook = load_workbook(spreadsheet_path, data_only=False)

    @classmethod
    def tearDownClass(cls):
        cls.workbook.close()
        if database_proxy.obj is not None:
            database_proxy.obj.close()
        cls.temporary_directory.cleanup()

    def test_every_distribution_sheet_has_visualization(self):
        expected_charts = {
            CONTAINER_LENGTH_DISTRIBUTION_SHEET: BarChart,
            CONTAINER_WEIGHT_DISTRIBUTION_SHEET: BarChart,
            STORAGE_REQUIREMENT_DISTRIBUTION_SHEET: BarChart,
            TRUCK_ARRIVAL_DISTRIBUTION_SHEET: ScatterChart,
            CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET: ScatterChart,
        }
        for sheet_name, chart_type in expected_charts.items():
            with self.subTest(sheet=sheet_name):
                charts = self.workbook[sheet_name]._charts
                self.assertEqual(len(charts), 1)
                self.assertIsInstance(charts[0], chart_type)

        mode_sheet = self.workbook[MODE_OF_TRANSPORT_DISTRIBUTION_SHEET]
        self.assertEqual(len(mode_sheet.conditional_formatting), 1)
        self.assertEqual(self.workbook[CHART_DATA_SHEET].sheet_state, "veryHidden")

    def test_conditional_chart_helper_ranges_do_not_overlap(self):
        weight_chart = self.workbook[CONTAINER_WEIGHT_DISTRIBUTION_SHEET]._charts[0]
        storage_chart = self.workbook[
            STORAGE_REQUIREMENT_DISTRIBUTION_SHEET
        ]._charts[0]
        weight_references = [series.val.numRef.f for series in weight_chart.series]
        storage_references = [series.val.numRef.f for series in storage_chart.series]

        def column_range(reference):
            cell_range = reference.split("!", maxsplit=1)[1].replace("$", "")
            minimum_column, _minimum_row, maximum_column, _maximum_row = (
                range_boundaries(cell_range)
            )
            return minimum_column, maximum_column

        self.assertLess(
            max(column_range(reference)[1] for reference in weight_references),
            min(column_range(reference)[0] for reference in storage_references),
        )
        for reference in weight_references + storage_references:
            cell_range = reference.split("!", maxsplit=1)[1].replace("$", "")
            first_cell = cell_range.split(":", maxsplit=1)[0]
            self.assertTrue(
                self.workbook[CHART_DATA_SHEET][first_cell].value.startswith(
                    "=SUMIFS("
                )
            )

    def test_mode_of_transport_heatmap_uses_live_formulas(self):
        sheet = self.workbook[MODE_OF_TRANSPORT_DISTRIBUTION_SHEET]
        self.assertEqual(sheet["K3"].value, "Mode of transport fractions")
        self.assertTrue(sheet["L5"].value.startswith("=SUMIFS("))
        self.assertEqual(sheet["L5"].number_format, "0.0%")

    def test_truck_chart_uses_numeric_hour_axis(self):
        chart = self.workbook[TRUCK_ARRIVAL_DISTRIBUTION_SHEET]._charts[0]
        series = chart.series[0]
        self.assertIn("$B$4", series.xVal.numRef.f)
        self.assertIn("$C$4", series.yVal.numRef.f)
        self.assertEqual(chart.x_axis.majorUnit, 24)
        self.assertEqual(chart.scatterStyle, "line")

    def test_dwell_time_selectors_and_density_curve(self):
        sheet = self.workbook[CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET]
        helper = self.workbook[CHART_DATA_SHEET]
        self.assertEqual(len(sheet.data_validations.dataValidation), 3)
        for cell_reference in ("L3", "L4", "L5"):
            self.assertFalse(sheet[cell_reference].protection.locked)
        self.assertEqual(sheet["L6"].value, "='_chart_data'!$I$11")
        self.assertTrue(helper["I11"].value.startswith("=INDEX("))
        self.assertEqual(helper["I16"].value, "=LN($I$13/($I$12-$I$14)^2+1)")
        self.assertIn("SUM($I$21:$I$121)", helper["J21"].value)

        chart = sheet._charts[0]
        series = chart.series[0]
        self.assertIn("$H$21:$H$121", series.xVal.numRef.f)
        self.assertIn("$J$21:$J$121", series.yVal.numRef.f)
        for row in range(21, 122):
            self.assertTrue(helper.cell(row=row, column=9).value.startswith("=IF("))
            self.assertTrue(helper.cell(row=row, column=10).value.startswith("=IFERROR("))

    def test_excel_recalculates_formula_driven_visualizations(self):
        self.assertEqual(self.workbook.calculation.calcMode, "auto")
        self.assertTrue(self.workbook.calculation.fullCalcOnLoad)
        self.assertTrue(self.workbook.calculation.forceFullCalc)

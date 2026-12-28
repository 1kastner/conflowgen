import unittest
from contextlib import ExitStack
from unittest.mock import patch

from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations import (
    standard_charts,
)
from openpyxl import Workbook


class TestStandardDistributionCharts(unittest.TestCase):
    def setUp(self):
        self.workbook = Workbook()
        length_sheet = self.workbook.create_sheet(CONTAINER_LENGTH_DISTRIBUTION_SHEET)
        length_sheet["B5"] = "20"
        weight_sheet = self.workbook.create_sheet(CONTAINER_WEIGHT_DISTRIBUTION_SHEET)
        weight_sheet["C5"] = "light"
        weight_sheet["C6"] = "heavy"
        storage_sheet = self.workbook.create_sheet(
            STORAGE_REQUIREMENT_DISTRIBUTION_SHEET
        )
        storage_sheet["C5"] = "standard"

    def tearDown(self):
        self.workbook.close()

    def test_add_standard_visualizations_reuses_categories_and_chart_builders(self):
        with ExitStack() as stack:
            length_chart = stack.enter_context(
                patch.object(standard_charts, "add_container_length_chart")
            )
            bar_chart = stack.enter_context(
                patch.object(standard_charts, "add_conditional_bar_chart")
            )
            heatmap = stack.enter_context(
                patch.object(standard_charts, "add_mode_of_transport_heatmap")
            )
            truck_chart = stack.enter_context(
                patch.object(standard_charts, "add_truck_arrival_chart")
            )
            standard_charts.add_standard_distribution_visualizations(self.workbook)

        length_chart.assert_called_once_with(self.workbook)
        heatmap.assert_called_once_with(self.workbook)
        truck_chart.assert_called_once_with(self.workbook)
        self.assertEqual(bar_chart.call_count, 2)

        weight_call, storage_call = bar_chart.call_args_list
        self.assertEqual(weight_call.args[:4], (
            self.workbook,
            CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
            ["20"],
            ["light", "heavy"],
        ))
        self.assertEqual(weight_call.kwargs["helper_first_column"], 1)
        self.assertFalse(weight_call.kwargs["stacked"])
        self.assertEqual(storage_call.args[:4], (
            self.workbook,
            STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
            ["20"],
            ["standard"],
        ))
        self.assertEqual(storage_call.kwargs["helper_first_column"], 5)
        self.assertTrue(storage_call.kwargs["stacked"])

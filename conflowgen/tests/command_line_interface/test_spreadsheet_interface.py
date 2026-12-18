import os
import tempfile
import unittest

from conflowgen.command_line_interface.spreadsheet_interface import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
    create_input_spreadsheet,
)
from conflowgen.domain_models.base_model import database_proxy
from openpyxl import load_workbook


class TestSpreadsheetInterface(unittest.TestCase):
    def test_all_distributions_are_written_and_read(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            spreadsheet_path = os.path.join(
                temporary_directory, "input_distributions.xlsx"
            )
            try:
                create_input_spreadsheet(spreadsheet_path, overwrite=False)

                workbook = load_workbook(spreadsheet_path, data_only=True)
                expected_sheets = {
                    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
                    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
                    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
                    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
                    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
                    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
                }
                self.assertTrue(expected_sheets.issubset(workbook.sheetnames))
                self.assertEqual(
                    workbook[CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET].max_row, 103
                )
                workbook.close()
            finally:
                if database_proxy.obj is not None:
                    database_proxy.obj.close()

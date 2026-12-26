import os
import tempfile
import unittest
from contextlib import contextmanager

from conflowgen.cli.spreadsheet import create_input_spreadsheet
from conflowgen.domain_models.base_model import database_proxy
from openpyxl import load_workbook


class SpreadsheetTestCase(unittest.TestCase):
    @contextmanager
    def _temporary_workbook(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            spreadsheet_path = os.path.join(
                temporary_directory, "input_distributions.xlsx"
            )
            workbook = None
            try:
                create_input_spreadsheet(spreadsheet_path, overwrite=False)
                workbook = load_workbook(spreadsheet_path, data_only=True)
                yield workbook
            finally:
                if workbook is not None:
                    workbook.close()
                if database_proxy.obj is not None:
                    database_proxy.obj.close()

    def _assert_sheet_matches(
        self, workbook, sheet_name, expected_rows, key_column_count
    ):
        sheet = workbook[sheet_name]
        column_count = len(expected_rows[0])
        actual_rows = [
            row
            for row in sheet.iter_rows(
                min_row=4,
                min_col=2,
                max_col=column_count + 1,
                values_only=True,
            )
            if any(value is not None for value in row)
        ]
        actual = {
            tuple(row[:key_column_count]): tuple(row[key_column_count:])
            for row in actual_rows
        }
        expected = {
            tuple(row[:key_column_count]): tuple(row[key_column_count:])
            for row in expected_rows
        }

        self.assertEqual(len(actual_rows), len(expected_rows))
        self.assertEqual(actual.keys(), expected.keys())
        for key, expected_values in expected.items():
            for actual_value, expected_value in zip(actual[key], expected_values):
                if isinstance(expected_value, (int, float)):
                    if not isinstance(actual_value, (int, float)):
                        self.fail(
                            f"Expected a numeric value for {key}, got {actual_value!r}"
                        )
                    self.assertAlmostEqual(actual_value, expected_value, delta=0.001)
                else:
                    self.assertEqual(actual_value, expected_value)

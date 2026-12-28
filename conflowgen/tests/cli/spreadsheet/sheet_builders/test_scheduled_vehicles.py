from conflowgen.cli.spreadsheet import SCHEDULED_VEHICLES_SHEET
from conflowgen.tests.cli.spreadsheet.spreadsheet_test_case import SpreadsheetTestCase


class TestScheduledVehicles(SpreadsheetTestCase):
    def test_spreadsheet_contains_five_example_services(self):
        with self._temporary_workbook() as workbook:
            rows = [
                row
                for row in workbook[SCHEDULED_VEHICLES_SHEET].iter_rows(
                    min_row=5, min_col=2, max_col=10, values_only=True
                )
                if any(value is not None for value in row)
            ]

            self.assertEqual(len(rows), 5)
            sheet = workbook[SCHEDULED_VEHICLES_SHEET]
            self.assertEqual(sheet["J4"].value, "Destination percentage")
            self.assertEqual(sheet["J5"].number_format, "0.0%")
            self.assertEqual(
                {str(row[1]) for row in rows},
                {
                    "Example deep-sea service",
                    "Example feeder service",
                    "Example barge service",
                    "Example train service 1",
                    "Example train service 2",
                },
            )
